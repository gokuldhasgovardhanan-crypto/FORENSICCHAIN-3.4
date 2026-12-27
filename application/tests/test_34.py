from .test_fc2 import pg,actors,case,call
import pytest,hashlib,os,csv
from backend import intake,vault
from backend.db import db
from fastapi import HTTPException
from ai_engine.calibration import calibrate
from research.dataset import generate,load
from pathlib import Path

def test_calibration():
    assert .2<calibrate([.1,.2,.75,.8],[0,0,1,1])<.75
    with pytest.raises(ValueError):calibrate([0,0],[0,0])
    with pytest.raises(ValueError):calibrate([float('nan'),1],[0,1])

def test_cvat_identity_groups(tmp_path):
    generate(tmp_path,5)
    assert len(load(tmp_path))==30
    p=tmp_path/'manifest.csv'
    s=p.read_text()
    p.write_text(s.replace(',train,',',test,',1))
    with pytest.raises(ValueError,match='multiple splits'):load(tmp_path)
    p.write_text(s)
    img=next((tmp_path/'images').glob('*.jpg'))
    img.write_bytes(img.read_bytes()+b'x')
    with pytest.raises(ValueError,match='changed file'):load(tmp_path)

def test_recovery_and_budget(actors,case,monkeypatch):
    data=b'private mock file'
    with db() as c:
        bid,h=vault.put(c,case,(data,'demo.txt','text/plain'))
        r=c.execute('select * from blobs where id=%s',(bid,)).fetchone()
        copy=b'FC22'+bytes(r.pop('nonce'))+bytes(r.pop('ciphertext'))
    digest=lambda b:hashlib.sha256(b).hexdigest()
    assert intake.restore(r,copy,digest(copy))==data
    changed=copy[:-1]+bytes([copy[-1]^1])
    with pytest.raises(ValueError):intake.restore(r,changed,digest(copy))
    with pytest.raises(HTTPException):intake.restore(r,changed,digest(changed))
    monkeypatch.setenv('FC34_BLOB_BUDGET_BYTES','1')
    with pytest.raises(HTTPException) as exc:
        with db() as c:vault.put(c,case,(data,'demo.txt','text/plain'))
    assert exc.value.status_code==507
    assert 'encrypted_bytes' in call(actors['officer'][0],'GET','/processing')

def test_full_fixture_restore(pg,tmp_path):
    """Independent offline copies. No hosted requests or live DB credentials."""
    from psycopg import connect
    from scripts.expand import batch

    from .test_fc2 import pg as fresh
    original=os.environ.get('FC2_DATABASE_URL'),os.environ.get('FC2_VAULT_KEY')
    cluster=fresh.__wrapped__()
    try:
        admin,_=next(cluster)
        with connect(admin) as c:
            c.execute(Path('scripts/fixtures/syn26.sql').read_text())
            c.execute(batch(1,497))
        with db() as c:
            rows=c.execute('select * from blobs').fetchall()
        assert len(rows)==1000
        for r in rows:
            package=b'FC22'+bytes(r.pop('nonce'))+bytes(r.pop('ciphertext'))
            file=tmp_path/(str(r['id'])+'.bin')
            file.write_bytes(package)
            checksum=hashlib.sha256(package).hexdigest()
            assert hashlib.sha256(intake.restore(r,file.read_bytes(),checksum)).hexdigest()==r['sha256']
    finally:
        cluster.close()
        os.environ['FC2_DATABASE_URL'],os.environ['FC2_VAULT_KEY']=original

def test_model_comparison():
    from scripts.fiction import picture
    from ai_engine import neural
    result=neural.analyze(picture())
    assert result['expanded']['model_sha256']==neural.sha(neural.BASE/'expanded.pt')
    assert len(result['maps']['expanded'])==10
