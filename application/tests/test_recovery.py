"""No real users, provider network or email delivery."""
import base64
from contextlib import contextmanager
from uuid import uuid4
import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from backend import recovery as rec

origin = "https://app.example.org"
email = "owner@example.org"
prefix = "/auth/recovery/"
password = "synthetic-only-phrase"
code = "test-only-recovery-code"
payload = dict(email=email, password=password, code=code)

class Connection:
    def __init__(self):
        self.uid, self.row, self.sql, self.sent = uuid4(), None, [], []
        self.profile = dict(id=str(self.uid),email=email,email_confirmed_at="yes")
        self.status = 200
    def execute(self,sql,params=None):
        self.sql.append(sql)
        if "select id from users" in sql:
            self.result = dict(id=self.uid) if params==(email,) else None
        if "insert into password_recovery" in sql:
            self.row = dict(id=self.uid,sealed=params[1])
        if "join password_recovery" in sql:
            self.result = self.row if params==(email,) else None
        if "delete from password_recovery where user_id" in sql:
            self.row = None
        return self
    def fetchone(self):
        return self.result
    def handle(self,req):
        self.sent.append(req)
        assert req.url.host=="ubsimocadhuendyvyyvm.supabase.co"
        if req.url.path.endswith("/recover"):
            assert self.row is not None, "Encrypted verifier must exist before provider mail request"
            assert req.url.params['redirect_to']==origin+"/reset-password"
            assert b'code_challenge' in req.content and b'code_verifier' not in req.content
        if req.url.path.endswith("/token"):
            assert req.url.params["grant_type"]=="pkce" and b'code_verifier' in req.content
            return httpx.Response(self.status,json={"access_token":"test"})
        if req.url.path.endswith("/user"):
            assert req.headers['authorization']=="Bearer test"
            return httpx.Response(200,json=self.profile)
        return httpx.Response(200,json={})

@pytest.fixture()
def setup(monkeypatch):
    conn=Connection()
    @contextmanager
    def database():
        yield conn
    app=FastAPI()
    app.include_router(rec.router)
    client=TestClient(app,base_url=origin,headers={'Origin':origin})
    for k,v in dict(FC2_AUTH_PROVIDER="supabase",FC2_RESET_URL=origin+"/reset-password",
        FC2_PUBLISHABLE_KEY="sb_publishable_example", FC2_VAULT_KEY=base64.b64encode(bytes(32)).decode()).items():
        monkeypatch.setenv(k,v)
    monkeypatch.setattr(rec,'db',database)
    monkeypatch.setattr(rec.auth,'over_limit',lambda *a:False)
    cls=httpx.Client
    monkeypatch.setattr(rec.httpx,'Client',lambda **kw:cls(transport=httpx.MockTransport(conn.handle),**kw))
    return client,conn

def test_request_privacy_and_origin(setup):
    cl,c=setup
    req=lambda addr:cl.post(prefix+'request',json={'email':addr})
    unknown=req('missing@example.org')
    assert not c.sent and unknown.status_code==202
    assert cl.post(prefix+'request',json={'email':email},headers={'origin':'https://wrong.example.org'}).status_code==403
    assert req(email).json()==unknown.json() and len(c.sent)==1

def test_success_and_replay(setup):
    cl,c=setup
    cl.post(prefix+'request',json={'email':email})
    r=cl.post(prefix+'complete',json=payload)
    assert r.status_code==204 and not r.content
    assert [v.method for v in c.sent]==['POST','POST','GET','PUT','POST']
    assert any('delete from sessions' in sql for sql in c.sql)
    assert cl.post(prefix+'complete',json=payload).status_code==400
    assert len(c.sent)==5

@pytest.mark.parametrize("reason",["short","expired","mismatch","mfa","tamper","limited","wrong-address"])
def test_rejection(setup,reason,monkeypatch):
    cl,c=setup
    cl.post(prefix+'request',json={'email':email})
    data=payload.copy()
    if reason=='short':data['password']='tiny'
    if reason=='expired':c.status=400
    if reason=='mismatch':c.profile['id']=str(uuid4())
    if reason=='mfa':c.profile['factors']=[{'status':'verified'}]
    if reason=='tamper':c.row['sealed']=bytes(60)
    if reason=='limited':monkeypatch.setattr(rec.auth,'over_limit',lambda *a:True)
    if reason=='wrong-address':data['email']='other@example.org'
    result=cl.post(prefix+'complete',json=data)
    assert result.status_code in (400,403,422,429)
    assert not any(v.method=='PUT' for v in c.sent)
    assert not any('delete from sessions' in q for q in c.sql)
    assert code not in result.text and password not in result.text


def test_verifier_storage_failure_does_not_send(setup,monkeypatch):
    cl,c=setup
    execute=c.execute
    def fail_on_store(sql,params=None):
        if "insert into password_recovery" in sql:
            raise RuntimeError("test database failure")
        return execute(sql,params)
    monkeypatch.setattr(c,"execute",fail_on_store)
    assert cl.post(prefix+'request',json={'email':email}).status_code==202
    assert not c.sent
    assert c.row is None


def test_accepted_mail_survives_audit_failure(setup,monkeypatch):
    cl,c=setup
    execute=c.execute
    def fail_on_audit(sql,params=None):
        if "insert into activity" in sql:
            raise RuntimeError("test audit failure")
        return execute(sql,params)
    monkeypatch.setattr(c,"execute",fail_on_audit)
    assert cl.post(prefix+'request',json={'email':email}).status_code==202
    assert len(c.sent)==1 and c.row is not None
    monkeypatch.setattr(c,"execute",execute)
    assert cl.post(prefix+'complete',json=payload).status_code==204
