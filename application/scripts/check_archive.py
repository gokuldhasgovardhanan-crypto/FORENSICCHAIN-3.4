"""Worker-only recovery drill. Read, authenticate, decrypt and hash, never overwrite."""
import json, sys
from backend.db import db
from backend.intake import mirror

def check():
    with db() as c:
        targets=c.execute("""select b.id,b.case_id,b.filename,b.size_bytes,b.sha256,p.archive_sha256
          from blobs b join processing p on p.blob_id=b.id where p.archive_state='verified'
          order by b.id""").fetchall()
        total=c.execute('select count(*) as n from blobs').fetchone()['n']
    failed=0
    for record in targets:
        try:mirror(record,verify_only=True)
        except Exception:
            failed+=1
            if failed>=3:break
    return {'files':total,'verified_receipts':len(targets),'read_failures':failed,
            'complete':bool(total) and total==len(targets) and not failed}

if __name__=='__main__':
    outcome=check()
    print(json.dumps(outcome))
    sys.exit(0 if outcome['complete'] else 1)
