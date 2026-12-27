"""Isolated offline fixture assessment. Output guarded updates for exact encrypted fixture matches only."""
import json,os
from pathlib import Path
from hashlib import sha256
from tests.test_fc2 import pg
from psycopg import connect
from scripts.expand import batch
from backend.db import db,chain_ok
from backend import vault,intake
def export(folder):
    folder.mkdir(exist_ok=True)
    init=pg.__wrapped__()
    owner,_=next(init)
    try:
        with connect(owner) as c:
            c.execute(Path("scripts/fixtures/syn26.sql").read_text())
            c.execute(batch(1,497))
        values=[]
        with db() as c:
            for r in c.execute("select case_id,id from blobs order by id").fetchall():
                raw,row=vault.load(c,r["case_id"],r["id"])
                detail=intake.inspect(raw,row)
                data=json.dumps(detail,sort_keys=True,separators=(',',':')).replace("'","''")
                encrypted=sha256(bytes(row["nonce"])+bytes(row["ciphertext"])).hexdigest()
                values.append(f"('{r['id']}'::uuid,'{r['case_id']}'::uuid,'{encrypted}','{data}'::jsonb)")
        for i in range(0,len(values),150):
            q="""with assessed(id,cid,h,meta) as (values """+",".join(values[i:i+150])+"""), applied as (
                update fc2.processing p set state='verified',attempts=attempts+1,details=a.meta,
                checked_at=now(),error_code=null from assessed a join fc2.blobs b
                on b.id=a.id and b.case_id=a.cid and encode(sha256(b.nonce||b.ciphertext),'hex')=a.h
                and b.sha256=a.meta->>'sha256' and b.size_bytes=(a.meta->>'bytes')::int
                and b.content_type=a.meta->>'type'
                where p.blob_id=a.id and p.state='queued' returning p.blob_id)
                select count(*) as verified from applied"""
            (folder/f'{i}.sql').write_text(q)
    finally:
        try:next(init)
        except StopIteration:pass
if __name__=='__main__':
    import sys
    export(Path(sys.argv[1]))
