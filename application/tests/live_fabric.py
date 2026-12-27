"""Run ONLY inside the isolated Fabric launcher. No mocked submissions."""
import hashlib,os,json,uuid,time,statistics,math
from pathlib import Path
from .test_fc2 import pg,actors,case,evidence,call
from backend import worker,ledger
from backend.db import db
import httpx
def main():
    url=os.environ['FC2_FABRIC_URL'];secret=os.environ['FC2_GATEWAY_TOKEN']
    assert url=='http://127.0.0.1:8787'
    assert Path(os.environ['FC24_HOME'],'fc2channel.block').is_file()
    clocks=[]
    fixtures=pg.__wrapped__()
    database=next(fixtures)
    os.environ['FC2_ALLOW_LOCAL_CUSTODY']='0'
    accounts=actors.__wrapped__(database)
    users=next(accounts)
    try:
        caseid=case.__wrapped__(users)
        police,sender=users['officer'];lab,recipient=users['expert'];judge=users['judicial'][0]
        eid=evidence(users,caseid,'FC24 isolated integration')
        report={'channel':'fc2channel','contract':'fc2_anchors','evidence':eid,'msps':ledger.request(url,secret,'/ready')['msps']}
        route='/custody/'+eid+'/transfers'
        tid=call(police,'POST',route,201,json={'recipient':recipient,'purpose':'Laboratory verification'})['id']
        result=call(lab,'POST',route+'/'+tid+'/decision',json={'accept':True,'reason':'Received for examination'})
        assert result['state']=='pending_ledger'
        def detail():return call(police,'GET','/evidence/'+eid)
        def check():return call(judge,'POST','/blockchain/'+eid+'/verify')
        assert check()['status']=='NOT_FULLY_COMMITTED'
        assert call(users['outside'][0],'POST','/blockchain/'+eid+'/verify',404)
        for n in range(3):
            assert detail()['evidence']['custodian']==sender
            start=time.perf_counter()
            assert worker.anchor_once()
            clocks.append((time.perf_counter()-start)*1000)
            row=detail()['timeline'][n]
            print('Event',n+1,row['event_type'],row['ledger_status'],row['tx_id'],flush=True)
            assert row['ledger_status']=='committed'
        d=detail()
        assert d['evidence']['custodian']==recipient and d['transfers'][0]['state']=='committed'
        assert d['transfers'][0]['blockchain_tx']==row['tx_id']
        report['custody']=[dict(stage=r['event_type'],tx_id=r['tx_id'],time_ms=round(ms,2),digest=r['event_hash'],event_id=r['event_id']) for r,ms in zip(d['timeline'],clocks)]
        report['verification']=check();assert report['verification']['status']=='VERIFIED'
        assert call(judge,'GET','/blockchain?q='+row['tx_id'])['total']==1
        with db() as c:
            first=c.execute('select ev.*,u.role from events ev join users u on u.id=ev.actor where evidence_id=%s order by seq',(eid,)).fetchone()
        payload=ledger.checkpoint(first)
        replay=ledger.request(url,secret,'/v1/anchors',payload)
        assert replay['submitted']==False and replay['tx_id']==d['timeline'][0]['tx_id']
        report['replay_returned_original']=True
        try:ledger.receipt(url,secret,dict(payload,digest='f'*64),True)
        except httpx.HTTPStatusError as err:assert err.response.status_code==409
        else:raise AssertionError('Incorrect hash accepted')
        report['altered_digest_rejected']=True
        print('Verified custody and negative checks',flush=True)
        if os.getenv("FC24_PREVIEW"):
            from .explorer import check_browser
            check_browser(row["tx_id"])
        bench=[]
        started=time.perf_counter()
        for n in range(24):
            ev=str(uuid.uuid4())
            p=dict(event_id=ev,subject=str(uuid.uuid4()),sequence=1,previous='0'*64,stage='REGISTER',
                binding='0'*64,org='lab' if n%2 else 'police',digest=hashlib.sha256(ev.encode()).hexdigest())
            t=time.perf_counter()
            tx,ts=ledger.receipt(url,secret,p)
            bench.append(dict(org=p['org'],tx_id=tx,ms=round((time.perf_counter()-t)*1000,2),event_id=ev))
        duration=time.perf_counter()-started
        times=sorted(x['ms'] for x in bench)
        report['benchmark']=dict(sample=bench,elapsed_seconds=round(duration,4),commits=len(times),throughput=round(len(times)/duration,3),
            median_ms=round(statistics.median(times),2),p95_ms=times[math.ceil(.95*len(times))-1],maximum_ms=max(times),minimum_ms=min(times))
        print({k:v for k,v in report['benchmark'].items() if k!='sample'},flush=True)
        Path(os.getenv('FC24_REPORT',str(Path(os.environ['FC24_HOME'])/'report.json'))).write_text(json.dumps(report,indent=2))
    finally:
        accounts.close();fixtures.close()
if __name__=='__main__':main()
