"""Generate deterministic, exclusively fictional SYN22 fixtures for isolated tests."""
import hashlib,io,base64,json,uuid,sys
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

def make(i,k):
    ref=f'SYN22-{k}{i:04}'
    c=4+(i-1)%97
    case=str(uuid.UUID(hashlib.md5(f'SYN22-C{c:03}'.encode()).hexdigest()))
    bid=str(uuid.UUID(hashlib.md5((ref+'-file').encode()).hexdigest()))
    if k=='D':
        raw=f'SYNTHETIC ONLY | {ref}\nTraining site {c:03} | sample {i}\n'.encode()
    else:
        im=Image.new('1',(504,240),1)
        ImageDraw.Draw(im).text((252,120),f'T{i:04}',font=ImageFont.truetype('DejaVuSans.ttf',100),anchor='mm',fill=0)
        f=io.BytesIO();im.save(f,'PNG',optimize=True);raw=f.getvalue()
    h=hashlib.sha256(raw).hexdigest()
    nonce=hashlib.sha256((bid+h).encode()).digest()[:12]
    key=hashlib.sha256(b'FC22-public-fixtures-only').digest()
    ct=AESGCM(key).encrypt(nonce,raw,f'fc2:v1:{case}:{bid}:{h}'.encode())
    return [i,k,h,base64.b64encode(nonce+ct).decode()]

def batch(lo,hi):
    entries=[make(i,k) for i in range(lo,hi+1) for k in 'DP']
    return Path(__file__).with_name('batch.sql').read_text().replace('__PAYLOAD__',json.dumps(entries,separators=(',',':')))
if __name__=='__main__': print(batch(int(sys.argv[1]),int(sys.argv[2])))
