"""Invoke only through native/network.py in an isolated synthetic Fabric lab."""
from pathlib import Path
import json,os,subprocess,tempfile,shutil
base=Path(__file__).resolve().parent
root=Path(os.environ['FC24_HOME']).resolve()
if os.environ.get('FC2_FABRIC_URL')!='http://127.0.0.1:8787' or not (root/'fc2channel.block').exists():
    raise SystemExit('Isolated three-organisation lab required')
ids=json.loads((root/'identities.json').read_text())
orgs=[]
for name in ('police','lab','judicial'):
    a=ids[name]
    if not a['endpoint'].startswith('127.0.0.1:'):raise ValueError('Only the local network is allowed')
    identity={'name':name,'clientPrivateKey':{'path':a['key']},'clientSignedCert':{'path':a['cert']}}
    orgs.append({'mspid':a['msp'],'identities':{'certificates':[identity]},
                 'peers':[{'endpoint':a['endpoint'],'tlsCACerts':{'path':a['tls']},'grpcOptions':{'ssl-target-name-override':'localhost'}}]})
network={'name':'FORENSICCHAIN local','version':'2.0.0','caliper':{'blockchain':'fabric'},
         'channels':[{'channelName':'fc2channel','contracts':[{'id':'fc2_anchors'}]}],'organizations':orgs}
rounds=[dict(label='register-'+str(rate),txNumber=24,rateControl={'type':'fixed-rate','opts':{'tps':rate}},workload={'module':'register.js'}) for rate in (2,6)]
bench={'test':{'name':'FORENSICCHAIN','description':'Independent synthetic register writes, alternating police and lab','workers':{'type':'local','number':1},'rounds':rounds}}
with tempfile.TemporaryDirectory(dir=base) as tmp:
    wd=Path(tmp)
    shutil.copy(base/'register.js',wd)
    for name,obj in [('network',network),('bench',bench)]: (wd/(name+'.json')).write_text(json.dumps(obj))
    subprocess.run([str(base/'node_modules/.bin/caliper'),'launch','manager','--caliper-workspace',str(wd),'--caliper-networkconfig','network.json','--caliper-benchconfig','bench.json','--caliper-flow-only-test'],check=True,cwd=wd,timeout=140)
    shutil.copy(wd/'report.html',root/'caliper.html')
    print('Report saved to local Fabric state directory.')
