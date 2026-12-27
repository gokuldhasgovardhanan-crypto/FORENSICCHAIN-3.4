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
                    page.set_default_timeout(6000)
                    errors=[]
                    page.on("pageerror",lambda e:errors.append(str(e)))
                    page.goto(url)
                    with page.expect_download() as dl:
                        page.get_by_text('Application guide (PDF)').click()
                    assert Path(dl.value.path()).read_bytes().startswith(b'%PDF')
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
                        page.get_by_role('button',name='AI tour',exact=True).click()
                        tour=page.get_by_role('dialog',name='AI tour')
                        expect(tour).to_be_visible()
                        if role=='officer':
                            tour.get_by_text('Next',exact=True).click()
                            page.keyboard.press('Escape')
                            page.keyboard.press('?')
                            expect(tour.get_by_text('Check your case load')).to_be_visible()
                            page.keyboard.press('ArrowRight')
                            expect(tour.get_by_text('Review exceptions')).to_be_visible()
                            tour.get_by_text('Restart tour').click()
                            page.keyboard.press('ArrowRight')
                            page.screenshot(path='AI-Tour.png')
                            for question,heading in [('How do I check a seal?','Inspect a physical'),('Export PDF report','Export an evidence'),('Verify a file','Register and verify'),('forgot my password','Resolve sign-in'),('How do I transfer custody?','Transfer responsibility')]:
                                tour.get_by_label('Ask the guide').fill(question)
                                tour.get_by_label('Ask the guide').press('Enter')
                                expect(tour.get_by_role('heading')).to_contain_text(heading)
                                tour.get_by_text('Return to my tour').click()
                            tour.get_by_text('Back',exact=True).click()
                            page.set_viewport_size({"width":375,"height":810})
                            assert page.locator('.panel30').evaluate('el=>el.scrollWidth<=el.clientWidth')
                            for _ in range(4):tour.get_by_text('Next',exact=True).click()
                            tour.get_by_text('Finish').click()
                            page.set_viewport_size({"width":1360,"height":940})
                        else:
                            page.keyboard.press('Escape')
                        expect(tour).not_to_be_visible()
                        page.get_by_role('navigation').get_by_text('Application guide',exact=True).click()
                        expect(page.get_by_role('heading',name='Application guide')).to_be_visible()
                        expect(page.locator('.manual29 details')).to_have_count(12)
                        if role=='officer':
                            page.evaluate("document.fonts.ready")
                            page.screenshot(path="Application-Guide.png")
                            page.get_by_label('Search the guide').fill("SHA-256")
                            expect(page.locator('.manual29 details')).to_have_count(2)
                            page.get_by_role('button',name='Evidence',exact=True).click()
                            expect(page.locator('.manual29 details')).to_have_count(1)
                            page.get_by_role('link',name='Open Digital vault').click()
                            expect(page.get_by_role('heading',name='Digital evidence vault')).to_be_visible()
                            page.get_by_role('button',name='Register evidence',exact=True).click()
                            page.get_by_label('Evidence title').fill('Unsaved note')
                            page.set_viewport_size({"width":375,"height":810})
                            page.get_by_label('Open quick help').click()
                            expect(page.get_by_role('dialog')).to_be_visible()
                            expect(page.locator('dialog details[open]')).to_contain_text('Register and verify')
                            assert page.evaluate("document.querySelector('dialog').scrollWidth<=document.querySelector('dialog').clientWidth")
                            page.keyboard.press('Escape')
                            expect(page.get_by_label('Evidence title')).to_have_value('Unsaved note')
                            page.set_viewport_size({"width":1360,"height":940})
                            page.get_by_label('Evidence title').press('?')
                            expect(tour).not_to_be_visible()
                            page.get_by_role('button',name='Close form').click()
                            page.keyboard.press('/')
                            expect(page.get_by_label('Search evidence')).to_be_focused()
                            page.get_by_role('link',name='Synthetic incident note').click()
                            page.get_by_role('button',name='Verification',exact=True).click()
                            page.context.grant_permissions(['clipboard-read','clipboard-write'],origin=url)
                            page.get_by_label('Copy evidence ID').click()
                            expect(page.get_by_text('Copied',exact=True)).to_be_visible()
                            ref=page.evaluate('navigator.clipboard.readText()')
                            assert ref.startswith('EV-') and ref in page.locator('.heading').inner_text()
                            page.get_by_label('Copy registered hash').click()
                            expect(page.locator('.hash').get_by_text('Copied')).to_be_visible()
                            assert page.evaluate('navigator.clipboard.readText()')==page.locator('.hash code').first.inner_text()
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
