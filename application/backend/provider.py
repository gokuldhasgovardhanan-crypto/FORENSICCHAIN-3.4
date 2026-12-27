"""Server-side password sign-in for the pinned Supabase project."""
import os
from uuid import UUID
import httpx
from fastapi import HTTPException

ORIGIN="https://ubsimocadhuendyvyyvm.supabase.co"
def hosted():
    provider=os.getenv("FC2_AUTH_PROVIDER","supabase")
    if provider=="local" and os.getenv("FC2_LOCAL_HTTP")=="1":
        return False
    if provider!="supabase":
        raise HTTPException(503,"Invalid authentication profile")
    return True

def key():
    value=os.getenv("FC2_PUBLISHABLE_KEY","")
    if not value.startswith("sb_publishable_"):
        raise HTTPException(503,"Configure the Supabase publishable key")
    return value

def send_code(email):
    import logging
    try:
        with httpx.Client(base_url=ORIGIN,timeout=8,follow_redirects=False) as client:
            res=client.post("/auth/v1/otp",headers={"apikey":key()},json={"email":email,"create_user":False})
            res.raise_for_status()
    except httpx.HTTPError:
        logging.getLogger("fc2.mail").warning("Email code delivery request failed")

def authenticate(email,password):
    return _exchange(email,"/auth/v1/token?grant_type=password",{"email":email,"password":password})

def verify_code(email,code):
    return _exchange(email,"/auth/v1/verify",{"email":email,"token":code,"type":"email"})

def _exchange(email,path,payload):
    headers={"apikey":key()}
    try:
        with httpx.Client(base_url=ORIGIN,timeout=8,follow_redirects=False) as client:
            token=client.post(path,headers=headers,json=payload)
            if token.status_code in (400,403,422):return None
            if token.status_code==401:
                # A provider 401 can also mean an invalid API key; do not hide infrastructure errors.
                try:
                    code=token.json().get("error_code") or token.json().get("code")
                except (ValueError,AttributeError):
                    code=None
                if code in ("invalid_credentials","otp_expired","email_not_confirmed"):
                    return None
            if token.status_code==429:raise HTTPException(429,"Sign-in rate limit reached")
            token.raise_for_status()
            data=token.json()
            headers["Authorization"]="Bearer "+data["access_token"]
            user=client.get("/auth/v1/user",headers=headers)
            user.raise_for_status()
            profile=user.json()
            if not profile.get("email_confirmed_at") or profile["email"].lower()!=email or profile.get("is_anonymous"):
                return None
            if any(f.get("status")=="verified" for f in profile.get("factors") or []):
                raise HTTPException(403,"An additional authentication factor is required. This release does not support MFA.")
            return UUID(profile["id"]),max(1,min(900,int(data["expires_in"])))
    except (httpx.HTTPError,KeyError,TypeError,ValueError,AttributeError):
        raise HTTPException(503,"Cannot verify identity with Supabase Auth") from None
