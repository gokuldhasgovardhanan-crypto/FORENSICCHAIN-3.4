from tests.test_fc2 import pg
from backend.db import db,chain_ok
from backend import vault
from pathlib import Path
from psycopg import connect
from scripts.expand import batch
def test_all(pg):
    with connect(pg[0]) as c:
        c.execute(Path('scripts/fixtures/syn26.sql').read_text())
        c.execute(batch(1,497))
        c.execute(batch(1,3))
    with db() as c:
        for table,total in [('cases',100),('evidence',1000),('processing',1000),('transfers',1000),('seals',500)]:
            assert c.execute(f'select count(*) as n from {table}').fetchone()['n']==total
        for r in c.execute('select case_id,id from blobs').fetchall():
            data,row=vault.load(c,r['case_id'],r['id'])
            assert len(data)==row['size_bytes']
        for e in c.execute('select id from evidence').fetchall():
            assert chain_ok(c.execute('select * from events where evidence_id=%s order by seq',(e['id'],)).fetchall())

def test_worker_and_archive(pg,monkeypatch):
    from backend import intake
    from uuid import uuid4
    import httpx
    # Each test can run independently.
    with db() as c:
        if not c.execute('select 1 from blobs').fetchone():
            with connect(pg[0]) as owner:
                owner.execute(Path('scripts/fixtures/syn26.sql').read_text())
    monkeypatch.delenv('FC2_STORAGE_SECRET',raising=False)
    assert not intake.step(True)
    assert intake.step()
    with db() as c:
        f=c.execute("select * from processing where state='verified' limit 1").fetchone()
        assert f['details']['sha256'] and f['archive_state']=='waiting'
    real=httpx.Client
    saved={}
    def request(req):
        if '/bucket/' in req.url.path: return httpx.Response(200,json={'public':False})
        if req.method=='POST':
            assert req.headers["x-upsert"]=='false' and req.content.startswith(b'FC22')
            if 'data' in saved:return httpx.Response(409)
            saved['data']=req.content
            return httpx.Response(200)
        return httpx.Response(200,content=saved['data'] if saved.get('fixed') else b'corrupt')
    monkeypatch.setenv('FC2_STORAGE_SECRET','sb_secret_test')
    monkeypatch.setattr(intake.httpx,'Client',lambda **kw:real(transport=httpx.MockTransport(request),**kw))
    assert intake.step(True)
    with db() as c:
        r=c.execute("select * from processing where blob_id=%s",(f['blob_id'],)).fetchone()
        assert r['archive_state']=='waiting' and not r['archived_at'] and r['archive_error']
        c.execute("update processing set archive_at=now() where blob_id=%s",(f['blob_id'],))
    saved['fixed']=True
    assert intake.step(True)
    with db() as c:
        r=c.execute("select * from processing where blob_id=%s",(f['blob_id'],)).fetchone()
        assert r['archive_state']=='verified' and r['archived_at']
    job=intake.claim()
    with db() as c:
        c.execute("update processing set available_at=now()-interval '2 days' where blob_id=%s",(job['blob_id'],))
    recovered=intake.claim()
    assert recovered['blob_id']==job['blob_id'] and recovered['token']!=job['token']
