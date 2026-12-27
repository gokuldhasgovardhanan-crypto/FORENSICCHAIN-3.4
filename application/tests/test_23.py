from tests.test_fc2 import pg,actors,call
from scripts.fiction import picture
from ai_engine import neural,vision
from backend import intake
import hashlib
from pathlib import Path

def test_ocr_and_quality():
    raw=picture()
    result=vision.ocr(raw,'FC-DEMO100',None)
    assert result['source'].startswith('PaddleOCR') and result['outcome']=='MATCH'
    assert vision.ocr(raw,'FC-DEMO101',None)['outcome']=='POTENTIAL_MISMATCH'
    img=picture(kind='watch')
    info=intake.inspect(img,dict(sha256=hashlib.sha256(img).hexdigest(),size_bytes=len(img),content_type='image',object_view=True))
    assert info['classifier']['scope']=='SYNTHETIC_RESEARCH_ONLY'
    assert 'maps' not in info['classifier']

def test_lab(actors,tmp_path,monkeypatch):
    monkeypatch.setenv('FC23_RUNS',str(tmp_path))
    normal=actors['officer'][0]
    supervisor=actors['supervisor'][0]
    original=neural.sha(neural.BASE/'heads.pt')
    call(normal,'POST','/experiments',403)
    run=call(supervisor,'POST','/experiments',202)
    summary=call(normal,'GET','/experiments')
    assert summary['runs'][0]['id']==run['id']
    assert summary['runs'][0]['state']=='completed'
    assert summary['served']['artifact']==original==neural.sha(neural.BASE/'heads.pt')
    assert summary['runs'][0]['metrics']['patchcore']['n']==40
