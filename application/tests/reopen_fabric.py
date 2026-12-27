from backend import ledger
import os,json
from pathlib import Path
url=os.environ['FC2_FABRIC_URL'];token=os.environ['FC2_GATEWAY_TOKEN']
f=Path(os.environ['FC24_HOME'])/'report.json'
report=json.loads(f.read_text())
p=ledger.request(url,token,'/v1/head/'+report['evidence'])
assert p['tx_id']==report['custody'][-1]['tx_id']
print('Verified after restart:',p['tx_id'])
