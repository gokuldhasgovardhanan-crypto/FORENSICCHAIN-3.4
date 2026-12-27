"""Automatic authenticated intake and a separate, retryable encrypted archive."""
import os,hashlib,httpx
from uuid import uuid4
from psycopg.types.json import Jsonb
from .db import db
from . import vault
from ai_engine.vision import quality,BUILD
from .provider import ORIGIN
BUCKET="fc22-evidence"

def inspect(raw,record):
    if len(raw)!=record["size_bytes"] or hashlib.sha256(raw).hexdigest()!=record["sha256"]:
        raise ValueError("File integrity mismatch")
    kind=vault.identify(raw)
    if kind!=record["content_type"]:raise ValueError("Type mismatch")
    details={"version":"2.2","type":kind,"bytes":len(raw),"sha256":record["sha256"]}
    if kind=="image":
        details.update(quality=quality(raw),engine=BUILD)
        if not details["quality"]["issues"] and record.get("object_view"):
            try:
                from ai_engine.neural import analyze
                model=analyze(obj=raw)
                model.pop("maps",None)
                details["classifier"]=model
            except Exception:
                details["classifier"]={"scope":"UNAVAILABLE"}
    if kind=="text/plain":details.update(lines=len(raw.decode().splitlines()))
    return details

def restore(record, data, receipt):
    """Verify a private object independently of the primary ciphertext, without a disk write."""
    if len(data)!=record['size_bytes']+32 or data[:4]!=b'FC22' or hashlib.sha256(data).hexdigest()!=receipt:
        raise ValueError("Invalid private copy")
    recovered=dict(record,nonce=data[4:16],ciphertext=data[16:])
    return vault.decrypt_record(recovered)

def mirror(record,*,verify_only=False):
    secret=os.environ["FC2_STORAGE_SECRET"]
    if not secret.startswith("sb_secret_"):raise ValueError("Server credential required")
    if verify_only:
        expected=record["archive_sha256"]
    else:
        data=b'FC22'+bytes(record["nonce"])+bytes(record["ciphertext"])
        expected=hashlib.sha256(data).hexdigest()
    path=f"{BUCKET}/{record['case_id']}/{record['id']}.bin"
    with httpx.Client(base_url=ORIGIN+"/storage/v1/",headers={"apikey":secret},
                      follow_redirects=False,timeout=30) as client:
        bucket=client.get("bucket/"+BUCKET)
        bucket.raise_for_status()
        if bucket.json().get("public") is not False:raise ValueError("Bucket privacy check failed")
        if not verify_only:
            response=client.post("object/"+path,content=data,headers={"Content-Type":"application/octet-stream","x-upsert":"false"})
            if response.status_code not in (400,409):response.raise_for_status()
        # An earlier attempt may have uploaded before the DB receipt was saved.
        remote=client.get("object/authenticated/"+path)
        remote.raise_for_status()
        restore(record,remote.content,expected)
    return expected

def claim(archive=False):
    if archive and not os.getenv("FC2_STORAGE_SECRET"):return None
    state,due,attempts,lease,active,initial,condition=(
        ("archive_state","archive_at","archive_attempts","archive_lease","uploading","waiting","state='verified' AND")
        if archive else ("state","available_at","attempts","lease","running","queued",""))
    token=uuid4()
    with db() as c:
        return c.execute(f"""with next_job as (
           select blob_id from processing where {condition} {state} in (%s,%s)
           and {due}<=now() order by {due},blob_id for update skip locked limit 1)
           update processing p set {state}=%s,{attempts}={attempts}+1,{lease}=%s,
           {due}=now()+interval '4 minutes' from next_job n where p.blob_id=n.blob_id
           returning p.blob_id,p.{lease} as token,p.{attempts} as tries""",
           (initial,active,active,token)).fetchone()

def step(archive=False):
    job=claim(archive)
    if not job:return False
    args=(job['blob_id'],job['token'])
    try:
        with db() as c:
            row=c.execute("select case_id from blobs where id=%s",args[:1]).fetchone()
            raw,record=vault.load(c,row['case_id'],job['blob_id'])
            if not archive and record["content_type"]=="image":
                record["object_view"]=bool(c.execute("select 1 from object_views where blob_id=%s",(record["id"],)).fetchone())
        if archive:
            receipt=mirror(record)
            with db() as c:
                c.execute("""update processing set archive_state='verified',archive_error=null,
                    archived_at=now(),archive_lease=null,archive_sha256=%s
                    where blob_id=%s and archive_lease=%s""",(receipt,*args))
        else:
            details=inspect(raw,record)
            with db() as c:
                c.execute("""update processing set state='verified',checked_at=now(),
                    error_code=null,lease=null,details=%s where blob_id=%s and lease=%s""",(Jsonb(details),*args))
    except Exception as exc:
        state,due,lease,error,initial=(("archive_state","archive_at","archive_lease","archive_error","waiting")
            if archive else ("state","available_at","lease","error_code","queued"))
        with db() as c:
            c.execute(f"""update processing set {state}=%s,{due}=now()+%s*interval '1 second',
                        {lease}=null,{error}=%s where blob_id=%s and {lease}=%s""",
                ("failed" if job['tries']>=5 else initial,15*2**min(6,job['tries']),type(exc).__name__,*args))
    return True
