from contextlib import contextmanager
from pathlib import Path
from datetime import datetime,timezone
from uuid import uuid4
import hashlib, os, json
from psycopg import connect, OperationalError, errors
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from fastapi import HTTPException

def now():
    return datetime.now(timezone.utc)

def digest(b):
    return hashlib.sha256(b).hexdigest()

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),default=str,ensure_ascii=False).encode()

@contextmanager
def db():
    dsn=os.environ.get("FC2_DATABASE_URL")
    if not dsn:
        raise HTTPException(503,"Database is not configured")
    try:
        settings={}
        if os.getenv("FC2_AUTH_PROVIDER","supabase")=="supabase":
            settings={"sslmode":"verify-full","sslrootcert":os.getenv("FC2_SSL_ROOT_CERT","system")}
        with connect(dsn, row_factory=dict_row, connect_timeout=5, prepare_threshold=None, **settings) as c:
            c.execute("set local search_path=fc2,pg_catalog")
            yield c
    except errors.UniqueViolation:
        raise HTTPException(409,"A record with this identifier, or an active workflow, already exists") from None
    except (OperationalError, errors.InsufficientPrivilege, errors.UndefinedTable):
        raise HTTPException(503,"The private database or its migrations are unavailable") from None

def install(dsn, *, grants=False):
    base=Path(__file__).parent/"migrations"
    with connect(dsn,autocommit=True) as c:
        c.execute((base/"001_core.sql").read_text())
        if grants:
            c.execute((base/"002_permissions.sql").read_text())
            c.execute((base/"003_processing.sql").read_text())
            c.execute((base/"004_recovery.sql").read_text())

def audit(c,case,actor,action,metadata=None):
    c.execute("insert into activity(id,case_id,actor,action,metadata) values (%s,%s,%s,%s,%s)",
              (uuid4(),case,actor,action,Jsonb(metadata or {})))

def queue_enabled():
    return os.getenv("FC2_QUEUE_FABRIC")=="1" or bool(os.getenv("FC2_FABRIC_URL") and os.getenv("FC2_GATEWAY_TOKEN"))

def event(c,e,actor,kind,payload,device_at=None):
    e_id=e["id"]
    # Project current state and amendments under this same row lock.
    c.execute("select id from evidence where id=%s for update",(e_id,))
    last=c.execute("select seq,event_hash from events where evidence_id=%s order by seq desc limit 1",(e_id,)).fetchone()
    seq=(last["seq"]+1) if last else 1
    prev=last["event_hash"] if last else "0"*64
    eid, ts=uuid4(),now()
    wire=[eid,e_id,seq,kind,actor,ts,device_at,payload,prev]
    h=digest(canonical(wire))
    c.execute("insert into events values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (eid,e_id,seq,kind,actor,ts,device_at,Jsonb(payload),prev,h))
    state="queued" if queue_enabled() and not (last and c.execute("select 1 from outbox where evidence_id=%s and state='not_configured' limit 1",(e_id,)).fetchone()) else "not_configured"
    c.execute("insert into outbox(event_id,evidence_id,state,digest) values (%s,%s,%s,%s)",(eid,e_id,state,h))
    return eid

def chain_ok(rows):
    prev="0"*64
    for i,r in enumerate(rows,1):
        wire=[r["event_id"],r["evidence_id"],r["seq"],r["event_type"],r["actor"],r["happened_at"].astimezone(timezone.utc),
              r["device_at"].astimezone(timezone.utc) if r["device_at"] else None,r["data"],r["prev_hash"]]
        if r["seq"]!=i or r["prev_hash"]!=prev or digest(canonical(wire))!=r["event_hash"]:
            return False
        prev=r["event_hash"]
    return bool(rows)

def subject(c,u,case_id,write=False):
    row=c.execute("""select c.*,m.restricted from cases c join memberships m on m.case_id=c.id
                      where c.id=%s and m.user_id=%s""",(case_id,u["id"])).fetchone()
    if not row:
        raise HTTPException(404,"Case not found")
    if write and row["status"]!="open":
        raise HTTPException(409,"Case is not open")
    return row

def item(c,u,eid,*,write=False,lock=False):
    # Find only rows the signed-in person may see; arbitrary IDs are not an access grant.
    suffix=" for update of e,c" if lock else ""
    e=c.execute("""select e.*,c.status as case_status,m.restricted as has_restricted
                   from evidence e join cases c on c.id=e.case_id join memberships m on m.case_id=e.case_id
                   where e.id=%s and m.user_id=%s and (e.sensitivity='standard' or m.restricted)"""+suffix,
               (eid,u["id"])).fetchone()
    if not e:
        raise HTTPException(404,"Evidence not found")
    if write and e["case_status"]!="open":
        raise HTTPException(409,"Case is not open")
    return e

def work(u,e,*extra):
    if u["id"]!=e["custodian"] and u["role"] not in extra:
        raise HTTPException(403,"Only the present custodian or an authorised reviewer may do this")

def role(u,*roles):
    if u["role"] not in roles:
        raise HTTPException(403,"Your role does not permit this action")

def clean(e):
    return {k:v for k,v in e.items() if k not in {"has_restricted","case_status","original_id"}}

def notify(c,e,user,kind):
    c.execute("insert into notifications(id,case_id,evidence_id,user_id,kind) values (%s,%s,%s,%s,%s)",
              (uuid4(),e["case_id"],e["id"],user,kind))
