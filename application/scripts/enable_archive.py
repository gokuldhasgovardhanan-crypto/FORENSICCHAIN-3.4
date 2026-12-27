"""Provision the private worker environment without echoing its secret."""
import getpass,os,re
from pathlib import Path

def provision(dst):
    if dst.exists() and dst.read_text().strip() not in ('','FC2_STORAGE_SECRET='):
        raise SystemExit('Existing archive settings retained.')
    key=getpass.getpass('Supabase worker secret (hidden): ')
    if not re.fullmatch('sb_secret_[A-Za-z0-9_-]{16,}',key):raise SystemExit('Invalid format. No change.')
    tmp=dst.with_name('.env.archive.new')
    with os.fdopen(os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'w') as f:
        f.write('FC2_STORAGE_SECRET='+key+'\n')
    os.replace(tmp,dst)
    print('Worker settings saved. Relaunch START-LEDGER.cmd to apply.')
if __name__=='__main__':provision(Path(__file__).resolve().parents[1]/'.env.archive')
