"""Read-only checks inside the worker. No sensitive values in output."""
from backend.db import db
from backend.ledger import request
from backend.vault import box
import os

def status():
    box()
    with db() as c:
        rows=c.execute("""select count(*) total,
         count(*) filter(where state='verified') processed,
         count(*) filter(where archive_state='verified') archived,
         count(*) filter(where archive_state='failed') archive_failed from processing""").fetchone()
        print('File counts',dict(rows))
        print('Outbox', {r['state']:r['n'] for r in c.execute('select state,count(*) n from outbox group by state')})
    print('Storage secret configured',bool(os.getenv('FC2_STORAGE_SECRET')))
    url=os.getenv('FC2_FABRIC_URL')
    if url:
        print('Gateway identity configuration',request(url,os.environ['FC2_GATEWAY_TOKEN'],'/ready')['msps'])
    else:print('Gateway disabled')
if __name__=='__main__':
    try:status()
    except Exception as exc:raise SystemExit('Check failed: '+type(exc).__name__) from None
