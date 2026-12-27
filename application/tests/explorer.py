"""Optional browser check using the real Fabric integration fixture."""
import os,time,sys,subprocess,socket
from playwright.sync_api import sync_playwright,expect
from .test_fc2 import PW
def check_browser(tx):
    with socket.socket() as s:
        s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    server=subprocess.Popen([sys.executable,'-m','uvicorn','backend.main:app','--host','127.0.0.1','--port',str(port),'--no-access-log'])
    try:
        for _ in range(100):
            try:
                with socket.create_connection(('127.0.0.1',port),timeout=.2):break
            except OSError:time.sleep(.15)
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.getenv('FC2_CHROMIUM'),args=['--no-sandbox'])
            page=browser.new_page(viewport={'width':1320,'height':970})
            page.goto(f'http://127.0.0.1:{port}')
            page.get_by_label("Workspace role").select_option("judicial")
            page.get_by_label('Email address').fill('judicial@lab.invalid')
            page.get_by_label('Password',exact=True).fill(PW)
            page.get_by_role('button',name='Sign in',exact=True).click()
            page.get_by_role('navigation').get_by_text('Fabric explorer').click()
            page.get_by_role('button',name='Verify evidence history').first.click()
            expect(page.get_by_text('3 of 3 events matched',exact=False)).to_be_visible(timeout=20000)
            page.screenshot(path=os.environ['FC24_PREVIEW'])
            page.get_by_label('Search transaction records').fill(tx)
            page.get_by_role('button',name='Search',exact=True).click()
            expect(page.locator('.anchor24')).to_have_count(1)
            page.set_viewport_size({'width':390,'height':850})
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            print('Explorer verification and transaction search passed',flush=True)
            browser.close()
    finally:
        server.terminate();server.wait(timeout=12)
