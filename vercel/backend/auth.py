from datetime import timedelta
from secrets import token_urlsafe
from uuid import UUID,uuid4
import os,re
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import BackgroundTasks,APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from . import provider
from .db import db,now,digest,role,audit

router=APIRouter(tags=["Identity"])
COOKIE="fc2_session"
PH=PasswordHasher(time_cost=3,memory_cost=65536,parallelism=2)
DUMMY=PH.hash(token_urlsafe(32))
ROLES=("administrator","officer","investigator","custodian","expert","supervisor","judicial")

def valid_email(s):
    if not re.fullmatch(r"[a-z0-9._+%'-]+@[a-z0-9.-]+\.[a-z]{2,}",s):
        raise HTTPException(422,"Use a valid email address")
    return s

def valid_password(s):
    if not 16<=len(s)<=128:
        raise HTTPException(422,"Use a unique password of 16–128 characters")
    return s

def ok(p,h):
    try:
        return PH.verify(h,p)
    except (VerificationError,ValueError):
        return False

def session_hash(raw):
    return digest((("supabase:" if provider.hosted() else "")+raw).encode())

def get_token(r):
    raw=r.cookies.get(COOKIE,"")
    return session_hash(raw) if re.fullmatch(r"[A-Za-z0-9_-]{43}",raw) else ""

def who(r:Request):
    token=get_token(r)
    if not token:
        raise HTTPException(401,"Sign in to continue")
    with db() as c:
        u=c.execute("""select u.id,u.email,u.name,u.role from sessions s join users u on u.id=s.user_id
                      where s.token_hash=%s and s.expires_at>now() and u.active""",(token,)).fetchone()
    if not u:
        raise HTTPException(401,"Session expired. Sign in again.")
    u["provider"]="supabase" if provider.hosted() else "local"
    return u

class Credentials(BaseModel):
    email:str=Field(min_length=3,max_length=254)
    password:str=Field(min_length=1,max_length=128)

class Login(Credentials):
    role:str=Field(min_length=1,max_length=32)

class NewUser(Credentials):
    name:str=Field(min_length=2,max_length=120)
    role:str

class Change(BaseModel):
    old:str=Field(min_length=1,max_length=128)
    new:str=Field(min_length=16,max_length=128)

class Reset(BaseModel):
    new:str=Field(min_length=16,max_length=128)

class Activation(BaseModel):
    active:bool

class MailRequest(BaseModel):
    email:str=Field(min_length=3,max_length=254)
    role:str=Field(min_length=1,max_length=32)

class MailVerification(MailRequest):
    code:str=Field(pattern=r"^[0-9]{6,10}$")

def enabled():
    return provider.hosted() and os.getenv("FC2_EMAIL_OTP","1")=="1"

@router.get("/auth/methods")
def methods():
    return {"email_code":enabled(), "password_reset":bool(provider.hosted() and os.getenv("FC2_RESET_URL"))}

def over_limit(scope,identifier,seconds,maximum):
    with db() as c:
        b=c.execute("""insert into login_budget as t values(%s,1,now()+make_interval(secs=>%s))
         on conflict (bucket) do update set attempts=case when t.expires_at<=now() then 1 else t.attempts+1 end,
         expires_at=case when t.expires_at<=now() then excluded.expires_at else t.expires_at end
         returning attempts""",(digest((scope+":"+identifier).encode()),seconds)).fetchone()
    return b["attempts"]>maximum

def address(r):
    return r.client.host if r.client else "unknown"

def deliver(email,role):
    with db() as c:
        eligible=c.execute("""select 1 from users where email=%s and role=%s and active
            and password_hash='!supabase!' and (locked_until is null or locked_until<=now())""",(email,role)).fetchone()
    if eligible and not over_limit('otp-send',email,60,1):
        provider.send_code(email)

@router.post("/auth/email/request",status_code=202)
def request_code(body:MailRequest,r:Request,tasks:BackgroundTasks):
    if not enabled():raise HTTPException(404,"Email codes unavailable")
    email=valid_email(body.email.strip().lower())
    if over_limit('mail-ip',address(r),300,12):raise HTTPException(429,"Please wait before requesting another code")
    provider.key()
    tasks.add_task(deliver,email,body.role)
    return {"status":"REQUEST_RECEIVED"}

@router.post("/auth/email/verify")
def verify_code(body:MailVerification,r:Request,response:Response):
    if not enabled():raise HTTPException(404,"Email codes unavailable")
    email=valid_email(body.email.strip().lower())
    if over_limit('verify-ip',address(r),300,30) or over_limit('verify-mail',email,300,5):
        raise HTTPException(429,"Too many attempts. Wait five minutes.")
    remote=provider.verify_code(email,body.code)
    return finish_login(email,body.role,r,response,remote=remote)

@router.post("/auth/login")
def login(body:Login,r:Request,response:Response):
    email=valid_email(body.email.strip().lower())
    if over_limit('password-ip',address(r),300,40):raise HTTPException(429,"Too many attempts")
    if provider.hosted():
        return finish_login(email,body.role,r,response,remote=provider.authenticate(email,body.password))
    return finish_login(email,body.role,r,response,password=body.password)

def finish_login(email,selected,r,response,*,remote=None,password=None):
    cloud=provider.hosted()
    identity=None
    raw=token_urlsafe(32)
    lifetime=remote[1] if remote else 28800
    with db() as c:
        u=c.execute("select * from users where email=%s for update",(email,)).fetchone()
        locked=bool(u and u["locked_until"] and u["locked_until"]>now())
        if cloud:
            match=bool(remote and u and u["id"]==remote[0] and u["password_hash"]=="!supabase!")
        else:
            match=ok(password,u["password_hash"] if u else DUMMY)
        if u and u["active"] and not locked and match and selected in ROLES and selected==u["role"]:
            c.execute("delete from sessions where token_hash=%s or (user_id=%s and expires_at<=now())",(get_token(r),u["id"]))
            c.execute("update users set failed_attempts=0,locked_until=null where id=%s",(u["id"],))
            c.execute("insert into sessions values (%s,%s,%s)",(session_hash(raw),u["id"],now()+timedelta(seconds=lifetime)))
            audit(c,None,u["id"],"LOGIN")
            identity={k:u[k] for k in ("id","name","email","role")}
        elif u and u["active"] and not locked and match:
            audit(c,None,u["id"],"LOGIN_DENIED")
        elif u and u["active"] and not locked:
            attempts=1 if u["locked_until"] else u["failed_attempts"]+1
            c.execute("update users set failed_attempts=%s,locked_until=%s where id=%s",
                (attempts,now()+timedelta(minutes=15) if attempts>=5 else None,u["id"]))
            audit(c,None,u["id"],"LOGIN_DENIED")
    if not identity:
        raise HTTPException(401,"Check your role and sign-in details. Email codes may have expired.")
    response.set_cookie(COOKIE,raw,max_age=lifetime,secure=os.getenv("FC2_LOCAL_HTTP")!="1",httponly=True,samesite="strict",path="/")
    identity["provider"]="supabase" if cloud else "local"
    return identity

@router.post("/auth/logout",status_code=204)
def logout(r:Request,response:Response):
    with db() as c:
        c.execute("delete from sessions where token_hash=%s",(get_token(r),))
    response.delete_cookie(COOKIE,path="/")
    return None

@router.get("/auth/me")
def me(u=Depends(who)):
    return u

@router.post("/auth/change-password",status_code=204)
def change(b:Change,response:Response,u=Depends(who)):
    if provider.hosted():raise HTTPException(403,"Manage identities through Supabase Auth")
    with db() as c:
        rec=c.execute("select password_hash from users where id=%s for update",(u["id"],)).fetchone()
        if not ok(b.old,rec["password_hash"]):
            raise HTTPException(403,"Current password is incorrect")
        c.execute("update users set password_hash=%s where id=%s",(PH.hash(valid_password(b.new)),u["id"]))
        c.execute("delete from sessions where user_id=%s",(u["id"],))
        audit(c,None,u["id"],"PASSWORD_CHANGED")
    response.delete_cookie(COOKIE,path="/")

@router.get("/users")
def users(u=Depends(who),limit:int=50,offset:int=0):
    role(u,"administrator")
    with db() as c:
        return c.execute("select id,name,email,role,active from users order by email limit %s offset %s",
                         (max(1,min(limit,100)),max(0,offset))).fetchall()

@router.post("/users",status_code=201)
def user_add(b:NewUser,u=Depends(who)):
    if provider.hosted():raise HTTPException(403,"Manage identities through Supabase Auth")
    role(u,"administrator")
    if b.role not in ROLES:
        raise HTTPException(422,"Unknown role")
    uid=uuid4()
    with db() as c:
        c.execute("insert into users(id,email,name,role,password_hash) values (%s,%s,%s,%s,%s)",
                  (uid,valid_email(b.email.strip().lower()),b.name.strip(),b.role,PH.hash(valid_password(b.password))))
        audit(c,None,u["id"],"USER_CREATED",{"user_id":str(uid)})
    return {"id":uid}

@router.patch("/users/{uid}")
def activate(uid:UUID,b:Activation,u=Depends(who)):
    role(u,"administrator")
    if uid==u["id"]:
        raise HTTPException(409,"Do not change the active state of your own account")
    with db() as c:
        if provider.hosted() and not c.execute("select 1 from users where id=%s and password_hash='!supabase!'",(uid,)).fetchone():
            raise HTTPException(403,"This identity is not linked to Supabase")
        if not c.execute("update users set active=%s where id=%s returning id",(b.active,uid)).fetchone():
            raise HTTPException(404,"User not found")
        if not b.active:
            c.execute("delete from sessions where user_id=%s",(uid,))
        audit(c,None,u["id"],"USER_ACTIVATION",{"user_id":str(uid),"active":b.active})
    return {"active":b.active}

@router.post("/users/{uid}/reset-password",status_code=204)
def reset(uid:UUID,b:Reset,u=Depends(who)):
    if provider.hosted():raise HTTPException(403,"Manage identities through Supabase Auth")
    role(u,"administrator")
    if uid==u["id"]:
        raise HTTPException(409,"Use change-password for your own account")
    with db() as c:
        if not c.execute("update users set password_hash=%s,failed_attempts=0,locked_until=null where id=%s returning id",
                         (PH.hash(b.new),uid)).fetchone():
            raise HTTPException(404,"User not found")
        c.execute("delete from sessions where user_id=%s",(uid,))
        audit(c,None,u["id"],"ADMIN_PASSWORD_RESET",{"user_id":str(uid)})
