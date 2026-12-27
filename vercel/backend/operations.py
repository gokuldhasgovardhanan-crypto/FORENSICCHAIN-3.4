from datetime import datetime,timezone
from uuid import UUID,uuid4
import os,re
from typing import Annotated,Literal
from fastapi import APIRouter,Depends,Form,File,HTTPException,Query,UploadFile
from fastapi.responses import Response
from pydantic import BaseModel,Field
from psycopg.types.json import Jsonb
from starlette.concurrency import run_in_threadpool
from .auth import who
from .db import queue_enabled,db, audit, now, event, digest, subject, item, role, work, chain_ok, clean, notify
from . import vault
from .holds import custody_holds, report_mismatch

router=APIRouter()
A=Annotated[dict,Depends(who)]
Ops=("officer","investigator","custodian","expert","supervisor")
Sensitive=("officer","investigator","custodian","expert","supervisor","judicial")
CATEGORIES=("document","photo","audio","video","electronics","jewellery","keys","wallet","other")
MiB=1024*1024

def cap():
    return min(12,max(1,int(os.getenv("FC2_UPLOAD_MIB","8"))))*MiB

def text(s,n,label):
    if not (1<=len(s.strip())<=n):
        raise HTTPException(422,f"{label} must be 1–{n} characters")
    return s.strip()

def serial(s):
    s=s.strip().upper()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9-]{2,47}",s):
        raise HTTPException(422,"Use a serialized seal ID of 3–48 letters, digits or hyphens")
    return s

class Case(BaseModel):
    reference:str=Field(min_length=3,max_length=40,pattern=r"^[A-Z0-9-]+$")
    title:str=Field(min_length=3,max_length=140)
    category:str=Field(min_length=2,max_length=72)
    description:str=Field(max_length=2000)
    incident_at:datetime
    location:str=Field(min_length=2,max_length=140)
    department:str=Field(min_length=2,max_length=120)
    priority:Literal["normal","high","urgent"]="normal"

class Member(BaseModel):
    user_id:UUID
    restricted:bool=False

class CaseUpdate(BaseModel):
    title:str=Field(min_length=3,max_length=140)
    description:str=Field(max_length=2000)
    priority:Literal["normal","high","urgent"]

class Status(BaseModel):
    status:Literal["closed","archived"]
    reason:str=Field(min_length=8,max_length=500)

class Transfer(BaseModel):
    recipient:UUID
    purpose:str=Field(min_length=4,max_length=500)
    device_at:datetime|None=None

class Verdict(BaseModel):
    accept:bool
    reason:str=Field(min_length=3,max_length=500)

class Review(BaseModel):
    decision:Literal["resolve","uphold"]
    reason:str=Field(min_length=8,max_length=1000)

class Location(BaseModel):
    code:str=Field(min_length=3,max_length=36,pattern=r"^[A-Z0-9-]+$")
    room:str=Field(min_length=1,max_length=80)
    section:str=Field(min_length=1,max_length=80)
    shelf:str=Field(min_length=1,max_length=80)
    compartment:str=Field(min_length=1,max_length=80)
    capacity:int=Field(gt=0,le=10000)
    custodian:UUID

class Move(BaseModel):
    location_id:UUID|None=None
    reason:str=Field(min_length=4,max_length=500)

class Packaging(BaseModel):
    category:Literal["document","photo","audio","video","electronics","jewellery","keys","wallet","other"]
    container:str=Field(min_length=3,max_length=120)
    handling:str=Field(min_length=3,max_length=500)
    storage:str=Field(min_length=3,max_length=500)
    guideline_ref:str=Field(min_length=10,max_length=300)

class ModelRecord(BaseModel):
    model_key:Literal["MobileNet","YOLO","PatchCore","Siamese","PaddleOCR","IsolationForest","Whisper"]
    version:str=Field(min_length=2,max_length=80)
    sha256:str=Field(pattern=r"^[0-9a-f]{64}$")
    validation_note:str=Field(min_length=10,max_length=600)

@router.get("/cases",tags=["Cases"])
def cases(u:A,q:Annotated[str,Query(max_length=100)]="",offset:Annotated[int,Query(ge=0,le=10000)]=0,
          limit:Annotated[int,Query(ge=1,le=100)]=50,status:Literal["open","closed","archived"]|None=None):
    with db() as c:
        return c.execute("""select c.*, (select count(*) from evidence e where e.case_id=c.id
                     and (e.sensitivity='standard' or m.restricted)) as evidence_count
                     from cases c join memberships m on m.case_id=c.id where m.user_id=%(uid)s
                     and (c.title ilike %(q)s or c.reference ilike %(q)s)
                     and (cast(%(status)s as text) is null or c.status=%(status)s)
                     order by c.created_at desc,c.id limit %(limit)s offset %(offset)s""",
                    dict(uid=u["id"],q=f"%{q.strip()}%",status=status,limit=limit,offset=offset)).fetchall()

@router.post("/cases",status_code=201,tags=["Cases"])
def create_case(b:Case,u:A):
    role(u,"officer","investigator","supervisor")
    if b.incident_at.utcoffset() is None:
        raise HTTPException(422,"Incident date must include its time zone")
    cid=uuid4()
    with db() as c:
        c.execute("""insert into cases(id,reference,title,category,description,incident_at,location,department,priority,created_by)
                      values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                  (cid,b.reference,text(b.title,140,"Title"),b.category,b.description,b.incident_at,b.location,b.department,b.priority,u["id"]))
        c.execute("insert into memberships values (%s,%s,true)",(cid,u["id"]))
        audit(c,cid,u["id"],"CASE_CREATED")
    return {"id":cid}

@router.get("/cases/{cid}",tags=["Cases"])
def get_case(cid:UUID,u:A):
    with db() as c: return subject(c,u,cid)

@router.patch("/cases/{cid}",tags=["Cases"])
def update_case(cid:UUID,b:CaseUpdate,u:A):
    with db() as c:
        role(u,"officer","investigator","supervisor")
        c.execute("select id from cases where id=%s for update",(cid,))
        subject(c,u,cid,True)
        c.execute("update cases set title=%s,description=%s,priority=%s where id=%s",(b.title,b.description,b.priority,cid))
        audit(c,cid,u["id"],"CASE_UPDATED")
    return {"id":cid}

@router.post("/cases/{cid}/members",tags=["Cases"])
def add_member(cid:UUID,b:Member,u:A):
    role(u,"officer","supervisor")
    with db() as c:
        c.execute("select id from cases where id=%s for update",(cid,))
        rec=subject(c,u,cid,True)
        if b.restricted and not rec["restricted"]:
            raise HTTPException(403,"You cannot delegate clearance you do not have")
        member=c.execute("select id,role from users where id=%s and active",(b.user_id,)).fetchone()
        if not member or member["role"] not in Sensitive:
            raise HTTPException(404,"Eligible active account not found")
        if b.user_id==u["id"]:
            raise HTTPException(409,"Cannot edit your own assigned clearance")
        if not b.restricted and c.execute("select 1 from evidence where case_id=%s and custodian=%s and sensitivity='restricted'",(cid,b.user_id)).fetchone():
            raise HTTPException(409,"Transfer restricted items before reducing clearance")
        c.execute("""insert into memberships values (%s,%s,%s) on conflict(case_id,user_id) do update
                      set restricted=excluded.restricted""",(cid,b.user_id,b.restricted))
        audit(c,cid,u["id"],"CASE_MEMBERSHIP_CHANGED",{"subject":str(b.user_id),"restricted":b.restricted})
    return {"assigned":True}

@router.get("/cases/{cid}/members",tags=["Cases"])
def members(cid:UUID,u:A):
    with db() as c:
        subject(c,u,cid)
        return c.execute("""select u.id,u.name,u.role,m.restricted from memberships m join users u on u.id=m.user_id
                            where m.case_id=%s and u.active order by u.name""",(cid,)).fetchall()

@router.post("/cases/{cid}/status",tags=["Cases"])
def case_status(cid:UUID,b:Status,u:A):
    role(u,"supervisor")
    with db() as c:
        c.execute("select id from cases where id=%s for update",(cid,))
        row=subject(c,u,cid)
        if not row["restricted"]:
            raise HTTPException(403,"Case-wide clearance is required")
        if (row["status"],b.status) not in {("open","closed"),("closed","archived")}:
            raise HTTPException(409,"Invalid case transition")
        if c.execute("""select 1 from evidence e where e.case_id=%s and (
              exists(select 1 from transfers t where t.evidence_id=e.id and t.state in ('requested','pending_ledger')) or
              exists(select 1 from exceptions x where x.evidence_id=e.id and x.status in ('open','upheld')) or
              exists(select 1 from inspections i where i.evidence_id=e.id and i.status!='completed')) limit 1""",(cid,)).fetchone():
            raise HTTPException(409,"Finish outstanding transfers, inspections and exceptions first")
        c.execute("update cases set status=%s where id=%s",(b.status,cid))
        audit(c,cid,u["id"],"CASE_"+b.status.upper(),{"reason":b.reason})
    return {"status":b.status}

@router.get("/evidence",tags=["Evidence"])
def list_evidence(u:A,case_id:UUID|None=None,q:Annotated[str,Query(max_length=100)]="",
                  kind:Literal["digital","physical"]|None=None,limit:Annotated[int,Query(ge=1,le=100)]=50,
                  offset:Annotated[int,Query(ge=0,le=10000)]=0):
    with db() as c:
        if case_id: subject(c,u,case_id)
        rows=c.execute("""select e.*,u.name as custodian_name,c.reference as case_reference
           from evidence e join memberships m on m.case_id=e.case_id join users u on u.id=e.custodian
           join cases c on c.id=e.case_id
           where m.user_id=%(uid)s and (e.sensitivity='standard' or m.restricted)
           and (cast(%(cid)s as uuid) is null or m.case_id=%(cid)s)
           and (cast(%(kind)s as text) is null or e.kind=%(kind)s)
           and (e.title ilike %(q)s or e.reference ilike %(q)s)
           order by e.registered_at desc,e.id limit %(lim)s offset %(off)s""",
           dict(uid=u["id"],cid=case_id,kind=kind,q=f"%{q.strip()}%",lim=limit,off=offset)).fetchall()
        return [clean(e) for e in rows]

def register(u,case_id,title,category,description,sensitivity,original,baseline,raw_serial,views):
    role(u,"officer","investigator","custodian")
    kind="digital" if original else "physical"
    if category not in CATEGORIES:
        raise HTTPException(422,"Choose a supported human-confirmed category")
    with db() as c:
        c.execute("select id from cases where id=%s for update",(case_id,))
        m=subject(c,u,case_id,True)
        if sensitivity=="restricted" and not m["restricted"]:
            raise HTTPException(403,"Restricted evidence requires case clearance")
        oid,sha=vault.put(c,case_id,original) if original else (None,None)
        eid=uuid4()
        er=c.execute("""insert into evidence(id,reference,case_id,kind,title,category,description,sensitivity,
          registered_by,original_id,reference_sha256,custodian) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
          returning *""",(eid,"EV-"+eid.hex[:16].upper(),case_id,kind,text(title,140,"Title"),category,
                  description,sensitivity,u["id"],oid,sha,u["id"])).fetchone()
        data={"reference":er["reference"],"kind":kind,"registered_sha256":sha,"category":category,"sensitivity":sensitivity}
        if baseline:
            from ai_engine.vision import quality
            issue=quality(baseline[0])["issues"]
            if issue:
                raise HTTPException(422,"Retake seal reference: "+", ".join(issue))
            b,h=vault.put(c,case_id,baseline)
            s=serial(raw_serial); sid=uuid4()
            c.execute("insert into seals(id,evidence_id,serial,reference_photo,applied_by) values(%s,%s,%s,%s,%s)",
                      (sid,eid,s,b,u["id"]))
            data.update({"seal_serial":s,"seal_reference_sha256":h,"object_reference_hashes":{}})
            for label,view in views.items():
                issue=quality(view[0])["issues"]
                if issue: raise HTTPException(422,f"Retake {label} object reference: "+", ".join(issue))
                bid,h=vault.put(c,case_id,view)
                c.execute("insert into object_views(evidence_id,blob_id,view_label,submitted_by) values(%s,%s,%s,%s)",
                          (eid,bid,label,u["id"]))
                data["object_reference_hashes"][label]=h
        event(c,er,u["id"],"EVIDENCE_REGISTERED",data)
        audit(c,case_id,u["id"],"EVIDENCE_REGISTERED",{"evidence_id":str(eid)})
        return clean(er)

@router.post("/digital-evidence",status_code=201,tags=["Evidence"])
async def register_digital(u:A,case_id:UUID=Form(...),title:str=Form(...,max_length=140),category:str=Form(...),
            sensitivity:Literal["standard","restricted"]=Form("standard"),description:str=Form("",max_length=1000),
            file:UploadFile=File(...)):
    role(u,"officer","investigator","custodian")
    blob=await vault.upload(file,cap())
    return await run_in_threadpool(register,u,case_id,title,category,description,sensitivity,blob,None,None,{})

@router.post("/physical-evidence",status_code=201,tags=["PEPTDS"])
async def register_physical(u:A,case_id:UUID=Form(...),title:str=Form(...,max_length=140),category:str=Form(...),
            seal_serial:str=Form(...),sensitivity:Literal["standard","restricted"]=Form("standard"),
            description:str=Form("",max_length=1000),seal_photo:UploadFile=File(...),
            object_front:UploadFile|None=File(None),object_back:UploadFile|None=File(None)):
    role(u,"officer","investigator","custodian")
    baseline=await vault.upload(seal_photo,cap(),picture=True)
    views={}
    for label,f in (("front",object_front),("back",object_back)):
        if f: views[label]=await vault.upload(f,cap(),picture=True)
    return await run_in_threadpool(register,u,case_id,title,category,description,sensitivity,None,baseline,seal_serial,views)

@router.get("/evidence/{eid}",tags=["Evidence"])
def details(eid:UUID,u:A):
    with db() as c:
        e=item(c,u,eid)
        rows=c.execute("""select ev.*,o.state as ledger_status,o.tx_id,o.ledger_time from events ev join outbox o using(event_id)
                          where ev.evidence_id=%s order by seq""",(eid,)).fetchall()
        seals=c.execute("""select id,serial,applied_at,applied_by,previous_id,replacement_reason,replaced_at,authorising_user
                           from seals where evidence_id=%s order by applied_at desc""",(eid,)).fetchall()
        views=c.execute("select view_label from object_views where evidence_id=%s order by view_label",(eid,)).fetchall()
        inspections=c.execute("""select id,object_view,status,result,created_at,completed_at,seal_photo is not null as has_seal_photo,
                  object_photo is not null as has_object_photo from inspections where evidence_id=%s order by (status!='completed') desc, created_at desc limit 30""",(eid,)).fetchall()
        transfers=c.execute("""select t.*,s.name as sender_name,r.name as recipient_name from transfers t join users s on s.id=t.sender
                    join users r on r.id=t.recipient where t.evidence_id=%s order by requested_at desc limit 30""",(eid,)).fetchall()
        exceptions=c.execute("""select x.*,r.reason as finding, r.created_at as reviewed_at, u.name as reviewer_name,
                      coalesce(i.submitted_by::text,x.reasons->0->>'submitted_by') as reporter
                      from exceptions x left join reviews r on x.id=r.exception_id
                      left join users u on u.id=r.reviewer left join inspections i on x.inspection_id=i.id
                      where x.evidence_id=%s order by (x.status='open') desc, x.opened_at desc""",(eid,)).fetchall()
        return {"evidence":clean(e),"timeline":rows,"local_chain_valid":chain_ok(rows),"seals":seals,"object_views":views,
                "inspections":inspections,"transfers":transfers,"exceptions":exceptions,
                "custody_holds":custody_holds(c,eid),"case_status":e["case_status"]}

def verify(u,eid,copy):
    role(u,*Sensitive)
    with db() as c:
        e=item(c,u,eid,lock=True)
        if e["kind"]!="digital":
            raise HTTPException(422,"Only digital originals can be byte-verified")
        src=copy[0] if copy is not None else vault.load(c,e["case_id"],e["original_id"])[0]
        observed=digest(src); expected=e["reference_sha256"]
        result={"state":"VERIFIED" if observed==expected else "HASH_MISMATCH","original_sha256":expected,
                "observed_sha256":observed,"source":"working_copy" if copy else "encrypted_original"}
        # Judicial accounts can verify without modifying the evidence or recording a custody operation.
        if e["case_status"]=="open" and u["role"]!="judicial":
            verification_id=event(c,e,u["id"],"DIGITAL_VERIFICATION",result)
            if observed!=expected:
                result["exception_id"]=report_mismatch(c,e,u["id"],result,verification_id)
        result["custody_holds"]=custody_holds(c,eid)
        audit(c,e["case_id"],u["id"],"VERIFIED_DIGITAL_BYTES",{"evidence_id":str(eid),"state":result["state"]})
        return result

@router.post("/verification/{eid}",tags=["Evidence"])
async def verification(eid:UUID,u:A,file:UploadFile|None=File(None)):
    b=None
    if file:
        raw=await file.read(cap()+1)
        if not raw or len(raw)>cap(): raise HTTPException(413,"Working copy is empty or over the size limit")
        b=(raw,)
    return await run_in_threadpool(verify,u,eid,b)

@router.get("/evidence/{eid}/original",tags=["Evidence"])
def original(eid:UUID,u:A):
    with db() as c:
        e=item(c,u,eid)
        if e["kind"]!="digital": raise HTTPException(404,"Original not found")
        b,meta=vault.load(c,e["case_id"],e["original_id"])
        if digest(b)!=e["reference_sha256"]: raise HTTPException(409,"Original failed verification")
        audit(c,e["case_id"],u["id"],"ORIGINAL_DOWNLOADED",{"evidence_id":str(eid)})
    return Response(b,media_type="application/octet-stream",
                    headers={"Content-Disposition":'attachment; filename="'+meta["filename"]+'"'})

def registration_locked(c,u,eid):
    e=item(c,u,eid,write=True,lock=True)
    if c.execute("select 1 from transfers where evidence_id=%s and state in ('requested','pending_ledger')",(eid,)).fetchone():
        raise HTTPException(409,"An active custody transfer must be completed or declined first")
    return e

@router.post("/custody/{eid}/transfers",status_code=201,tags=["Custody"])
def request_transfer(eid:UUID,b:Transfer,u:A):
    role(u,*Ops)
    if b.recipient==u["id"]: raise HTTPException(422,"Recipient must be different from sender")
    if b.device_at is not None and b.device_at.utcoffset() is None: raise HTTPException(422,"Device timestamp requires a time zone")
    with db() as c:
        e=registration_locked(c,u,eid); work(u,e)
        if e["location_id"]: raise HTTPException(409,"Record storage exit before changing custodians")
        m=c.execute("""select m.restricted,u.role from memberships m join users u on u.id=m.user_id
                       where m.case_id=%s and m.user_id=%s and u.active""",(e["case_id"],b.recipient)).fetchone()
        if not m or m["role"] not in Ops or (e["sensitivity"]=="restricted" and not m["restricted"]):
            raise HTTPException(403,"Recipient needs role, case membership and evidence clearance")
        if custody_holds(c,eid):
            raise HTTPException(409,"Transfer on hold. Check outstanding inspections and high-priority findings.")
        tid=uuid4()
        c.execute("insert into transfers(id,evidence_id,sender,recipient,purpose,state) values (%s,%s,%s,%s,%s,'requested')",
                  (tid,eid,u["id"],b.recipient,b.purpose))
        event(c,e,u["id"],"TRANSFER_REQUESTED",{"transfer_id":str(tid),"recipient":str(b.recipient),"purpose":b.purpose},
              b.device_at.astimezone(timezone.utc) if b.device_at else None)
        notify(c,e,b.recipient,"TRANSFER_REQUESTED")
    return {"id":tid,"state":"requested"}

@router.post("/custody/{eid}/transfers/{tid}/decision",tags=["Custody"])
def decision(eid:UUID,tid:UUID,b:Verdict,u:A):
    role(u,*Ops)
    with db() as c:
        e=item(c,u,eid,write=True,lock=True)
        t=c.execute("select * from transfers where id=%s and evidence_id=%s for update",(tid,eid)).fetchone()
        if not t: raise HTTPException(404,"Transfer not found")
        if u["id"]!=t["recipient"]: raise HTTPException(403,"Only the named recipient can respond")
        if t["state"]!="requested" or e["custodian"]!=t["sender"]:
            raise HTTPException(409,"This transfer is no longer pending")
        if not b.accept:
            kind="TRANSFER_REJECTED"; state="rejected"
        elif custody_holds(c,eid):
            raise HTTPException(409,"Transfer on hold. Check outstanding inspections and high-priority findings.")
        elif queue_enabled():
            if c.execute("select 1 from outbox where evidence_id=%s and state in ('not_configured','failed') limit 1",(eid,)).fetchone():
                raise HTTPException(409,"This history has no continuous ledger record. Review it before transfer.")
            kind="TRANSFER_ACCEPTED_PENDING_LEDGER"; state="pending_ledger"
        elif os.getenv("FC2_ALLOW_LOCAL_CUSTODY")=="1" and os.getenv("FC2_LOCAL_HTTP")=="1":
            kind="TRANSFER_CONFIRMED_LOCAL_ONLY"; state="locally_confirmed"
            c.execute("update evidence set custodian=%s where id=%s",(u["id"],eid))
        else:
            raise HTTPException(503,"Custody cannot change until Fabric commitment is available")
        ev=event(c,e,u["id"],kind,{"transfer_id":str(tid),"sender":str(t["sender"]),"recipient":str(t["recipient"]),"reason":b.reason})
        c.execute("update transfers set state=%s,decision_at=now(),accept_event=%s where id=%s",(state,ev,tid))
        notify(c,e,t["sender"],kind)
    return {"state":state}

@router.post("/seals/{eid}/replacement",tags=["PEPTDS"])
async def replace_seal(eid:UUID,u:A,new_serial:str=Form(...),reason:str=Form(...,min_length=8,max_length=500),
                       reference:UploadFile=File(...)):
    role(u,"supervisor")
    b=await vault.upload(reference,cap(),picture=True)
    def replace():
        from ai_engine.vision import quality
        if quality(b[0])["issues"]: raise HTTPException(422,"Replacement reference must pass the quality gate")
        with db() as c:
            e=registration_locked(c,u,eid)
            old=c.execute("select * from seals where evidence_id=%s and replaced_at is null",(eid,)).fetchone()
            if not old: raise HTTPException(404,"Active seal not found")
            bid,h=vault.put(c,e["case_id"],b); sid=uuid4(); s=serial(new_serial)
            c.execute("update seals set replaced_at=now() where id=%s",(old["id"],))
            c.execute("""insert into seals(id,evidence_id,serial,reference_photo,applied_by,previous_id,replacement_reason,authorising_user)
                        values (%s,%s,%s,%s,%s,%s,%s,%s)""",(sid,eid,s,bid,u["id"],old["id"],reason,u["id"]))
            event(c,e,u["id"],"SEAL_REPLACED",{"old":old["serial"],"new":s,"reason":reason,"reference_sha256":h})
            notify(c,e,e["custodian"],"SEAL_REPLACED")
            return {"id":sid,"serial":s}
    return await run_in_threadpool(replace)

@router.post("/inspections/{eid}",status_code=202,tags=["PEPTDS"])
async def inspect(eid:UUID,u:A,seal_photo:UploadFile|None=File(None),object_photo:UploadFile|None=File(None),
                  object_view:Literal["front","back"]=Form("front"),manually_observed:str=Form("",max_length=48),
                  note:str=Form("",max_length=1000)):
    role(u,*Ops)
    if not seal_photo and not object_photo: raise HTTPException(422,"Add at least one authorised inspection photograph")
    b=await vault.upload(seal_photo,cap(),picture=True); o=await vault.upload(object_photo,cap(),picture=True)
    def enqueue():
        with db() as c:
            e=item(c,u,eid,write=True,lock=True); work(u,e,"expert","supervisor")
            if e["kind"]!="physical": raise HTTPException(422,"Select physical evidence")
            if o and u["role"] not in ("expert","supervisor"):
                raise HTTPException(403,"Only authorized examiners can submit object-level photos")
            if not c.execute("select 1 from inspections where evidence_id=%s and submitted_by=%s and status='queued' offset 4 limit 1",(eid,u["id"])).fetchone() is None:
                raise HTTPException(429,"Wait for existing inspections to finish")
            s=c.execute("select id from seals where evidence_id=%s and replaced_at is null",(eid,)).fetchone()
            sid,h1=vault.put(c,e["case_id"],b) if b else (None,None)
            oid,h2=vault.put(c,e["case_id"],o) if o else (None,None)
            iid=uuid4()
            c.execute("""insert into inspections(id,evidence_id,active_seal,seal_photo,object_photo,object_view,manual_serial,user_note,submitted_by)
                  values (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",(iid,eid,s["id"] if s else None,sid,oid,object_view,
                  serial(manually_observed) if manually_observed else None,note,u["id"]))
            c.execute("insert into jobs(id,inspection_id) values(%s,%s)",(uuid4(),iid))
            event(c,e,u["id"],"INSPECTION_SUBMITTED",{"inspection":str(iid),"seal_photo_sha256":h1,
                  "object_photo_sha256":h2,"note":note,"manual_serial":manually_observed or None})
            return {"id":iid,"status":"queued"}
    return await run_in_threadpool(enqueue)

@router.get("/inspections/{eid}/image/{image_kind}",tags=["PEPTDS"])
def image(eid:UUID,image_kind:Literal["baseline-seal","baseline-object","inspection-seal","inspection-object"],u:A,
          inspection_id:UUID|None=None,view:Literal["front","back"]="front"):
    with db() as c:
        e=item(c,u,eid)
        if image_kind=="baseline-seal":
            if inspection_id:
                r=c.execute("""select s.reference_photo as id from seals s join inspections i on i.active_seal=s.id
                               where s.evidence_id=%s and i.id=%s""",(eid,inspection_id)).fetchone()
            else:
                r=c.execute("select reference_photo as id from seals where evidence_id=%s and replaced_at is null",(eid,)).fetchone()
        elif image_kind=="baseline-object":
            r=c.execute("select blob_id as id from object_views where evidence_id=%s and view_label=%s",(eid,view)).fetchone()
        else:
            r=c.execute("select seal_photo,object_photo from inspections where evidence_id=%s and id=%s",(eid,inspection_id)).fetchone()
            if r: r={"id":r["seal_photo" if image_kind=="inspection-seal" else "object_photo"]}
        if not r or not r["id"]: raise HTTPException(404,"Photo not found")
        b,_=vault.load(c,e["case_id"],r["id"])
        audit(c,e["case_id"],u["id"],"INSPECTION_IMAGE_VIEWED",{"evidence_id":str(eid),"view":image_kind})
    return Response(vault.preview(b),media_type="image/png")

@router.post("/inspections/{eid}/{iid}/retry",tags=["PEPTDS"])
def retry(eid:UUID,iid:UUID,u:A):
    role(u,*Ops)
    with db() as c:
        e=item(c,u,eid,write=True,lock=True); work(u,e,"expert","supervisor")
        found=c.execute("select id from inspections where evidence_id=%s and id=%s and status='failed'",(eid,iid)).fetchone()
        if not found: raise HTTPException(409,"Only a failed inspection can be retried")
        c.execute("""update jobs set state='queued',attempts=0,locked_until=null,last_error=null,lease=null,available_at=now()
                    where inspection_id=%s""",(iid,))
        c.execute("update inspections set status='queued' where id=%s",(iid,))
        event(c,e,u["id"],"INSPECTION_REQUEUED",{"inspection":str(iid)})
    return {"status":"queued"}

@router.post("/reviews/{eid}/{eid_exception}",tags=["PEPTDS"])
def review(eid:UUID,eid_exception:UUID,b:Review,u:A):
    role(u,"supervisor")
    with db() as c:
        e=item(c,u,eid,write=True,lock=True)
        x=c.execute("""select x.*,i.submitted_by from exceptions x left join inspections i on i.id=x.inspection_id
             where x.id=%s and x.evidence_id=%s for update of x""",(eid_exception,eid)).fetchone()
        if not x or x["status"]!="open": raise HTTPException(409,"Exception is not open")
        if not b.reason.strip() or len(b.reason.strip())<8:
            raise HTTPException(422,"Record a specific finding of at least eight characters")
        digital=x["inspection_id"] is None and x["reasons"] and x["reasons"][0].get("code")=="HASH_MISMATCH"
        if x["submitted_by"]==u["id"] or (digital and x["reasons"][0]["submitted_by"]==str(u["id"])):
            raise HTTPException(403,"A different supervisor must review this finding")
        if digital and b.decision=="resolve":
            raw,_=vault.load(c,e["case_id"],e["original_id"])
            if digest(raw)!=e["reference_sha256"]:
                raise HTTPException(409,"The stored original must match its registered hash before release")
        c.execute("insert into reviews(id,exception_id,reviewer,decision,reason) values(%s,%s,%s,%s,%s)",
                (uuid4(),eid_exception,u["id"],b.decision,b.reason))
        state="resolved" if b.decision=="resolve" else "upheld"
        c.execute("update exceptions set status=%s where id=%s",(state,eid_exception))
        event(c,e,u["id"],"HUMAN_REVIEW",{"exception":str(eid_exception),"state":state,"reason":b.reason})
        notify(c,e,e["custodian"],"SUPERVISOR_REVIEW")
    return {"status":state}

@router.get("/storage",tags=["Custody"])
def locations(u:A):
    role(u,"custodian","supervisor")
    with db() as c:
        return c.execute("""select l.id,l.code,l.room,l.section,l.shelf,l.compartment,l.capacity,l.custodian,
            count(e.id) filter (where m.user_id is not null and (e.sensitivity='standard' or m.restricted)) as visible_occupancy
            from locations l left join evidence e on e.location_id=l.id left join memberships m on m.case_id=e.case_id and m.user_id=%s
            where l.custodian=%s or %s='supervisor' group by l.id order by l.code""",(u["id"],u["id"],u["role"])).fetchall()

@router.post("/storage",status_code=201,tags=["Custody"])
def add_location(b:Location,u:A):
    role(u,"supervisor")
    lid=uuid4()
    with db() as c:
        if not c.execute("select 1 from users where id=%s and active and role='custodian'",(b.custodian,)).fetchone():
            raise HTTPException(422,"Assign an active evidence custodian")
        c.execute("insert into locations values (%s,%s,%s,%s,%s,%s,%s,%s)",
                   (lid,b.code,b.room,b.section,b.shelf,b.compartment,b.capacity,b.custodian))
        audit(c,None,u["id"],"LOCATION_ADDED",{"location_id":str(lid)})
    return {"id":lid}

@router.post("/storage/{eid}/movement",tags=["Custody"])
def move(eid:UUID,b:Move,u:A):
    role(u,"custodian")
    with db() as c:
        e=registration_locked(c,u,eid);work(u,e)
        if e["kind"]!="physical": raise HTTPException(422,"Physical evidence only")
        if e["location_id"]==b.location_id: raise HTTPException(409,"No storage movement was requested")
        if b.location_id:
            loc=c.execute("select * from locations where id=%s and custodian=%s for update",(b.location_id,u["id"])).fetchone()
            if not loc: raise HTTPException(404,"Assigned storage location not found")
            if c.execute("select count(*) as n from evidence where location_id=%s",(b.location_id,)).fetchone()["n"]>=loc["capacity"]:
                raise HTTPException(409,"Storage location is full")
        c.execute("update evidence set location_id=%s where id=%s",(b.location_id,eid))
        event(c,e,u["id"],"STORAGE_MOVEMENT",{"prior":str(e["location_id"]) if e["location_id"] else None,
                "destination":str(b.location_id) if b.location_id else None,"reason":b.reason})
    return {"location_id":b.location_id}

@router.post("/packaging/{cid}/rules",status_code=201,tags=["PEPTDS"])
def packaging_rule(cid:UUID,b:Packaging,u:A):
    role(u,"supervisor")
    rid=uuid4()
    with db() as c:
        subject(c,u,cid,True)
        c.execute("""insert into packaging(id,case_id,category,container,handling,storage,guideline_ref,approved_by)
                      values (%s,%s,%s,%s,%s,%s,%s,%s)""",(rid,cid,b.category,b.container,b.handling,b.storage,b.guideline_ref,u["id"]))
        audit(c,cid,u["id"],"PACKAGING_RULE_RECORDED",{"id":str(rid),"category":b.category})
    return {"id":rid}

@router.get("/packaging/{eid}",tags=["PEPTDS"])
def packaging_for(eid:UUID,u:A):
    with db() as c:
        e=item(c,u,eid)
        r=c.execute("""select id,category,container,handling,storage,guideline_ref,approved_by,created_at from packaging
                      where case_id=%s and category=%s order by created_at desc limit 1""",(e["case_id"],e["category"])).fetchone()
        return {"state":"APPROVED_RULE_RECORDED" if r else "QUALIFIED_REVIEW_REQUIRED","rule":r}

@router.get("/exceptions",tags=["Review"])
def exceptions(u:A):
    with db() as c: return c.execute("""select x.*,e.reference,e.title from exceptions x join evidence e on e.id=x.evidence_id
        join memberships m on m.case_id=e.case_id where m.user_id=%s and (e.sensitivity='standard' or m.restricted)
        order by (x.status='open') desc,x.opened_at desc limit 100""",(u["id"],)).fetchall()

@router.get("/notifications",tags=["Monitoring"])
def notifications(u:A):
    with db() as c: return c.execute("""select n.* from notifications n join memberships m on m.case_id=n.case_id and m.user_id=n.user_id
        join evidence e on e.id=n.evidence_id
        where n.user_id=%s and (e.sensitivity='standard' or m.restricted) order by n.created_at desc limit 100""",(u["id"],)).fetchall()

@router.post("/notifications/{nid}/read",status_code=204,tags=["Monitoring"])
def read_notification(nid:UUID,u:A):
    with db() as c:
        if not c.execute("update notifications set read_at=coalesce(read_at,now()) where id=%s and user_id=%s returning id",(nid,u["id"])).fetchone():
            raise HTTPException(404,"Notification not found")

@router.get("/audit/{cid}",tags=["Monitoring"])
def audit_for(cid:UUID,u:A):
    role(u,"supervisor","judicial")
    with db() as c:
        m=subject(c,u,cid)
        if not m["restricted"]: raise HTTPException(403,"Case-wide audit requires clearance")
        return c.execute("select * from activity where case_id=%s order by created_at desc limit 150",(cid,)).fetchall()

@router.get("/metrics",tags=["Monitoring"])
def metrics(u:A):
    with db() as c:
        return c.execute("""with ev as (select e.* from evidence e join memberships m on m.case_id=e.case_id
             where m.user_id=%s and (e.sensitivity='standard' or m.restricted))
             select (select count(*) from cases c join memberships m on m.case_id=c.id where m.user_id=%s and c.status='open') as open_cases,
             (select count(*) from ev where kind='digital') as digital,
             (select count(*) from ev where kind='physical') as physical,
             (select count(*) from exceptions x join ev on ev.id=x.evidence_id where x.status='open') as open_exceptions,
             (select count(*) from transfers t join ev on ev.id=t.evidence_id where t.state in ('requested','pending_ledger')) as active_transfers,
             (select count(*) from outbox o join ev on ev.id=o.evidence_id where o.state='committed') as fabric_commits""",(u["id"],u["id"])).fetchone()

@router.get("/blockchain",tags=["Monitoring"])
def anchors(u:A,q:Annotated[str,Query(max_length=100)]="",offset:Annotated[int,Query(ge=0,le=50000)]=0):
    with db() as c:
        rows=c.execute("""select o.state,o.digest,o.tx_id,o.ledger_time,o.tries,o.last_error,e.reference,e.id evidence_id,
            ev.event_id,ev.seq,ev.event_type,ev.happened_at,ev.prev_hash,count(*) over() total
         from outbox o join evidence e on e.id=o.evidence_id join events ev on ev.event_id=o.event_id
         join memberships m on m.case_id=e.case_id where m.user_id=%s and (e.sensitivity='standard' or m.restricted)
         and (e.reference ilike %s or o.tx_id ilike %s or o.digest ilike %s or ev.event_type ilike %s)
         order by ev.happened_at desc,ev.event_id limit 25 offset %s""",(u['id'],*([f"%{q.strip()}%"]*4),offset)).fetchall()
        return {"status":"GATEWAY_CONFIGURED_NOT_PROOF" if os.getenv("FC2_FABRIC_URL") and os.getenv("FC2_GATEWAY_TOKEN") else ("QUEUED_FOR_LAPTOP" if queue_enabled() else "FABRIC_NOT_CONFIGURED"),"events":rows,"total":rows[0]["total"] if rows else 0}

@router.post("/blockchain/{eid}/verify",tags=["Monitoring"])
def ledger_check(eid:UUID,u:A):
    from .ledger import verify
    with db() as c:
        e=item(c,u,eid)
        rows=c.execute("""select ev.*,u.role,o.state,o.tx_id,o.digest,o.ledger_time from events ev join users u on ev.actor=u.id
          left join outbox o on ev.event_id=o.event_id and ev.evidence_id=o.evidence_id
          where ev.evidence_id=%s order by ev.seq""",(eid,)).fetchall()
    result=verify(rows)
    with db() as c:
        item(c,u,eid)
        audit(c,e['case_id'],u['id'],'FABRIC_VERIFICATION',dict(result,evidence_id=str(eid)))
    return result

@router.get("/models",tags=["Monitoring"])
def models(u:A):
    from ai_engine.vision import readiness
    with db() as c:
        rr=c.execute("select model_key,version,sha256,metrics,status,created_at from models order by created_at desc limit 50").fetchall()
        return {"runtime":readiness(),"registered_artifacts":rr}

@router.post("/models",status_code=201,tags=["Monitoring"])
def register_model(b:ModelRecord,u:A):
    role(u,"supervisor")
    mid=uuid4()
    with db() as c:
        c.execute("insert into models(id,model_key,version,sha256,metrics,reviewed_by) values(%s,%s,%s,%s,%s,%s)",
                  (mid,b.model_key,b.version,b.sha256,Jsonb({"validation_note":b.validation_note}),u["id"]))
        audit(c,None,u["id"],"MODEL_METADATA_REGISTERED",{"ref":str(mid)})
    return {"id":mid,"status":"REGISTERED_NOT_LOADED"}

@router.get("/inspections/{eid}/{iid}/regions",tags=["PEPTDS"])
def regions(eid:UUID,iid:UUID,u:A,view:Literal["seal","object"]="seal"):
    """The rectangles represent baseline differences, never an AI-generated heatmap."""
    from PIL import ImageDraw
    from io import BytesIO
    with db() as c:
        e=item(c,u,eid)
        i=c.execute("select * from inspections where evidence_id=%s and id=%s and status='completed'",(eid,iid)).fetchone()
        if not i: raise HTTPException(404,"Completed inspection not found")
        v=i["result"]["seal_comparison" if view=="seal" else "condition"]
        boxes=v.get("regions_in_reference"); shape=v.get("reference_size")
        if not boxes or not shape: raise HTTPException(404,"No measured difference regions exist")
        r=(c.execute("select reference_photo as bid from seals where id=%s and evidence_id=%s",(i["active_seal"],eid)).fetchone()
            if view=="seal" else c.execute("select blob_id as bid from object_views where evidence_id=%s and view_label=%s",(eid,i["object_view"])).fetchone())
        if not r: raise HTTPException(404,"No corresponding reference photo")
        b,_=vault.load(c,e["case_id"],r["bid"])
        audit(c,e["case_id"],u["id"],"BASELINE_CHANGE_REGIONS_VIEWED",{"evidence_id":str(eid),"view":view})
    result=vault.read_image(b); result.thumbnail((1200,1200))
    sx,sy=result.width/shape[0],result.height/shape[1]
    draw=ImageDraw.Draw(result)
    for x,y,w,h in boxes:
        draw.rectangle((int(x*sx),int(y*sy),int((x+w)*sx),int((y+h)*sy)),outline=(255,64,34),width=4)
    f=BytesIO(); result.save(f,format="PNG")
    return Response(f.getvalue(),media_type="image/png")

# Scope every original, historical seal, object view and inspection file to its parent evidence.
FILES="""select id as eid,original_id as bid from evidence where original_id is not null
union select evidence_id,reference_photo from seals
union select evidence_id,blob_id from object_views
union select evidence_id,seal_photo from inspections where seal_photo is not null
union select evidence_id,object_photo from inspections where object_photo is not null"""

@router.get("/processing",tags=["Monitoring"])
def processing(u:A):
    with db() as c:
        return c.execute(f"""with files as ({FILES}), scoped as (
           select distinct p.blob_id,p.state,p.archive_state,b.size_bytes,p.details->'quality'->>'state' as quality
           from files f join evidence e on e.id=f.eid join memberships m on m.case_id=e.case_id
           join processing p on p.blob_id=f.bid join blobs b on b.id=p.blob_id where m.user_id=%s and (e.sensitivity='standard' or m.restricted))
           select count(*) total,coalesce(sum(size_bytes::bigint+28),0) encrypted_bytes,count(*) filter(where state='verified') verified,
           count(*) filter(where quality='RECAPTURE') recapture,
           count(*) filter(where archive_state='verified') archived,
           count(*) filter(where state='failed' or archive_state='failed') failed from scoped""",(u['id'],)).fetchone()

@router.get("/processing/{eid}",tags=["Monitoring"])
def processing_details(eid:UUID,u:A):
    with db() as c:
        item(c,u,eid)
        return c.execute(f"""with files as ({FILES}) select b.filename,p.blob_id,p.state,p.checked_at,
            p.details,p.attempts,p.error_code,p.archive_state,p.archived_at,p.archive_error,p.archive_sha256
            from files f join processing p on f.bid=p.blob_id join blobs b on b.id=p.blob_id
            where f.eid=%s order by b.created_at""",(eid,)).fetchall()

@router.post("/processing/{eid}/{bid}/retry",tags=["Monitoring"])
def retry_processing(eid:UUID,bid:UUID,u:A):
    role(u,"supervisor","expert","custodian","officer","investigator")
    with db() as c:
        e=item(c,u,eid,lock=True)
        work(u,e,"supervisor","expert")
        updated=c.execute(f"""with files as ({FILES})
             update processing set
             attempts=case when state='failed' then 0 else attempts end,
             state=case when state='failed' then 'queued' else state end,
             available_at=case when state='failed' then now() else available_at end,
             archive_attempts=case when archive_state='failed' then 0 else archive_attempts end,
             archive_state=case when archive_state='failed' then 'waiting' else archive_state end,
             archive_at=case when archive_state='failed' then now() else archive_at end
             where blob_id=%s and exists(select 1 from files where eid=%s and bid=%s)
             and (state='failed' or archive_state='failed') returning blob_id""",(bid,eid,bid)).fetchone()
        if not updated:raise HTTPException(409,"No failed job for that evidence file")
        audit(c,e["case_id"],u["id"],"INTAKE_RETRY",{"blob":str(bid)})
        return {"queued":True}

from fastapi import BackgroundTasks

@router.get("/experiments",tags=["AI"])
def experiments(u:A):
    from .lab import summary
    return summary()

@router.post("/experiments",status_code=202,tags=["AI"])
def train_research(tasks:BackgroundTasks,u:A):
    if os.getenv("FC2_WEB_ONLY")=="1":raise HTTPException(409,"Run training on the laptop dashboard.")
    role(u,"supervisor")
    from .lab import launch
    return launch(tasks,u['id'])

@router.get("/inspections/{eid}/{iid}/heatmap/{kind}",tags=["AI"])
def heatmap(eid:UUID,iid:UUID,kind:Literal["patchcore","expanded","classification","seal","object"],u:A):
    import numpy as np,cv2 as cv
    with db() as c:
        e=item(c,u,eid)
        i=c.execute("select * from inspections where id=%s and evidence_id=%s and status='completed'",(iid,eid)).fetchone()
        if not i:raise HTTPException(404,"Inspection unavailable")
        result=i['result']
        if kind in ('patchcore','expanded','classification'):
            data=result.get('research',{}).get('maps',{}).get(kind)
            bid=i['seal_photo' if kind in ('patchcore','expanded') else 'object_photo']
        else:
            data=result['seal_comparison' if kind=='seal' else 'condition'].get('difference_grid')
            r=(c.execute("select reference_photo as bid from seals where evidence_id=%s and id=%s",(eid,i['active_seal'])).fetchone()
               if kind=='seal' else c.execute("select blob_id as bid from object_views where evidence_id=%s and view_label=%s",(eid,i['object_view'])).fetchone())
            bid=r['bid'] if r else None
        if not data or not bid:raise HTTPException(404,"No measured map for this image")
        raw,_=vault.load(c,e['case_id'],bid)
        audit(c,e["case_id"],u["id"],"HEATMAP_VIEWED",{"inspection":str(iid),"kind":kind})
    image=vault.read_image(raw)
    image.thumbnail((960,960))
    bgr=cv.cvtColor(np.asarray(image),cv.COLOR_RGB2BGR)
    score=cv.resize(np.array(data,np.uint8),image.size,interpolation=cv.INTER_LINEAR)
    color=cv.applyColorMap(score,cv.COLORMAP_INFERNO)
    weight=(score.astype(np.float32)/255*.85)[:,:,None]
    overlay=(bgr*(1-weight)+color*weight).astype(np.uint8)
    return Response(cv.imencode('.png',overlay)[1].tobytes(),media_type='image/png')
