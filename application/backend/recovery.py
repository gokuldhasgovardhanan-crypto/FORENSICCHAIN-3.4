"""Hosted email recovery. Supabase handles proof of mailbox ownership and passwords."""
import base64
import hashlib
import logging
import os
from secrets import token_bytes, token_urlsafe
from urllib.parse import urlsplit

import httpx
from cryptography.exceptions import InvalidTag
from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, Response
from pydantic import BaseModel, Field, SecretStr

from . import auth, provider
from .db import db, audit
from .vault import box

router = APIRouter(prefix="/auth/recovery", tags=["Identity"])
log = logging.getLogger("fc2.recovery")
EXPIRED = "This link is invalid or expired. Check your email address or request a new link."
UNAVAILABLE = "Password recovery is temporarily unavailable. Please try again later."


class RequestLink(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class Redeem(RequestLink):
    code: SecretStr
    password: SecretStr


def destination():
    return os.getenv("FC2_RESET_URL", "") if provider.hosted() else ""


def require_app(request):
    target = urlsplit(destination())
    if (target.scheme != "https" or target.path != "/reset-password" or
            target.netloc != request.headers.get("host") or target.query or target.fragment
            or target.username is not None):
        raise HTTPException(404, "Recovery is unavailable on this host.")
    if request.headers.get("origin") != "https://" + target.netloc:
        raise HTTPException(403, "Open the recovery form on the application website.")
    if request.headers.get("content-type", "").split(";")[0].lower() != "application/json":
        raise HTTPException(415, "Expected JSON.")


def context(uid):
    return ("fc2:password-recovery:v1:" + str(uid)).encode()


def send_link(email):
    # Keep the public response and timing independent of account eligibility.
    try:
        with db() as conn:
            account = conn.execute("""select id from users where email=%s and active
                                    and password_hash='!supabase!'""", (email,)).fetchone()
        if not account or auth.over_limit("recover-mail",email,90,1):
            return
        uid = account["id"]
        verifier = token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        nonce = token_bytes(12)
        sealed = nonce + box().encrypt(nonce, verifier.encode(), context(uid))
        # Commit the encrypted PKCE verifier before requesting mail. Otherwise a successful
        # provider send followed by a database failure yields an unusable reset link.
        # Keep this short-lived verifier if the network outcome is uncertain: delivery may
        # have succeeded even if its response was lost. A later request replaces it.
        with db() as conn:
            conn.execute("delete from password_recovery where expires_at<=now()")
            conn.execute("""insert into password_recovery(user_id,sealed,expires_at)
                values (%s,%s,now()+interval '1 hour') on conflict(user_id)
                do update set sealed=excluded.sealed, expires_at=excluded.expires_at""", (uid,sealed))
        with httpx.Client(base_url=provider.ORIGIN,timeout=8,follow_redirects=False) as client:
            result = client.post("/auth/v1/recover", params={"redirect_to":destination()},
                headers={"apikey":provider.key()}, json={"email":email, "code_challenge":challenge,
                                                        "code_challenge_method":"s256"})
            if not result.is_success:
                log.warning("Recovery mail was not accepted (HTTP %d)", result.status_code)
                return
        with db() as conn:
            audit(conn,None,uid,"PASSWORD_RECOVERY_REQUESTED")
    except Exception as exc:
        # Never print request bodies, codes, email addresses, or identity-provider responses.
        log.warning("Recovery request failed (%s)", type(exc).__name__)


@router.post("/request", status_code=202)
def request_link(body: RequestLink, request: Request, tasks: BackgroundTasks):
    require_app(request)
    email = auth.valid_email(body.email.strip().lower())
    if auth.over_limit("recover-ip",auth.address(request),300,8):
        raise HTTPException(429,"Please wait five minutes before trying again.")
    provider.key()
    box()
    tasks.add_task(send_link, email)
    return {"status":"REQUEST_RECEIVED"}


def change_at_provider(code, verifier, uid, email, password):
    headers = {"apikey":provider.key()}
    try:
        with httpx.Client(base_url=provider.ORIGIN,timeout=7,follow_redirects=False) as client:
            exchange = client.post("/auth/v1/token",params={"grant_type":"pkce"},headers=headers,
                                   json={"auth_code":code,"code_verifier":verifier})
            if exchange.status_code in (400,401,403,404,422):
                raise HTTPException(400,EXPIRED)
            exchange.raise_for_status()
            headers["Authorization"] = "Bearer " + exchange.json()["access_token"]
            try:
                current = client.get("/auth/v1/user", headers=headers)
                current.raise_for_status()
                user = current.json()
                if (user.get("id") != str(uid) or (user.get("email") or "").lower()!=email
                        or not user.get("email_confirmed_at") or user.get("is_anonymous")):
                    raise HTTPException(400,EXPIRED)
                if any(f.get("status")=="verified" for f in user.get("factors") or []):
                    raise HTTPException(403,"Contact your administrator for multi-factor account recovery.")
                changed = client.put("/auth/v1/user",headers=headers,json={"password":password})
                if changed.status_code in (400,401,403,422):
                    raise HTTPException(422,"Password could not be saved. Request a new link and choose a different password.")
                changed.raise_for_status()
            finally:
                # Discard the short-lived recovery session. No login cookie is created.
                try:
                    client.post("/auth/v1/logout",params={"scope":"local"},headers=headers,timeout=3).raise_for_status()
                except httpx.HTTPError:
                    log.warning("Unable to close the temporary recovery session")
    except (httpx.HTTPError,KeyError,ValueError,TypeError):
        raise HTTPException(503,UNAVAILABLE) from None


@router.post("/complete", status_code=204)
def complete(body: Redeem, request: Request, response: Response):
    require_app(request)
    email = auth.valid_email(body.email.strip().lower())
    password = auth.valid_password(body.password.get_secret_value())
    code = body.code.get_secret_value()
    if not 16 <= len(code) <= 1024 or not code.isascii():
        raise HTTPException(400,EXPIRED)
    if auth.over_limit("recovery-complete",auth.address(request),300,10):
        raise HTTPException(429,"Please wait five minutes and request another link.")
    with db() as conn:
        row = conn.execute("""select u.id,r.sealed from users u join password_recovery r on u.id=r.user_id
                where u.email=%s and u.active and u.password_hash='!supabase!' and r.expires_at>now()
                for update of u,r""", (email,)).fetchone()
        if not row:
            raise HTTPException(400,EXPIRED)
        sealed = bytes(row["sealed"])
        uid = row["id"]
        try:
            verifier = box().decrypt(sealed[:12],sealed[12:],context(uid)).decode()
        except (ValueError,InvalidTag):
            raise HTTPException(400,EXPIRED) from None
        change_at_provider(code,verifier,uid,email,password)
        conn.execute("delete from password_recovery where user_id=%s",(uid,))
        conn.execute("delete from sessions where user_id=%s",(uid,))
        conn.execute("update users set failed_attempts=0,locked_until=null where id=%s",(uid,))
        audit(conn,None,uid,"PASSWORD_RESET_COMPLETED")
    response.delete_cookie(auth.COOKIE,path="/",secure=True,httponly=True,samesite="strict")
