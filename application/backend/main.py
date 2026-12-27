from pathlib import Path
from io import BytesIO
from uuid import UUID
import os
from urllib.parse import urlsplit
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse,Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from . import auth,operations,recovery
from .db import db,item,audit,chain_ok
from .vault import box
from .holds import custody_holds

app=FastAPI(title="FORENSICCHAIN 3.4",version="3.4.0",docs_url="/api/v1/docs",redoc_url=None,openapi_url="/api/v1/openapi.json")
prefix="/api/v1"
local=os.getenv("FC2_LOCAL_HTTP")=="1"
if local and os.getenv("VERCEL"):
    raise RuntimeError("Local development mode is not allowed on Vercel")
if os.getenv("RENDER") and (local or not auth.provider.hosted()):
    raise RuntimeError("Render requires hosted authentication and HTTPS")
hosts=["localhost","127.0.0.1","testserver","backend"] if local else [
    h.strip() for h in os.getenv("FC2_ALLOWED_HOSTS","localhost,127.0.0.1,backend").split(",") if h.strip() and "*" not in h]
if not local and os.getenv("RENDER_EXTERNAL_HOSTNAME"):
    hosts.append(os.environ["RENDER_EXTERNAL_HOSTNAME"])
app.add_middleware(TrustedHostMiddleware,allowed_hosts=hosts)

class SizeGate:
    def __init__(self, app): self.app=app
    async def __call__(self, scope, receive, send):
        if scope["type"]!="http" or scope["method"] not in {"POST","PATCH","PUT"}:
            return await self.app(scope,receive,send)
        limit=operations.cap()*3+65536
        headers=dict(scope["headers"])
        try:
            length=int(headers.get(b"content-length",b"-1"))
        except ValueError:
            return await JSONResponse({"detail":"Invalid content length"},status_code=400)(scope,receive,send)
        if length>limit:
            return await JSONResponse({"detail":"Request too large"},status_code=413)(scope,receive,send)
        # API uploads require Content-Length to prevent oversized chunked multipart parsing.
        if length<0 and b"content-type" in headers:
            return await JSONResponse({"detail":"Content length is required"},status_code=411)(scope,receive,send)
        return await self.app(scope,receive,send)

app.add_middleware(SizeGate)

@app.middleware("http")
async def protections(request:Request,call_next):
    if request.method not in {"GET","HEAD","OPTIONS"}:
        origin=request.headers.get("origin")
        host=request.headers.get("host")
        if (origin and (urlsplit(origin).netloc!=host or (not local and not origin.startswith("https://")))) or request.headers.get("sec-fetch-site")=="cross-site":
            return JSONResponse({"detail":"Cross-origin writes are forbidden"},status_code=403)
    response=await call_next(request)
    response.headers["Cache-Control"]="no-store"
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["X-Robots-Tag"]="noindex, nofollow"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["X-Frame-Options"]="DENY"
    if not local:
        response.headers["Strict-Transport-Security"]="max-age=31536000"
    if request.url.path!=prefix+"/docs":
        response.headers["Content-Security-Policy"]="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' blob: data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    return response

@app.exception_handler(RequestValidationError)
async def validation(r,exc):
    # Do not reflect passwords, tokens, and evidence bytes embedded in input.
    fields=[{"field":".".join(map(str,e["loc"])),"message":e["msg"]} for e in exc.errors()]
    for a in fields:
        if "code" in a["field"] or "password" in a["field"] or a["field"] in {"body.old","body.new"}: a["message"]="Invalid password input"
    return JSONResponse({"detail":"Invalid input","fields":fields},status_code=422)

app.include_router(auth.router,prefix=prefix)
app.include_router(recovery.router,prefix=prefix)
app.include_router(operations.router,prefix=prefix)

@app.get(prefix+"/health",tags=["Monitoring"])
def health():
    from .db import db
    from fastapi import HTTPException
    step="database"
    try:
        with db() as c: c.execute("select 1 from users limit 1")
        step="vault"
        box()
        step="auth"
        if auth.provider.hosted():auth.provider.key()
    except HTTPException as exc:
        # Never log connection strings, SQL text, exception messages or credential values.
        import logging
        cause=exc.__context__
        categories=("certificate verify failed","root certificate","password authentication",
                    "timeout","permission denied","tenant or user not found","does not exist",
                    "connection refused","could not translate","network is unreachable",
                    "authentication failed","ssl error","ssl connection","circuit breaker")
        category=next((v for v in categories if v in str(cause).lower()),"unavailable")
        logging.getLogger("fc2.health").warning("Readiness failed step=%s cause=%s category=%s",
                                                step,type(cause).__name__,category)
        return JSONResponse({"state":"SETUP_INCOMPLETE","version":"3.4.0"},status_code=503)
    return {"state":"READY","version":"3.4.0","profile":"supabase" if auth.provider.hosted() else "local"}

@app.get(prefix+"/reports/{eid}",tags=["Evidence"])
def report(eid:UUID,u:operations.A):
    f=BytesIO(); p=canvas.Canvas(f,pagesize=A4); p.setTitle("FORENSICCHAIN evidence report")
    with db() as c:
        e=item(c,u,eid,lock=True)
        holds=custody_holds(c,eid)
        findings=c.execute("""select x.id,x.severity,x.status,r.reason,u.name
            from exceptions x left join reviews r on r.exception_id=x.id
            left join users u on u.id=r.reviewer where x.evidence_id=%s
            order by x.opened_at""",(eid,)).fetchall()
        rows=c.execute("""select ev.*,o.state,o.tx_id from events ev join outbox o using(event_id)
                           where ev.evidence_id=%s order by ev.seq limit 500""",(eid,)).fetchall()
        n=c.execute("select count(*) as n from events where evidence_id=%s",(eid,)).fetchone()["n"]
        audit(c,e["case_id"],u["id"],"REPORT_EXPORTED",{"evidence_id":str(eid)})
    title="FORENSICCHAIN | RESEARCH COPY"
    y=785
    def line(s, bold=False):
        nonlocal y
        font="Helvetica-Bold" if bold else "Helvetica"
        for seg in simpleSplit(s,font,10,500):
            if y<50:
                p.showPage(); y=788
            p.setFont(font,10); p.drawString(44,y,seg);y-=15
    line(title,True)
    line("Evidence "+e["reference"]+" / "+e["kind"],True)
    line(e["title"]); line("Category: "+e["category"])
    line("Original SHA-256: "+(e["reference_sha256"] or "not applicable"))
    line("Local chain: "+("valid" if n<=500 and chain_ok(rows) else "not verified in this extract"))
    line("Visible comparisons are not proof of physical authenticity.")
    line("Ledger state: each event must have a separately confirmed commit.")
    reasons={"review":"High-priority finding","failed":"Failed inspection","waiting":"Pending inspection"}
    line("Custody checks: "+(", ".join(reasons[k] for k in holds) if holds else "No inspection or review hold"),True)
    for x in findings:
        line("Finding "+str(x["id"])+" / "+x["severity"]+" / "+x["status"])
        if x["reason"]: line("Reviewed by "+x["name"]+" - "+x["reason"])
    if n>500: line("This extract contains the first 500 of "+str(n)+" recorded events.",True)
    for ev in rows:
        line(str(ev["seq"])+". "+ev["event_type"]+" / "+ev["happened_at"].isoformat(),True)
        if ev["event_type"]=="DIGITAL_VERIFICATION":
            data=ev["data"]
            line(str(data.get("source",""))+" / "+str(data.get("state","")))
            line("Observed SHA-256: "+str(data.get("observed_sha256","unavailable")))
        line("Ledger: "+ev["state"]+(" / "+ev["tx_id"] if ev["tx_id"] else ""))
    p.save()
    return Response(f.getvalue(),media_type="application/pdf",headers={
        "Content-Disposition":'attachment; filename="'+e["reference"]+'.pdf"'})

@app.get(prefix+"/health/live",include_in_schema=False)
def alive():
    return {"alive":True}

static=Path(__file__).resolve().parents[1]/"frontend"/"dist"
if static.is_dir():
    app.mount("/",StaticFiles(directory=static,html=True),name="ui")
