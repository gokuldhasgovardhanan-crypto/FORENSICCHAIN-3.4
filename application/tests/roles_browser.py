"""Browser smoke test against a live local FastAPI / PostgreSQL process."""
import base64,os,subprocess,sys,time,urllib.request,shutil,socket
from secrets import token_urlsafe
from pathlib import Path
from tempfile import TemporaryDirectory
import pgserver
from psycopg import connect
from playwright.sync_api import sync_playwright,expect
from backend.db import install
from scripts.setup import seed
from scripts.fiction import picture

def main():
    os.environ["FC2_AUTH_PROVIDER"]="local"
    with TemporaryDirectory(prefix="fc2-browser-") as tmp:
        p=Path(tmp)
        os.environ["FC23_RUNS"]=str(p/"runs")
        pg=p/"pg"
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0));dbport=sock.getsockname()[1]
        pgserver.initdb(["-U","postgres","--auth-host=trust","--auth-local=trust","--no-locale","--encoding=UTF8"],pgdata=pg,timeout=15)
        pgserver.pg_ctl(["-w","-t","10","-l",str(p/"postgres.log"),"-o",f"-c unix_socket_directories= -h 127.0.0.1 -p {dbport}","start"],pgdata=pg,timeout=15)
        owner=f"postgresql://postgres@127.0.0.1:{dbport}/postgres"
        with connect(owner,autocommit=True) as c:
            c.execute("create role fc2_runtime login")
        install(owner,grants=True)
        from psycopg.conninfo import conninfo_to_dict,make_conninfo
        conn=conninfo_to_dict(owner);conn["user"]="fc2_runtime"
        pw=token_urlsafe(26)
        os.environ.update(FC2_DATABASE_URL=make_conninfo(**conn),FC2_VAULT_KEY=base64.b64encode(os.urandom(32)).decode(),
                          FC2_LOCAL_HTTP="1",FC2_ALLOW_LOCAL_CUSTODY="1")
        seed(pw)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
        url=f"http://127.0.0.1:{port}"
        with (p/"uvicorn.log").open("w+") as log:
            server=subprocess.Popen([sys.executable,"-m","uvicorn","backend.main:app","--host","127.0.0.1","--port",str(port),"--no-access-log"],stdout=log,stderr=log)
            worker=subprocess.Popen([sys.executable,"-m","backend.worker"],stdout=log,stderr=log)
            try:
                for i in range(50):
                    try: urllib.request.urlopen(url+"/api/v1/health",timeout=.5).close();break
                    except OSError: time.sleep(.12)
                else:
                    log.seek(0); raise RuntimeError(log.read())
                with sync_playwright() as pl:
                    browser=pl.chromium.launch(executable_path=os.getenv("FC2_CHROMIUM"),headless=True,args=["--no-sandbox"])
                    page=browser.new_page(viewport={"width":1280,"height":850},accept_downloads=True)
                    errors=[]
                    page.on("pageerror",lambda e:errors.append(str(e)))
                    page.goto(url)
                    for role in ['officer','administrator','expert','custodian','judicial','supervisor','investigator']:
                        expect(page.get_by_role("heading",name="Sign in")).to_be_visible()
                        page.get_by_label("Workspace role").select_option(role)
                        if role=='officer':
                            page.evaluate("document.fonts.ready")
                            assert page.evaluate("""["Manrope","IBM Plex Sans","IBM Plex Mono"].every(name=>[...document.fonts].some(f=>f.family.includes(name) && f.status==="loaded"))""")
                            page.screenshot(path="Role-Login.png")
                            page.set_viewport_size({"width":375,"height":810})
                            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                            page.set_viewport_size({"width":1360,"height":940})
                        page.get_by_label("Email address").fill(role+"@forensicchain.invalid")
                        page.get_by_label("Password",exact=True).fill(pw)
                        page.get_by_role("button",name="Sign in",exact=True).click()
                        if role=='administrator':
                            expect(page.get_by_text("Account administration")).to_be_visible()
                            expect(page.get_by_text("Digital vault")).to_have_count(0)
                        else:
                            expect(page.get_by_role("heading",name="Evidence Operations")).to_be_visible()
                            expect(page.locator(".ring25")).to_be_visible()
                            if role=='officer':
                                expect(page.get_by_text("Sample wristwatch").first).to_be_visible()
                                page.screenshot(path="Evidence-Dashboard.png")
                                page.set_viewport_size({"width":375,"height":810})
                                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                                page.set_viewport_size({"width":1360,"height":940})
                        page.get_by_role("button",name="Sign out").click()
                        print(role,flush=True)
                    assert not errors,errors
                    browser.close()
            finally:
                worker.terminate()
                worker.wait(timeout=8)
                server.terminate()
                try: server.wait(timeout=8)
                except subprocess.TimeoutExpired: server.kill();server.wait()
                pgserver.pg_ctl(["-w","-t","8","-m","fast","stop"],pgdata=pg,timeout=12)

if __name__=="__main__": main()
