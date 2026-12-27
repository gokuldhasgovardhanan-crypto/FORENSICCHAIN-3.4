"""First-run configuration for the shared cloud project. No secrets in output."""
from pathlib import Path
from getpass import getpass
from urllib.parse import quote
import base64, os, re, secrets

ROOT=Path(__file__).resolve().parents[1]
REF='ubsimocadhuendyvyyvm'

def config(host,password,key):
    if not re.fullmatch(r'[a-z0-9-]+[.]pooler[.]supabase[.]com',host) or not password:
        raise ValueError('Use the Supabase session pooler hostname and fc2_runtime password.')
    if len(base64.b64decode(key,validate=True))!=32:
        raise ValueError('A 32-byte Base64 vault key is required.')
    dsn=f'postgresql://fc2_runtime.{REF}:{quote(password,safe="")}@{host}:5432/postgres?sslmode=verify-full&sslrootcert=system'
    public=next(s for s in (ROOT/'.env.supabase.example').read_text().splitlines() if s.startswith('FC2_PUBLISHABLE_KEY='))
    return f'FC2_DATABASE_URL={dsn}\n{public}\nFC2_VAULT_KEY={key}\n'

def setup():
    dst=ROOT/'.env.supabase'
    if dst.exists():
        if 'REPLACE' in dst.read_text(): raise SystemExit('Complete your existing .env.supabase privately. Setup will not overwrite it.')
        print('Using existing local configuration.')
        return
    print('Supabase > Connect > Session pooler. Use the host only, without the port.')
    host=input('Host: ').strip().lower()
    password=getpass('fc2_runtime database password (not the app login): ')
    key=getpass('Existing shared vault key (blank only on first setup): ').strip()
    if not key:
        if input('Only if there is no previous key or non-demo evidence, type NEW: ')!='NEW':
            raise SystemExit('Cancelled without changing configuration.')
        key=base64.b64encode(secrets.token_bytes(32)).decode()
    data=config(host,password,key)
    with os.fdopen(os.open(dst,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'w') as out: out.write(data)
    print('Saved .env.supabase. Keep a secure backup. Use these same two private values in Render.')
if __name__=='__main__':setup()
