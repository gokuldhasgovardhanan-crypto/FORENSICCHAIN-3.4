"""Integration tests on disposable PostgreSQL. Fabric receipts use a test adapter."""
from datetime import datetime,timezone

from psycopg import connect
from backend import worker
from scripts.fiction import picture
from tests.test_fc2 import pg,actors,case,call,evidence,physical


def mismatch(user,eid,data=b"Edited sample"):
    return call(user,"POST","/verification/"+eid,files={"file":("sample.txt",data)})


def transfer(actors,eid,status=201):
    return call(actors["officer"][0],"POST",f"/custody/{eid}/transfers",status,
                json={"recipient":actors["custodian"][1],"purpose":"Testing lab handover"})


def test_digest_hold(actors,case):
    officer=actors["officer"][0]
    sup=actors["supervisor"][0]
    eid=evidence(actors,case)
    assert "exception_id" not in mismatch(actors["judicial"][0],eid)
    assert call(officer,"GET","/evidence/"+eid)["custody_holds"]==[]
    result=mismatch(officer,eid)
    xid=result["exception_id"]
    assert result["custody_holds"]==["review"]
    assert mismatch(officer,eid)["exception_id"]==xid
    assert call(officer,"POST","/verification/"+eid)["custody_holds"]==["review"]
    assert len([r for r in call(sup,"GET","/notifications") if r["evidence_id"]==eid])==1
    transfer(actors,eid,409)
    uri=f"/reviews/{eid}/{xid}"
    finding={"decision":"resolve","reason":"Confirmed the incorrect comparison file was selected"}
    call(officer,"POST",uri,403,json=finding)
    call(sup,"POST",uri,422,json={"decision":"resolve","reason":" "*10})
    call(sup,"POST",uri,json=finding)
    d=call(officer,"GET","/evidence/"+eid)
    assert d["custody_holds"]==[] and d["local_chain_valid"]
    assert len(d["exceptions"])==1 and d["exceptions"][0]["finding"]==finding["reason"]
    assert d["exceptions"][0]["reporter"]==actors["officer"][1]
    assert call(officer,"GET","/reports/"+eid).content.startswith(b"%PDF")
    transfer(actors,eid)


def test_two_sources_and_self_review(actors,case):
    s=actors["supervisor"][0]
    e=evidence(actors,case)
    x=mismatch(s,e)["exception_id"]
    y=mismatch(actors["officer"][0],e,b"Different change")["exception_id"]
    assert x!=y
    decision={"decision":"resolve","reason":"Checked file selection and reference"}
    call(s,"POST",f"/reviews/{e}/{x}",403,json=decision)
    call(s,"POST",f"/reviews/{e}/{y}",json=decision)
    transfer(actors,e,409)


def test_recipient_can_decline_during_hold(actors,case):
    u=actors["officer"][0]
    eid=evidence(actors,case)
    tid=transfer(actors,eid)["id"]
    xid=mismatch(u,eid)["exception_id"]
    call(actors["supervisor"][0],"POST",f"/reviews/{eid}/{xid}",json={"decision":"uphold","reason":"Unexplained discrepancy in supplied copy"})
    uri=f"/custody/{eid}/transfers/{tid}/decision"
    recipient=actors["custodian"][0]
    call(recipient,"POST",uri,409,json={"accept":True,"reason":"Unable to proceed"})
    assert call(recipient,"POST",uri,json={"accept":False,"reason":"Hold this item"})["state"]=="rejected"
    transfer(actors,eid,409)


def test_late_discrepancy_prevents_custody_change(actors,case,monkeypatch):
    monkeypatch.setenv("FC2_FABRIC_URL","https://fabric.test.invalid")
    monkeypatch.setenv("FC2_GATEWAY_TOKEN","test-adapter")
    u=actors["officer"][0]
    eid=evidence(actors,case)
    tid=transfer(actors,eid)["id"]
    recipient=actors["custodian"][0]
    uri=f"/custody/{eid}/transfers/{tid}/decision"
    assert call(recipient,"POST",uri,json={"accept":True,"reason":"Lab receipt"})["state"]=="pending_ledger"
    mismatch(u,eid)
    monkeypatch.setattr(worker,"submit_checkpoint",lambda *args:("1"*64,datetime.now(timezone.utc)))
    for _ in range(3):assert worker.anchor_once()
    d=call(u,"GET","/evidence/"+eid)
    assert d["transfers"][0]["state"]=="rejected"
    assert d["evidence"]["custodian"]==actors["officer"][1]
    assert d["timeline"][-1]["event_type"]=="TRANSFER_HELD_AFTER_COMMIT"
    assert d["local_chain_valid"]


def test_inspection_blocks_before_result(actors,case,pg):
    e=physical(actors,case,"FC-CHECK33")
    u=actors["officer"][0]
    iid=call(u,"POST","/inspections/"+e,202,files={"seal_photo":("a.png",picture("FC-CHECK33"))})["id"]
    assert call(u,"GET","/evidence/"+e)["custody_holds"]==["waiting"]
    transfer(actors,e,409)
    with connect(pg[0]) as c:
        c.execute("update fc2.inspections set status='failed' where id=%s",(iid,))
    assert call(u,"GET","/evidence/"+e)["custody_holds"]==["failed"]
    transfer(actors,e,409)


def test_release_rechecks_vault(actors,case,monkeypatch):
    import base64
    e=evidence(actors,case)
    xid=mismatch(actors["officer"][0],e)["exception_id"]
    uri=f"/reviews/{e}/{xid}"
    supervisor=actors["supervisor"][0]
    with monkeypatch.context() as bad_key:
        bad_key.setenv("FC2_VAULT_KEY",base64.b64encode(bytes(32)).decode())
        call(supervisor,"POST",uri,409,json={"decision":"resolve","reason":"Test failed original authentication"})
    d=call(supervisor,"GET","/evidence/"+e)
    assert d["exceptions"][0]["status"]=="open" and d["exceptions"][0]["finding"] is None
    transfer(actors,e,409)


def test_inspection_after_request(actors,case):
    e=physical(actors,case,"FC-AFTER33")
    tid=transfer(actors,e)["id"]
    call(actors["expert"][0],"POST","/inspections/"+e,202,files={"seal_photo":("a.png",picture("FC-AFTER33"))})
    uri=f"/custody/{e}/transfers/{tid}/decision"
    call(actors["custodian"][0],"POST",uri,409,json={"accept":True,"reason":"Inspection pending"})
    assert call(actors["officer"][0],"GET","/evidence/"+e)["evidence"]["custodian"]==actors["officer"][1]
