from pathlib import Path
import os,secrets
p=Path(__file__).resolve().parents[1]/'.env.gateway'
if not p.exists():
    with os.fdopen(os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'w') as f:
        f.write('FC2_GATEWAY_TOKEN='+secrets.token_hex(32)+'\n')
