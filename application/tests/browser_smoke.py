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
                    expect(page.get_by_role("heading",name="Sign in")).to_be_visible()
                    page.get_by_label("Workspace role").select_option("officer")
                    page.get_by_label("Email address").fill("officer@forensicchain.invalid")
                    page.get_by_label("Password",exact=True).fill(pw)
                    page.get_by_role("button",name="Sign in",exact=True).click()
                    expect(page.get_by_role("heading",name="Evidence Operations")).to_be_visible()
                    expect(page.get_by_role("heading",name="Evidence processing")).to_be_visible()
                    page.get_by_role("navigation",name="Workspace").get_by_text("Digital vault").click()
                    expect(page.get_by_role("heading",name="Digital evidence vault")).to_be_visible()
                    page.get_by_role("link",name="Synthetic incident note",exact=False).click()
                    page.get_by_role("button",name="Verification",exact=True).click()
                    page.get_by_role("button",name="Verify SHA-256").click()
                    expect(page.locator(".hash .pill")).to_have_text("Verified")
                    expect(page.locator(".feedback.good[role=status]")).to_be_visible()
                    page.get_by_label("Optional working copy",exact=False).set_input_files({"name":"modified.txt","mimeType":"text/plain","buffer":b"modified copy"})
                    page.get_by_role("button",name="Verify SHA-256").click()
                    expect(page.locator(".hash .pill")).to_have_text("Hash mismatch")
                    expect(page.locator(".feedback.danger[role=alert]")).to_be_visible()
                    expect(page.locator(".success")).to_have_count(0)
                    page.locator(".feedback.danger").evaluate("el=>el.scrollIntoView({block: 'center'})")
                    page.screenshot(path="Integrity-Alert.png")
                    expect(page.get_by_text("Transfer on hold",exact=True)).to_be_visible()
                    page.get_by_role("button",name="Custody",exact=True).click()
                    expect(page.get_by_role("button",name="Request transfer")).to_have_count(0)
                    page.get_by_role("button",name="View findings").click()
                    expect(page.locator(".compare33 code")).to_have_count(2)
                    page.set_viewport_size({"width":375,"height":810})
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"),"mobile hold overflow"
                    page.set_viewport_size({"width":1420,"height":1060})
                    page.evaluate("window.scrollTo(0,0)")
                    page.screenshot(path="Custody-Hold.png")
                    supervisor=browser.new_page(viewport={"width":1420,"height":1070})
                    supervisor.goto(url)
                    supervisor.get_by_label("Workspace role").select_option("supervisor")
                    supervisor.get_by_label("Email address").fill("supervisor@forensicchain.invalid")
                    supervisor.get_by_label("Password",exact=True).fill(pw)
                    supervisor.get_by_role("button",name="Sign in",exact=True).click()
                    expect(supervisor.get_by_role("heading",name="Evidence Operations")).to_be_visible()
                    supervisor.get_by_role("navigation",name="Workspace").get_by_text("Exceptions & review").click()
                    supervisor.get_by_role("link",name="Synthetic incident note",exact=False).first.click()
                    supervisor.locator("select[name=decision]").select_option("resolve")
                    supervisor.get_by_label("Qualified review finding").fill("Checked the original. The supplied file was a different copy.")
                    supervisor.get_by_role("button",name="Record supervisor decision").click()
                    expect(supervisor.locator(".finding33")).to_contain_text("different copy")
                    expect(supervisor.locator(".hold33")).to_have_count(0)
                    supervisor.screenshot(path="Supervisor-Review.png")
                    supervisor.close()
                    page.reload()
                    page.get_by_role("button",name="Custody",exact=True).click()
                    expect(page.get_by_role("button",name="Request transfer")).to_be_visible()
                    expect(page.locator(".hold33")).to_have_count(0)
                    with page.expect_download() as down:
                        page.get_by_role("link",name="PDF report").click()
                    assert Path(down.value.path()).read_bytes().startswith(b"%PDF")
                    page.set_viewport_size({"width":380,"height":780})
                    page.get_by_role("button",name="Toggle navigation").click()
                    page.get_by_role("navigation",name="Workspace").get_by_text("PEPTDS 2.0").click()
                    expect(page.get_by_role("heading",name="PEPTDS 2.0")).to_be_visible()
                    page.get_by_role("link",name="Sample wristwatch",exact=False).click()
                    expect(page.get_by_role("heading",name="Sample wristwatch")).to_be_visible()
                    assert page.locator("body").evaluate("el=>el.scrollWidth<=window.innerWidth"),"mobile horizontal overflow"
                    page.get_by_role("button",name="Verification",exact=True).click()
                    page.get_by_text("Submit authorized inspection",exact=True).click()
                    page.get_by_label("Current seal photo").set_input_files({"name":"mock.png","mimeType":"image/png","buffer":picture("FC-DEMO101",change=True)})
                    page.get_by_label("Manually observed seal serial").fill("FC-DEMO999")
                    page.get_by_role("button",name="Queue inspection").click()
                    expect(page.get_by_text("Queued",exact=False).last).to_be_visible()
                    for _ in range(70):
                        time.sleep(.3)
                        page.get_by_role("button",name="Refresh results").click()
                        if page.get_by_text("Critical exception",exact=False).count(): break
                    page.locator("summary").filter(has_text="Critical exception").click()
                    expect(page.get_by_text("Critical exception",exact=True)).to_be_visible()
                    expect(page.get_by_alt_text("Measured differences on seal baseline")).to_be_visible()
                    expect(page.get_by_alt_text("Seal anomaly distance",exact=True)).to_be_visible()
                    page.wait_for_function("""() => document.querySelector('img[alt="Seal anomaly distance"]')?.naturalWidth>0""")
                    page.set_viewport_size({"width":1280,"height":850})
                    if os.getenv("FC23_PREVIEW"):
                        page.get_by_alt_text("Seal anomaly distance",exact=True).evaluate("img=>img.scrollIntoView({block:'center'})")
                        page.wait_for_timeout(450)
                        page.screenshot(path="inspection-preview.png")
                    page.get_by_role("button",name="Sign out").click()
                    page.get_by_label("Workspace role").select_option("supervisor")
                    page.get_by_label("Email address").fill("supervisor@forensicchain.invalid")
                    page.get_by_label("Password",exact=True).fill(pw)
                    page.get_by_role("button",name="Sign in",exact=True).click()
                    page.get_by_role("navigation",name="Workspace").get_by_text("Model registry").click()
                    expect(page.get_by_text("MobileNetV3",exact=True)).to_be_visible(timeout=30000)
                    if os.getenv("FC23_PREVIEW"):
                        page.evaluate("window.scrollTo(0,0)")
                        page.wait_for_timeout(400)
                        page.screenshot(path="training-preview.png")
                    page.get_by_role("button",name="Missed changes").click()
                    expect(page.get_by_text("Out of 90 changed test views.",exact=False)).to_be_visible()
                    page.get_by_role("button",name="Study details").click()
                    expect(page.get_by_role("dialog")).to_be_visible()
                    expect(page.get_by_text("5.5 TPS")).to_be_visible()
                    page.keyboard.press("Escape")
                    expect(page.get_by_role("dialog")).not_to_be_visible()
                    page.get_by_role("button",name="False alarms").click()
                    page.get_by_role("button",name="Train and evaluate").click()
                    expect(page.get_by_text("Evaluation complete",exact=True)).to_be_visible(timeout=120000)
                    page.get_by_text("View experiment results",exact=True).click()
                    page.set_viewport_size({"width":380,"height":780})
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"),"model dashboard overflow"
                    assert not errors,errors
                    browser.close()
                print("Chromium passed: sign-in, live dashboard, both SHA-256 outcomes, PDF download, mobile inspection, heatmap, exception, supervisor training and metrics.")
            finally:
                worker.terminate()
                worker.wait(timeout=8)
                server.terminate()
                try: server.wait(timeout=8)
                except subprocess.TimeoutExpired: server.kill();server.wait()
                pgserver.pg_ctl(["-w","-t","8","-m","fast","stop"],pgdata=pg,timeout=12)

if __name__=="__main__": main()
