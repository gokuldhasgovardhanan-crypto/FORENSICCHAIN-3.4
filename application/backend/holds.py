"""Shared checks for intake, recipient decision and ledger reconciliation.

Write paths hold the evidence row lock until commit. The read path is advisory.
"""
from uuid import uuid4
from psycopg.types.json import Jsonb
from .db import event, notify


def custody_holds(c, eid):
    flags = c.execute("""
        select exists(select 1 from exceptions where evidence_id=%s
                      and status in ('open','upheld') and severity in ('high','critical')) as review,
               exists(select 1 from inspections where evidence_id=%s and status='queued') as waiting,
               exists(select 1 from inspections where evidence_id=%s and status='failed') as failed
        """, (eid, eid, eid)).fetchone()
    return [key for key in ('review', 'failed', 'waiting') if flags[key]]


def report_mismatch(c, e, actor, result, verification_id):
    """One active exception per source and distinct digest. Every comparison remains an event."""
    previous = c.execute("""
        select id from exceptions where evidence_id=%s and inspection_id is null
          and status in ('open','upheld') and reasons->0->>'code'='HASH_MISMATCH'
          and reasons->0->>'source'=%s and reasons->0->>'observed_sha256'=%s
        limit 1""", (e['id'], result['source'], result['observed_sha256'])).fetchone()
    if previous:
        return previous['id']
    xid = uuid4()
    label = 'working copy' if result['source']=='working_copy' else 'stored original'
    reason = dict(code='HASH_MISMATCH', source=result['source'],
                  observed_sha256=result['observed_sha256'], submitted_by=str(actor),
                  verification_id=str(verification_id),
                  explanation=f'The {label} differs from the registered SHA-256. Check the file selection and preserve the files for review.')
    c.execute("""insert into exceptions(id,evidence_id,severity,reasons)
                 values (%s,%s,'high',%s)""", (xid,e['id'],Jsonb([reason])))
    event(c,e,actor,'EXCEPTION_RAISED',dict(exception=str(xid),severity='high',
          source='digital_verification',verification_id=str(verification_id)))
    supervisors = c.execute("""select u.id from memberships m join users u on u.id=m.user_id
        where m.case_id=%s and u.active and u.role='supervisor' and u.id<>%s
          and (%s='standard' or m.restricted)""", (e['case_id'],actor,e['sensitivity'])).fetchall()
    for uid in {s['id'] for s in supervisors} | {e['custodian']}:
        notify(c,e,uid,'DIGITAL_HASH_MISMATCH')
    return xid
