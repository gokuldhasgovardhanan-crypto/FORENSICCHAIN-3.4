"""Generate private credentials for this local checkout, once."""
from base64 import b64encode
from pathlib import Path
from secrets import token_urlsafe,token_bytes
import os

def main():
    dst=Path(".env")
    opts={
        "FC2_DB_ADMIN_PASSWORD":token_urlsafe(24),
        "FC2_DB_APP_PASSWORD":token_urlsafe(24),
        "FC2_VAULT_KEY":b64encode(token_bytes(32)).decode(),
        "FC2_DEMO_SEED_PASSWORD":token_urlsafe(24),
        "FC2_ALLOW_LOCAL_CUSTODY":"1",
        "FC2_GATEWAY_TOKEN":token_urlsafe(40),
    }
    try:
        fd=os.open(dst,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    except FileExistsError:
        print(".env already exists; existing credentials were not changed."); return
    with os.fdopen(fd,"w",encoding="utf-8") as f:
        for k,v in opts.items(): f.write(f"{k}={v}\n")
    print("Private .env created. Use its FC2_DEMO_SEED_PASSWORD to sign into your local demo, not this chat.")

if __name__=="__main__": main()
