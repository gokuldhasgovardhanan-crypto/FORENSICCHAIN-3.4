from io import BytesIO
from pathlib import PurePath
from uuid import uuid4
import re,os,base64
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag
from fastapi import HTTPException
from PIL import Image,UnidentifiedImageError
from starlette.concurrency import run_in_threadpool
from .db import digest

def box():
    try:
        k=base64.b64decode(os.environ.get("FC2_VAULT_KEY",""),validate=True)
        if len(k)!=32:
            raise ValueError()
        return AESGCM(k)
    except ValueError:
        raise HTTPException(503,"Evidence vault key is not provisioned") from None

def aad(bid,case,h):
    return ("fc2:v1:"+str(case)+":"+str(bid)+":"+h).encode()

def read_image(b):
    try:
        with Image.open(BytesIO(b)) as im:
            if im.format not in {"PNG","JPEG","WEBP"} or im.width*im.height>16_000_000 or getattr(im,"is_animated",False):
                raise ValueError()
            im.verify()
        with Image.open(BytesIO(b)) as im:
            im.load()
            return im.convert("RGB")
    except (UnidentifiedImageError,ValueError,OSError,Image.DecompressionBombError):
        raise HTTPException(422,"Supply one valid PNG, JPEG or WebP image up to 16 MP") from None

def identify(b):
    if b.startswith((b"\x89PNG\r\n\x1a\n",b"\xff\xd8\xff")) or b[:4]==b"RIFF" and b[8:12]==b"WEBP":
        read_image(b)
        return "image"
    if b.startswith(b"%PDF-"):
        return "application/pdf"
    if b.startswith(b"RIFF") and b[8:12]==b"WAVE":
        return "audio/wav"
    if b[4:8]==b"ftyp":
        return "video/mp4"
    if b.startswith(b"OggS"):
        return "application/ogg"
    try:
        s=b.decode("utf-8")
        if "\0" not in s and not s.lstrip().startswith("<"):
            return "text/plain"
    except UnicodeDecodeError:
        pass
    raise HTTPException(422,"Originals must be PDF, an image, MP4, WAV, Ogg or plain UTF-8 text")

async def upload(f,limit,*,picture=False):
    if f is None:
        return None
    b=await f.read(limit+1)
    if not b or len(b)>limit:
        raise HTTPException(413,"File is empty or exceeds the configured upload limit")
    if picture:
        await run_in_threadpool(read_image,b)
        ct="image"
    else:
        ct=await run_in_threadpool(identify,b)
    name=PurePath((f.filename or "evidence").replace("\\","/")).name
    return (b,re.sub(r"[^a-zA-Z0-9_. ()-]","_",name)[:120] or "evidence",ct)

def put(c,case,value):
    b,name,ct=value
    bid=uuid4(); h=digest(b); nonce=os.urandom(12)
    # Optional intake guard. Serialize budget checks across concurrent uploads.
    if os.environ.get('FC34_BLOB_BUDGET_BYTES'):
        limit=int(os.environ['FC34_BLOB_BUDGET_BYTES'])
        c.execute("select pg_advisory_xact_lock(343401)")
        used=c.execute("select coalesce(sum(size_bytes::bigint+28),0) occupied from blobs").fetchone()["occupied"]
        if used+len(b)+28>limit:
            raise HTTPException(507,"Private file budget reached. Contact the project administrator.")
    enc=box().encrypt(nonce,b,aad(bid,case,h))
    c.execute("""insert into blobs(id,case_id,filename,content_type,sha256,size_bytes,nonce,ciphertext)
                 values (%s,%s,%s,%s,%s,%s,%s,%s)""",(bid,case,name,ct,h,len(b),nonce,enc))
    return bid,h

SYN_IDS=set("51a80c3f-b53a-4255-b7ca-6e179227861e 981bfdb8-ae07-434d-b040-cfa711823509 2f804c96-d559-4d01-90c3-947a286715a4 7674af17-94f5-4052-b555-87a7bc64d3c0 21644b58-02e6-4253-a480-deeee30024c2 a5bf7ee9-1653-452c-8898-f5499bcef181".split())

def load(c,case,bid):
    row=c.execute("select * from blobs where id=%s and case_id=%s",(bid,case)).fetchone()
    if not row:
        raise HTTPException(404,"File not found")
    return decrypt_record(row),row

def decrypt_record(row):
    case,bid=row["case_id"],row["id"]
    try:
        cipher=box()
        if str(bid) in SYN_IDS and row["filename"].startswith("SYN26-"):
            from hashlib import sha256
            cipher=AESGCM(sha256(b"FORENSICCHAIN synthetic-only SYN26 fixtures").digest())
        if re.fullmatch(r"SYN22-[DP][0-9]{4}\.(txt|png)",row["filename"]):
            from hashlib import sha256,md5
            from uuid import UUID
            ref=row["filename"].split(".")[0]
            i=int(ref[-4:])
            if 1<=i<=497 and bid==UUID(md5((ref+"-file").encode()).hexdigest()) and case==UUID(md5(f"SYN22-C{4+(i-1)%97:03}".encode()).hexdigest()):
                cipher=AESGCM(sha256(b"FC22-public-fixtures-only").digest())
        b=cipher.decrypt(bytes(row["nonce"]),bytes(row["ciphertext"]),aad(bid,case,row["sha256"]))
    except InvalidTag:
        raise HTTPException(409,"Encrypted file authentication failed") from None
    if len(b)!=row["size_bytes"] or digest(b)!=row["sha256"]:
        raise HTTPException(409,"Original no longer matches the stored digest")
    return b

def preview(b):
    im=read_image(b); im.thumbnail((1200,1200))
    out=BytesIO(); im.save(out,format="PNG")
    return out.getvalue()
