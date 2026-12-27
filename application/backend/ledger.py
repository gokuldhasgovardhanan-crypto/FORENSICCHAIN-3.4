"""Shared Fabric wire format and read-only, case-scoped verification."""
from datetime import datetime
from urllib.parse import urlsplit
import os,hashlib,re,httpx
from .db import chain_ok

ZERO='0'*64
def checkpoint(row):
    kind=row['event_type']
    stage={'EVIDENCE_REGISTERED':'REGISTER','TRANSFER_REQUESTED':'REQUEST',
        'TRANSFER_ACCEPTED_PENDING_LEDGER':'ACCEPT','TRANSFER_REJECTED':'REJECT'}.get(kind,'EVENT')
    if kind=='TRANSFER_CONFIRMED_LOCAL_ONLY':raise ValueError('Local history cannot be promoted')
    binding=ZERO
    if stage in ('REQUEST','REJECT','ACCEPT'):
        binding=hashlib.sha256(('fc24:'+row['data']['transfer_id']+':'+row['data']['recipient']).encode()).hexdigest()
    return dict(event_id=str(row['event_id']),subject=str(row['evidence_id']),sequence=row['seq'],
                previous=row['prev_hash'],digest=row['event_hash'],stage=stage,binding=binding,
                org='lab' if row['role']=='expert' else 'police')

def request(url,token,path,payload=None):
    parsed=urlsplit(url)
    local=os.getenv('FC2_LOCAL_HTTP')=='1' and parsed.hostname in {'127.0.0.1','localhost','fabric-gateway'}
    if (parsed.scheme!='https' and not (local and parsed.scheme=='http')) or parsed.username or parsed.password or parsed.query or parsed.fragment or len(token)<32:
        raise ValueError('Invalid Fabric configuration')
    with httpx.Client(timeout=45,follow_redirects=False,trust_env=False) as client:
        r=client.request('POST' if payload else 'GET',url.rstrip('/')+path,headers={'Authorization':'Bearer '+token},json=payload)
        r.raise_for_status()
        return r.json()
def receipt(url,token,payload,verify=False):
    v=request(url,token,'/v1/verify' if verify else '/v1/anchors',payload)
    expected=('LabMSP','Org2MSP') if payload['org']=='lab' else ('PoliceMSP','Org1MSP')
    if (v.get('status')!='COMMITTED' or v.get('replicas')!=3 or v.get('msp') not in expected or
        any(v.get(k)!=val for k,val in payload.items() if k!='org') or not re.fullmatch('[a-f0-9]{64}',v.get('tx_id',''))):
        raise ValueError('Receipt mismatch')
    ts=datetime.fromisoformat(v['transaction_timestamp'].replace('Z','+00:00'))
    if ts.utcoffset() is None:raise ValueError('Missing timestamp offset')
    return v['tx_id'],ts
def verify(rows):
    result=dict(events=len(rows),verified=0,replicas=0)
    if not rows or not chain_ok(rows) or any(r['digest']!=r['event_hash'] for r in rows):
        return dict(result,status='LOCAL_MISMATCH')
    if any(r['state']!='committed' for r in rows):return dict(result,status='NOT_FULLY_COMMITTED')
    url=os.getenv('FC2_FABRIC_URL');token=os.getenv('FC2_GATEWAY_TOKEN')
    if not (url and token):return dict(result,status='GATEWAY_UNAVAILABLE')
    try:
        for row in rows:
            tx,ts=receipt(url,token,checkpoint(row),True)
            if tx!=row['tx_id'] or ts!=row['ledger_time']:return dict(result,status='RECEIPT_MISMATCH')
            result['verified']+=1
        head=request(url,token,'/v1/head/'+str(rows[-1]['evidence_id']))
        if any(head[k]!=rows[-1][col] for k,col in [('sequence','seq'),('digest','event_hash'),('tx_id','tx_id')]):
            return dict(result,status='HEAD_CHANGED')
        return dict(result,status='VERIFIED',replicas=3)
    except httpx.HTTPStatusError as e:
        return dict(result,status='RECEIPT_MISMATCH' if e.response.status_code==409 else 'GATEWAY_UNAVAILABLE')
    except (ValueError,KeyError,TypeError):return dict(result,status='RECEIPT_MISMATCH')
    except httpx.HTTPError:return dict(result,status='GATEWAY_UNAVAILABLE')
