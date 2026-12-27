"""Local/Compose bootstrap. Does not contact Supabase or seed automatically."""
import argparse,os,base64,secrets
from uuid import uuid4
from datetime import datetime,timezone
from pathlib import Path
from psycopg import connect,sql
from backend.auth import PH,ROLES,valid_email,valid_password
from backend.operations import register,Case,create_case
from backend.db import db,install,event
from scripts.fiction import picture,audio,video

def seed(pw):
    valid_password(pw)
    uid={}
    with db() as c:
        for name in ROLES:
            email=f"{name}@forensicchain.invalid"
            row=c.execute("select id from users where email=%s",(email,)).fetchone()
            uid[name]=row["id"] if row else c.execute("""insert into users(id,email,name,role,password_hash)
                       values (%s,%s,%s,%s,%s) returning id""",(uuid4(),email,"Demo "+name.title(),name,PH.hash(pw))).fetchone()["id"]
        case=c.execute("select id from cases where reference='CASE-DEMO-001'").fetchone()
    if os.getenv("FC2_AUTH_PROVIDER")=="local" and os.getenv("FC2_INCLUDE_SYN26")=="1":
        with db() as c:
            if not c.execute("select 1 from cases where reference='SYN26-C01'").fetchone():
                c.execute((Path(__file__).parent/"fixtures/syn26.sql").read_text())
            if os.getenv("FC2_INCLUDE_SYN22")=="1":
                from scripts.expand import batch
                c.execute(batch(1,497))
                for name,user in uid.items():
                    if name!="administrator":
                        c.execute("""insert into memberships(case_id,user_id,restricted)
                          select id,%s,false from cases where created_by='3dac0ded-6501-4445-a1f7-4e9e42ef89aa'
                          and reference ~ '^SYN22-C[0-9]{3}$' and id=md5(reference)::uuid
                          on conflict do nothing""",(user,))
            for name,user in uid.items():
                if name!="administrator":
                    c.execute("""insert into memberships(case_id,user_id,restricted)
                        select id,%s,false from cases where reference in ('SYN26-C01','SYN26-C02','SYN26-C03')
                        on conflict do nothing""",(user,))
    officer={"id":uid["officer"],"role":"officer"}
    cid=case["id"] if case else create_case(Case(reference="CASE-DEMO-001",title="Fictional jewellery shop theft",category="Mock burglary",
         description="Synthetic research demonstration. No actual people, investigation, or police data.",
         incident_at=datetime(2026,12,1,8,tzinfo=timezone.utc),location="Fictional Sample Road",department="Training lab"),officer)["id"]
    with db() as c:
        for role,u in uid.items():
            if role!="administrator":
                c.execute("insert into memberships values (%s,%s,true) on conflict do nothing",(cid,u))
        c.execute("insert into locations values(%s,'DEMO-SHELF-A','Demo room','Training','A','1',20,%s) on conflict do nothing",(uuid4(),uid["custodian"]))
        rows={r["title"] for r in c.execute("select title from evidence where case_id=%s",(cid,))}
    samples=[("Synthetic incident note","document",(b"Fictional burglary case. Training data only.\n","incident.txt","text/plain")),
      ("Synthetic witness audio placeholder","audio",(audio(),"training-tone.wav","audio/wav")),
      ("Synthetic scene image","photo",(picture(kind="watch"),"training-image.png","image"))]
    v=video()
    if v: samples.append(("Synthetic CCTV test pattern","video",(v,"training-cctv.mp4","video/mp4")))
    for title,category,b in samples:
        if title not in rows: register(officer,cid,title,category,"Synthetic sample","standard",b,None,None,{})
    for idx,(title,category) in enumerate((("Sample wristwatch","jewellery"),("Sample phone","electronics"),("Sample keys","keys"),
         ("Sample wallet","wallet"),("Sample jewellery","jewellery")),1):
        if title in rows: continue
        seal="FC-DEMO"+str(100+idx)
        b=(picture(seal),"seal.png","image")
        views={"front":(picture(kind="watch" if idx==1 else title),"object.png","image")} if idx==1 else {}
        register(officer,cid,title,category,"Synthetic research specimen, not real evidence","standard",None,b,seal,views)
    print("Fictional sample case prepared:",cid)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("migrate","seed","user"))
    p.add_argument("--email")
    p.add_argument("--name")
    p.add_argument("--role",choices=ROLES,default="administrator")
    a=p.parse_args()
    if a.mode=="migrate":
        owner=os.environ["FC2_ADMIN_DSN"]
        if os.getenv("FC2_ROLE_PASSWORD"):
            with connect(owner,autocommit=True) as c:
                if not c.execute("select 1 from pg_roles where rolname='fc2_runtime'").fetchone():
                    c.execute(sql.SQL("create role fc2_runtime login password {}").format(sql.Literal(os.environ["FC2_ROLE_PASSWORD"])))
        install(owner,grants=True); print("Migrations applied.")
    elif a.mode=="seed":
        if os.getenv("FC2_LOCAL_HTTP")!="1" or os.getenv("FC2_ENABLE_DEMO_SEED")!="1":
            raise SystemExit("Seeding is restricted to an explicitly enabled local-only database.")
        seed(os.environ["FC2_DEMO_SEED_PASSWORD"])
    else:
        pw=valid_password(os.environ["FC2_NEW_USER_PASSWORD"])
        with db() as c:
            c.execute("insert into users(id,email,name,role,password_hash) values (%s,%s,%s,%s,%s)",
                      (uuid4(),valid_email(a.email.strip().lower()),a.name,a.role,PH.hash(pw)))
        print("Account created.")
if __name__=="__main__": main()
