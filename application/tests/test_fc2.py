import base64,os,socket
from datetime import datetime,timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
import pytest,pgserver
from psycopg import connect,errors
from fastapi.testclient import TestClient
os.environ["FC2_LOCAL_HTTP"]="1"
os.environ["FC2_AUTH_PROVIDER"]="local"
from backend.main import app
from backend.auth import PH
from backend.db import install,digest
from backend import worker
from ai_engine.vision import quality,visual
from scripts.fiction import picture

PW="only-testing-at-least-32-characters"
NOW=datetime(2026,12,12,10,tzinfo=timezone.utc).isoformat()

@pytest.fixture(scope="module")
def pg():
    with TemporaryDirectory(prefix="fc2-test-") as tmp:
        path=Path(tmp)/"pg"
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
        pgserver.initdb(["-U","postgres","--auth-host=trust","--auth-local=trust","--no-locale","--encoding=UTF8"],pgdata=path,timeout=15)
        pgserver.pg_ctl(["-w","-t","10","-l",str(Path(tmp)/"pg.log"),"-o",f"-c unix_socket_directories= -h 127.0.0.1 -p {port}","start"],
                        pgdata=path,timeout=15)
        owner=f"postgresql://postgres@127.0.0.1:{port}/postgres"
        role=owner.replace("postgres@","fc2_runtime@")
        try:
            with connect(owner,autocommit=True) as c:
                c.execute("create role fc2_runtime login; create role anon login")
            install(owner,grants=True)
            os.environ.update(FC2_DATABASE_URL=role,FC2_VAULT_KEY=base64.b64encode(os.urandom(32)).decode(),FC2_ALLOW_LOCAL_CUSTODY="1")
            yield owner,role
        finally:
            pgserver.pg_ctl(["-w","-t","8","-m","fast","stop"],pgdata=path,timeout=12)

def call(c,method,uri,status=200,**kw):
    r=c.request(method,"/api/v1"+uri,**kw)
    assert r.status_code==status,r.text[:1600]
    return r if status==204 or "application/pdf" in r.headers.get("content-type","") else r.json()

@pytest.fixture(scope="module")
def actors(pg):
    users={}
    h=PH.hash(PW)
    with connect(pg[0],autocommit=True) as c:
        for name,role in [("officer","officer"),("expert","expert"),("supervisor","supervisor"),("outside","investigator"),
                          ("admin","administrator"),("custodian","custodian"),("judicial","judicial")]:
            uid=uuid4();mail=name+"@lab.invalid"
            c.execute("insert into fc2.users(id,email,name,role,password_hash) values (%s,%s,%s,%s,%s)",(uid,mail,name,role,h))
            client=TestClient(app,client=("127.0.0."+str(len(users)+2),4000))
            call(client,"POST","/auth/login",json={"email":mail,"password":PW,"role":role})
            users[name]=(client,str(uid))
    yield users
    for c,u in users.values(): c.close()

@pytest.fixture(scope="module")
def case(actors):
    officer,_=actors["officer"]
    e=call(officer,"POST","/cases",201,json=dict(reference="CASE-DEMO-001",title="Fictional theft",category="theft",
                    description="synthetic",incident_at=NOW,location="Mock Street",department="Training"))
    for m in ("expert","supervisor","custodian","judicial"):
        call(officer,"POST","/cases/"+e["id"]+"/members",json={"user_id":actors[m][1],"restricted":m!="judicial"})
    return e["id"]

def evidence(actors,case,title="Test note",sens="standard"):
    return call(actors["officer"][0],"POST","/digital-evidence",201,data={"case_id":case,"title":title,"category":"document","sensitivity":sens},
                 files={"file":("note.txt",b"Fictional statement", "text/plain")})["id"]

def physical(actors,case,serial="FC-DEMO100"):
    return call(actors["officer"][0],"POST","/physical-evidence",201,data={"case_id":case,"title":"Mock watch","category":"jewellery","seal_serial":serial},
                 files={"seal_photo":("seal.png",picture(serial),"image/png"),"object_front":("front.png",picture(kind="watch"),"image/png")})["id"]

def test_permissions(actors,case,pg):
    out=actors["outside"][0]
    call(out,"GET","/cases/"+case,404)
    eid=evidence(actors,case,sens="restricted")
    call(out,"GET","/evidence/"+eid,404)
    call(actors["judicial"][0],"GET","/evidence/"+eid,404)
    call(actors["admin"][0],"GET","/evidence/"+eid,404)
    with connect(pg[1],autocommit=True) as c:
        with pytest.raises(errors.InsufficientPrivilege): c.execute("update fc2.events set seq=1")
    with connect(pg[0],autocommit=True) as c:
        with pytest.raises(errors.IntegrityConstraintViolation): c.execute("update fc2.evidence set title='changed'")
    anon=pg[0].replace("postgres@","anon@")
    with connect(anon,autocommit=True) as c:
        with pytest.raises(errors.InsufficientPrivilege): c.execute("select * from fc2.evidence")

def test_sha_vault_pdf(actors,case,pg):
    u=actors["officer"][0]; eid=evidence(actors,case)
    b=b"Fictional statement"
    got=call(u,"POST","/verification/"+eid)
    assert got["state"]=="VERIFIED" and got["original_sha256"]==digest(b)
    assert call(u,"POST","/verification/"+eid,files={"file":("copy.txt",b+b"!")})["state"]=="HASH_MISMATCH"
    assert u.get("/api/v1/evidence/"+eid+"/original").content==b
    with connect(pg[0]) as c:
        raw=c.execute("select b.ciphertext from fc2.blobs b join fc2.evidence e on e.original_id=b.id where e.id=%s",(eid,)).fetchone()[0]
        assert b not in bytes(raw)
    assert call(u,"GET","/reports/"+eid).content.startswith(b"%PDF")
    d=call(u,"GET","/evidence/"+eid)
    assert d["local_chain_valid"] and "committed" not in [x["ledger_status"] for x in d["timeline"]]

def test_inspection_review_and_replacement(actors,case):
    u=actors["officer"][0]; sup=actors["supervisor"][0]; exp=actors["expert"][0]
    eid=physical(actors,case)
    call(u,"POST","/physical-evidence",409,data={"case_id":case,"title":"Duplicate","category":"jewellery","seal_serial":"FC-DEMO100"},
         files={"seal_photo":("s.png",picture(),"image/png")})
    iid=call(exp,"POST","/inspections/"+eid,202,data={"manually_observed":"FC-DEMO101"},
        files={"seal_photo":("seal.png",picture(change=True),"image/png"),
               "object_photo":("front.png",picture(kind="watch"),"image/png")})["id"]
    j=worker.claim();assert str(j["inspection_id"])==iid;worker.run_job(j)
    d=call(u,"GET","/evidence/"+eid)
    r=d["inspections"][0]["result"]
    assert r["risk"]=="CRITICAL_EXCEPTION" and r["seal_comparison"]["regions_in_reference"]
    assert r["object_comparison"]["state"]=="VISUALLY_CONSISTENT"
    assert u.get("/api/v1/inspections/"+eid+"/image/inspection-seal",params={"inspection_id":iid}).headers["content-type"]=="image/png"
    assert r["research"]["category"]["suggestion"] in {"jewellery","wallet","keys","electronics"}
    assert r["research"]["siamese"]["cosine"]>.99
    assert r["research"]["patchcore"]["memory_size"]==256
    for mode in ("seal","patchcore","classification","object"):
        path=f"/api/v1/inspections/{eid}/{iid}/heatmap/{mode}"
        assert u.get(path).content.startswith(b"\x89PNG")
        assert actors["outside"][0].get(path).status_code==404
    x=d["exceptions"][0]
    call(u,"POST","/custody/"+eid+"/transfers",409,json={"recipient":actors["custodian"][1],"purpose":"Training handoff"})
    call(u,"POST","/reviews/"+eid+"/"+x["id"],403,json={"decision":"resolve","reason":"Reviewed simulated seal"})
    assert any(n["kind"]=="INSPECTION_EXCEPTION" for n in call(sup,"GET","/notifications"))
    call(sup,"POST","/reviews/"+eid+"/"+x["id"],json={"decision":"resolve","reason":"Reviewed simulated seal"})
    call(sup,"POST","/seals/"+eid+"/replacement",data={"new_serial":"FC-DEMO200","reason":"Documented authorized change"},
         files={"reference":("new.png",picture("FC-DEMO200"),"image/png")})
    ss=call(sup,"GET","/evidence/"+eid)["seals"]
    assert len(ss)==2 and ss[0]["serial"]=="FC-DEMO200" and ss[1]["replaced_at"]

def test_custody_local_unambiguously_labeled(actors,case,monkeypatch):
    a=actors["officer"][0]; b=actors["custodian"][0]; e=evidence(actors,case,"Local custody note")
    payload={"recipient":actors["custodian"][1],"purpose":"Authorized lab analysis","device_at":NOW}
    call(actors["supervisor"][0],"POST","/custody/"+e+"/transfers",403,json=payload)
    t=call(a,"POST","/custody/"+e+"/transfers",201,json=payload)["id"]
    call(a,"POST","/custody/"+e+"/transfers",409,json=payload)
    call(a,"POST",f"/custody/{e}/transfers/{t}/decision",403,json={"accept":True,"reason":"wrong actor"})
    monkeypatch.delenv("FC2_ALLOW_LOCAL_CUSTODY")
    call(b,"POST",f"/custody/{e}/transfers/{t}/decision",503,json={"accept":True,"reason":"ready"})
    assert call(a,"GET","/evidence/"+e)["evidence"]["custodian"]==actors["officer"][1]
    monkeypatch.setenv("FC2_ALLOW_LOCAL_CUSTODY","1")
    got=call(b,"POST",f"/custody/{e}/transfers/{t}/decision",json={"accept":True,"reason":"received in demo"})
    assert got["state"]=="locally_confirmed"
    d=call(a,"GET","/evidence/"+e)
    assert d["evidence"]["custodian"]==actors["custodian"][1] and d["local_chain_valid"]
    assert d["transfers"][0]["blockchain_tx"] is None
    call(b,"POST",f"/custody/{e}/transfers/{t}/decision",409,json={"accept":True,"reason":"duplicate"})

def test_failed_inspection_can_retry(actors,case,pg,monkeypatch):
    a=actors["officer"][0]; eid=physical(actors,case,"FC-DEMO300")
    iid=call(a,"POST","/inspections/"+eid,202,data={"manually_observed":"FC-DEMO300"},
       files={"seal_photo":("seal.png",picture("FC-DEMO300"),"image/png")})["id"]
    def fail(**kwargs): raise RuntimeError()
    with monkeypatch.context() as mp:
        mp.setattr(worker,"inspection",fail)
        for n in range(3):
            with connect(pg[0],autocommit=True) as c:
                c.execute("update fc2.jobs set available_at=now() where inspection_id=%s",(iid,))
            worker.run_job(worker.claim())
    assert call(a,"GET","/evidence/"+eid)["inspections"][0]["status"]=="failed"
    call(a,"POST",f"/inspections/{eid}/{iid}/retry")
    worker.run_job(worker.claim())
    assert call(a,"GET","/evidence/"+eid)["inspections"][0]["status"]=="completed"

def test_cv_validation():
    assert quality(picture())["state"]=="PASS"
    from PIL import Image
    from io import BytesIO
    b=BytesIO();Image.new("RGB",(300,300),"white").save(b,format="PNG")
    assert quality(b.getvalue())["state"]=="RECAPTURE"
    assert visual(picture(),picture(change=True),"seal")["state"]=="POTENTIAL_VISIBLE_CHANGE"
    assert visual(picture(kind="watch"),picture(kind="watch"),"object")["state"]=="VISUALLY_CONSISTENT"
    assert visual(picture(kind="watch"),picture(),"object")["state"] in {"POTENTIAL_MISMATCH","INCONCLUSIVE"}

def test_csrf_and_invalid_files(actors,case):
    a=actors["officer"][0]
    call(a,"POST","/auth/logout",403,headers={"Origin":"https://unauthorized.invalid"})
    call(a,"POST","/digital-evidence",422,data={"case_id":case,"title":"Invalid","category":"document"},files={"file":("x.html",b"<html>Unsafe</html>")})
    assert TestClient(app).get("/api/v1/evidence").status_code==401

def test_metrics_and_storage(actors,case):
    a=actors["officer"][0]; sup=actors["supervisor"][0]
    d=call(a,"GET","/metrics")
    assert d["digital"]>=1 and d["physical"]>=1 and d["fabric_commits"]==0
    loc=call(sup,"POST","/storage",201,json={"code":"MOCK-SHELF","room":"Room","section":"S","shelf":"A","compartment":"One",
        "capacity":1,"custodian":actors["custodian"][1]})
    assert any(r["id"]==loc["id"] for r in call(actors["custodian"][0],"GET","/storage"))

def test_anchor_worker_reconciles_interruption_without_advancing_custody_early(actors,case,pg,monkeypatch):
    """Test via a private Python stub only, NOT against a Fabric network."""
    a=actors["officer"][0]; b=actors["custodian"][0]
    monkeypatch.setenv("FC2_FABRIC_URL","https://fabric.test.invalid")
    monkeypatch.setenv("FC2_GATEWAY_TOKEN","fake-for-adapter-test-only")
    e=evidence(actors,case,"Ledger recovery test")
    payload={"recipient":actors["custodian"][1],"purpose":"Simulated ledger interruption"}
    t=call(a,"POST","/custody/"+e+"/transfers",201,json=payload)["id"]
    assert call(b,"POST",f"/custody/{e}/transfers/{t}/decision",json={"accept":True,"reason":"Ready for guarded change"})["state"]=="pending_ledger"
    assert call(a,"GET","/evidence/"+e)["evidence"]["custodian"]==actors["officer"][1]
    seen=[]
    def adapter(url,token,checkpoint):
        seen.append(checkpoint)
        if len(seen)==1:
            raise TimeoutError()
        return "0"*63+"1",datetime.now(timezone.utc)
    monkeypatch.setattr(worker,"submit_checkpoint",adapter)
    assert worker.anchor_once()
    assert call(a,"GET","/evidence/"+e)["timeline"][0]["ledger_status"]=="retry"
    with connect(pg[0],autocommit=True) as c:
        c.execute("update fc2.outbox set next_attempt=now() where evidence_id=%s",(e,))
    assert worker.anchor_once() and worker.anchor_once()
    d=call(a,"GET","/evidence/"+e)
    assert d["evidence"]["custodian"]==actors["officer"][1]
    assert worker.anchor_once()
    d=call(a,"GET","/evidence/"+e)
    assert d["evidence"]["custodian"]==actors["custodian"][1]
    assert d["transfers"][0]["state"]=="committed"
    assert seen[0]==seen[1]
    assert [x["sequence"] for x in seen]==[1,1,2,3]
    assert set(seen[0])=={"event_id","subject","sequence","previous","digest","stage","binding","org"}

def test_supabase_syn26(pg,monkeypatch):
    from backend import provider
    import httpx
    from backend import db as database
    original_connect=database.connect
    def loopback_connect(dsn,**kwargs):
        assert dsn==pg[1]
        assert kwargs.pop("sslmode")=="verify-full"
        kwargs.pop("sslrootcert")
        return original_connect(dsn,**kwargs)
    monkeypatch.setattr(database,"connect",loopback_connect)
    monkeypatch.setenv("FC2_AUTH_PROVIDER","supabase")
    monkeypatch.setenv("FC2_PUBLISHABLE_KEY","sb_publishable_test")
    uid=uuid4()
    with connect(pg[0]) as c:
        c.execute(Path("scripts/fixtures/syn26.sql").read_text())
        c.execute("""create schema auth;create table auth.users(id uuid,email text,email_confirmed_at timestamptz,deleted_at timestamptz,is_anonymous boolean)""")
        c.execute("insert into auth.users values(%s,'linked@example.org',now(),null,false)",(uid,))
        c.execute(Path("scripts/link_supabase.sql").read_text().replace("REPLACE_WITH_CONFIRMED_USER_UUID",str(uid)))
    client=TestClient(app)
    identity={"email":"linked@example.org","email_confirmed_at":NOW,"id":str(uid)}
    sent=[]
    used=set()
    def mock(req):
        import json
        if req.url.path=="/auth/v1/otp":
            sent.append(json.loads(req.content))
            return httpx.Response(200,json={})
        if req.url.path=="/auth/v1/verify":
            data=json.loads(req.content)
            assert data['type']=='email'
            if data['token']!='01234567' or data['token'] in used:return httpx.Response(403)
            used.add(data['token'])
            return httpx.Response(200,json={"access_token":"fixture","expires_in":3600})
        assert req.url.host=="ubsimocadhuendyvyyvm.supabase.co"
        if req.url.path=="/auth/v1/token":
            return httpx.Response(200,json={"access_token":"fixture","expires_in":3600})
        assert req.url.path=="/auth/v1/user" and req.headers["Authorization"]=="Bearer fixture"
        return httpx.Response(200,json=identity)
    real=httpx.Client
    monkeypatch.setattr(provider.httpx,"Client",lambda **kw:real(transport=httpx.MockTransport(mock),**kw))
    body=dict(role='officer',email='linked@example.org')
    assert call(client,'GET','/auth/methods')['email_code']
    for target in [dict(body,email='other@example.org'),dict(body,role='expert'),body,body]:
        assert call(client,'POST','/auth/email/request',202,json=target)=={'status':'REQUEST_RECEIVED'}
    assert sent==[dict(email=body['email'],create_user=False)]
    call(client,'GET','/auth/me',401)
    call(client,'POST','/auth/email/verify',422,json=dict(body,code='x'))
    call(client,'POST','/auth/email/verify',401,json=dict(body,code='00000000'))
    verified=call(client,'POST','/auth/email/verify',json=dict(body,code='01234567'))
    assert verified['role']=='officer' and 'access_token' not in verified
    call(client,'POST','/auth/logout',204)
    call(client,'POST','/auth/email/verify',401,json=dict(body,code='01234567'))
    used.clear()
    call(client,'POST','/auth/email/verify',401,json=dict(body,role='administrator',code='01234567'))
    call(client,'GET','/auth/me',401)
    credentials={"role":"officer","email":"linked@example.org","password":PW}
    call(client,"POST","/auth/login",401,json=dict(credentials,role="administrator"))
    result=call(client,"POST","/auth/login",json=credentials)
    assert result["provider"]=="supabase"
    assert len(call(client,"GET","/cases"))==3
    metrics=call(client,"GET","/metrics")
    assert metrics["physical"]==metrics["digital"]==3 and metrics["active_transfers"]==2
    assert call(client,"GET","/processing")["total"]==6
    events=0
    for e in call(client,"GET","/evidence"):
        eid=e["id"]
        detail=call(client,"GET","/evidence/"+eid)
        assert detail["local_chain_valid"] and len(detail["transfers"])==1
        events+=len(detail["timeline"])
        if e["kind"]=="digital":
            assert call(client,"POST","/verification/"+eid)["state"]=="VERIFIED"
        else:
            image=client.get("/api/v1/inspections/"+eid+"/image/baseline-seal")
            assert image.status_code==200 and image.content.startswith(b"\x89PNG")
    assert events==19
    call(client,"POST","/auth/logout",204)
    identity["id"]=str(uuid4())
    call(client,"POST","/auth/login",401,json=credentials)
    identity["id"]=str(uid);identity["email_confirmed_at"]=None
    call(client,"POST","/auth/login",401,json=credentials)
    monkeypatch.delenv("FC2_PUBLISHABLE_KEY")
    call(client,"POST","/auth/login",503,json=credentials)

def test_selected_role_never_grants_access(actors):
    with TestClient(app) as client:
        data=dict(email="officer@lab.invalid",password=PW)
        call(client,"POST","/auth/login",422,json=data)
        call(client,"POST","/auth/login",401,json=dict(data,role="administrator"))
        call(client,"GET","/auth/me",401)
        assert call(client,"POST","/auth/login",json=dict(data,role="officer"))["role"]=="officer"
        call(client,"GET","/users",403)

def test_web_queue_needs_real_worker(actors,case,monkeypatch):
    a=actors["officer"][0]; b=actors["custodian"][0]
    monkeypatch.delenv("FC2_FABRIC_URL",raising=False)
    monkeypatch.delenv("FC2_GATEWAY_TOKEN",raising=False)
    monkeypatch.setenv("FC2_QUEUE_FABRIC","1")
    e=evidence(actors,case,"Remote queue test")
    t=call(a,"POST","/custody/"+e+"/transfers",201,json={"recipient":actors["custodian"][1],"purpose":"Paired deployment test"})["id"]
    assert call(b,"POST",f"/custody/{e}/transfers/{t}/decision",json={"accept":True,"reason":"Await signed receipt"})["state"]=="pending_ledger"
    assert not worker.anchor_once()
    d=call(a,"GET","/evidence/"+e)
    assert d["evidence"]["custodian"]==actors["officer"][1]
    assert all(x["ledger_status"]=="queued" for x in d["timeline"])

def test_custody_timing():
    from ai_engine.custody import screen
    assert screen(0,None)['state']=='INSUFFICIENT_HISTORY'
    assert screen(1,10)['state']=='NO_TIMING_FLAG'
    assert screen(10,900)['state']=='REVIEW_TIMING'
