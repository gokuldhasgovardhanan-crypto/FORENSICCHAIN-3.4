"""Check an explicitly configured Vercel URL without sending any credentials."""
import sys, re, json
from urllib.parse import urlsplit
import httpx

def check(address):
    target=urlsplit(address)
    if target.scheme!='https' or target.username or target.password or target.path not in ('','/') or target.query or target.fragment:
        raise ValueError('Provide a plain HTTPS app origin')
    with httpx.Client(base_url=address.rstrip('/'),follow_redirects=False,timeout=12) as c:
        home=c.get('/')
        if home.status_code!=200 or 'FORENSICCHAIN' not in home.text:raise RuntimeError('Web app unavailable or protected')
        js=re.search(r'src="(/assets/[A-Za-z0-9._-]+\.js)"',home.text)
        if not js or c.get(js[1]).status_code!=200:raise RuntimeError('Built interface missing')
        r=c.get('/api/v1/health')
        if r.status_code!=200 or r.json()!={'state':'READY','version':'3.4.0','profile':'supabase'}:
            raise RuntimeError('API version, database or vault configuration is incomplete')
        methods=c.get('/api/v1/auth/methods').raise_for_status().json()
        if not methods.get('password_reset') or c.get('/reset-password').status_code != 200:
            raise RuntimeError('Hosted recovery is not ready')
        if c.get('/api/v1/cases').status_code not in [401,403]:raise RuntimeError('Unexpected public cases response')
        return {'web':'ready','api':'ready','version':'3.4.0','anonymous_cases':'denied','email_code_option':methods['email_code'],'password_reset':True}
if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('Usage: python -m scripts.hosted_check https://YOUR-APP-HOST')
    print(json.dumps(check(sys.argv[1])))
