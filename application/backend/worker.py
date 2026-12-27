"""Persistent leased jobs; commit receipts from an actual Fabric Gateway only."""
from datetime import datetime
from uuid import uuid4
from urllib.parse import urlsplit
from urllib.request import Request,urlopen,HTTPRedirectHandler,build_opener
from time import sleep
import json,os,re,hmac,logging
from psycopg.types.json import Jsonb
from .db import db,event,notify,now
from .vault import load
from . import intake
from .holds import custody_holds
from ai_engine.vision import inspection

log=logging.getLogger("fc2.worker")

def claim():
    lease=uuid4()
    with db() as c:
        row=c.execute("""with picked as (
            select id from jobs where (state='queued' and available_at<=now())
            or (state='running' and locked_until<=now()) order by available_at for update skip locked limit 1 )
            update jobs j set state='running',attempts=attempts+1,locked_until=now()+interval '120 seconds',lease=%s
            from picked where j.id=picked.id returning j.*""",(lease,)).fetchone()
    return row

def run_job(j):
    iid=j["inspection_id"]
    try:
        with db() as c:
            i=c.execute("select * from inspections where id=%s",(iid,)).fetchone()
            e=c.execute("select * from evidence where id=%s",(i["evidence_id"],)).fetchone()
            s=c.execute("select * from seals where id=%s",(i["active_seal"],)).fetchone()
            v=c.execute("select blob_id from object_views where evidence_id=%s and view_label=%s",(e["id"],i["object_view"])).fetchone()
            def read(bid):
                return load(c,e["case_id"],bid) if bid else (None,{})
            cur,cm=read(i["seal_photo"]); obj,om=read(i["object_photo"])
            ref,rm=read(s["reference_photo"] if s else None); ov,vm=read(v["blob_id"] if v else None)
            n=c.execute("""select count(*) as n from transfers where evidence_id=%s and requested_at>now()-interval '24 hours'""",(e["id"],)).fetchone()["n"]
            timing=c.execute("""select extract(epoch from decision_at-requested_at)/60 as minutes,
                (select count(*) from transfers prior where prior.evidence_id=t.evidence_id
                 and prior.requested_at between t.requested_at-interval '24 hours' and t.requested_at) as requests
                from transfers t where evidence_id=%s and decision_at is not null
                order by decision_at desc,id desc limit 1""",(e["id"],)).fetchone()
        outcome=inspection(seal=cur,seal_ref=ref,object_image=obj,object_ref=ov,registered=s["serial"] if s else None,
                            manual=i["manual_serial"],category=e["category"],transfer_count=n)
        try:
            from ai_engine.custody import screen
            outcome['timing']=screen(timing['requests'],float(timing['minutes'])) if timing else screen(0,None)
        except Exception:
            outcome['timing']={'state':'UNAVAILABLE'}
        outcome.update({"processed_at":now().isoformat(),"input_sha256":{k:m.get("sha256") for k,m in zip(
            ("seal_observed","object_observed","seal_reference","object_reference"),(cm,om,rm,vm))}})
        with db() as c:
            # Use case/evidence locks before jobs to match API lock order.
            c.execute("select id from cases where id=%s for update",(e["case_id"],))
            e=c.execute("select * from evidence where id=%s for update",(e["id"],)).fetchone()
            if not c.execute("update jobs set state='succeeded',locked_until=null,lease=null where id=%s and lease=%s returning id",(j["id"],j["lease"])).fetchone():
                return
            current=c.execute("select id from seals where evidence_id=%s and replaced_at is null",(e["id"],)).fetchone()
            outcome["historical_seal"]=(current["id"] if current else None)!=i["active_seal"]
            c.execute("update inspections set status='completed',result=%s,completed_at=now() where id=%s",(Jsonb(outcome),iid))
            event(c,e,i["submitted_by"],"INSPECTION_ANALYZED",{"inspection":str(iid),"risk":outcome["risk"],
                  "engine_sha256":outcome["artifact_sha256"],"input_sha256":outcome["input_sha256"],
                  "research_artifact":outcome.get("research",{}).get("artifact"),
                  "analysis_sha256":__import__("hashlib").sha256(json.dumps(outcome,sort_keys=True).encode()).hexdigest(),
                  "service":"inspection-worker"})
            if outcome["severity"]:
                xid=uuid4()
                c.execute("insert into exceptions(id,evidence_id,inspection_id,severity,reasons) values (%s,%s,%s,%s,%s)",
                    (xid,e["id"],iid,outcome["severity"],Jsonb(outcome["reasons"])))
                event(c,e,i["submitted_by"],"EXCEPTION_RAISED",{"inspection":str(iid),"exception":str(xid),
                      "severity":outcome["severity"],"source":"rules"})
                for sup in c.execute("""select u.id from memberships m join users u on u.id=m.user_id
                  where m.case_id=%s and u.role='supervisor' and u.active and (%s='standard' or m.restricted)""",
                  (e["case_id"],e["sensitivity"])).fetchall():
                    notify(c,e,sup["id"],"INSPECTION_EXCEPTION")
            notify(c,e,i["submitted_by"],"INSPECTION_COMPLETE")
    except Exception as exc:
        log.warning("Inspection attempt failed (%s)",type(exc).__name__)
        with db() as c:
            failed=j["attempts"]>=3
            if c.execute("""update jobs set state=%s,locked_until=null,lease=null,last_error='PROCESSING_FAILED',
                   available_at=now()+interval '15 seconds' where id=%s and lease=%s returning id""",
                   ("failed" if failed else "queued",j["id"],j["lease"])).fetchone() and failed:
                c.execute("update inspections set status='failed',completed_at=now() where id=%s",(iid,))

from .ledger import checkpoint,receipt
from .db import chain_ok
def submit_checkpoint(url,token,payload):
    return receipt(url,token,payload)

def anchor_once():
    url=os.getenv("FC2_FABRIC_URL"); token=os.getenv("FC2_GATEWAY_TOKEN")
    if not (url and token): return False
    with db() as c:
        row=c.execute("""with picked as (
             select o.event_id from outbox o join events ev using(event_id)
             where o.state in ('queued','retry','running') and o.next_attempt<=now() and
                  not exists(select 1 from events prior join outbox p using(event_id)
                       where prior.evidence_id=ev.evidence_id and prior.seq<ev.seq and p.state!='committed')
             order by ev.happened_at for update of o skip locked limit 1 )
             update outbox o set state='running',tries=tries+1,lease=%s,next_attempt=now()+interval '120 seconds'
             from picked where o.event_id=picked.event_id returning o.*""",(uuid4(),)).fetchone()
        if not row: return False
        rows=c.execute("""select ev.*,u.role from events ev join users u on ev.actor=u.id
            where ev.evidence_id=%s order by ev.seq""",(row['evidence_id'],)).fetchall()
        ev=next(r for r in rows if r['event_id']==row['event_id'])
        ev['case_id']=c.execute('select case_id from evidence where id=%s',(row['evidence_id'],)).fetchone()['case_id']
    try:
        if ev['event_hash']!=row['digest'] or not chain_ok(rows):raise ValueError('Bad local chain')
        payload=checkpoint(ev)
        tx,ts=submit_checkpoint(url,token,payload)
        with db() as c:
            c.execute("select id from cases where id=%s for update",(ev["case_id"],))
            e=c.execute("select * from evidence where id=%s for update",(row["evidence_id"],)).fetchone()
            marked=c.execute("""update outbox set state='committed',tx_id=%s,ledger_time=%s,last_error=null,lease=null
                         where event_id=%s and lease=%s returning event_id""",
                      (tx,ts,row["event_id"],row["lease"])).fetchone()
            if marked:
                t=c.execute("""select * from transfers where accept_event=%s and state='pending_ledger' for update""",
                            (row["event_id"],)).fetchone()
                if t:
                    clearance=c.execute("""select 1 from memberships m join users u on u.id=m.user_id
                            where m.case_id=%s and u.id=%s and u.active
                            and (%s='standard' or m.restricted)""",(e["case_id"],t["recipient"],e["sensitivity"])).fetchone()
                    holds=custody_holds(c,e["id"])
                    if not clearance or holds or e["custodian"]!=t["sender"] or str(t["recipient"])!=ev["data"]["recipient"] or str(t["id"])!=ev["data"]["transfer_id"] or t["evidence_id"]!=e["id"] or ev["actor"]!=t["recipient"] or ev["event_type"]!="TRANSFER_ACCEPTED_PENDING_LEDGER":
                        c.execute("update transfers set state='rejected',blockchain_tx=%s where id=%s",(tx,t["id"]))
                        event(c,e,t["recipient"],"TRANSFER_HELD_AFTER_COMMIT",{"reason":"Eligibility or evidence status changed","transfer_id":str(t["id"]),"holds":holds})
                        for uid in (t["sender"],t["recipient"]):
                            notify(c,e,uid,"TRANSFER_HELD_AFTER_COMMIT")
                    else:
                        c.execute("update evidence set custodian=%s where id=%s",(t["recipient"],e["id"]))
                        c.execute("update transfers set state='committed',blockchain_tx=%s where id=%s",(tx,t["id"]))
                        notify(c,e,t["recipient"],"TRANSFER_COMMITTED")
    except Exception as exc:
        log.warning("Fabric retry (%s)",type(exc).__name__)
        with db() as c:
            c.execute("""update outbox set state='retry',last_error='COMMIT_NOT_CONFIRMED',lease=null,
                       next_attempt=now()+make_interval(secs=>%s)
                       where event_id=%s and lease=%s""",
                    (min(900,5*(2**min(row["tries"],7))),row["event_id"],row["lease"]))
    return True

def main():
    logging.basicConfig(level=logging.INFO)
    while True:
        try:
            j=claim()
            if j: run_job(j)
            a=anchor_once()
            processed=intake.step()
            archived=intake.step(True)
            if not (j or a or processed or archived): sleep(1.5)
        except Exception as exc:
            log.error("Worker waiting for service (%s)",type(exc).__name__)
            sleep(5)

if __name__=="__main__":
    main()
