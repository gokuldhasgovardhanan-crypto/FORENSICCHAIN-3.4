"""Local browser test using simulated email delivery and API responses."""
from pathlib import Path
from functools import partial
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from threading import Thread
from playwright.sync_api import sync_playwright,expect
import os
def main():
    server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory='frontend/dist'))
    Thread(target=server.serve_forever,daemon=True).start()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=os.getenv('FC2_CHROMIUM'),args=['--no-sandbox'])
        page=b.new_page(viewport={'width':1360,'height':900})
        user=dict(id='test',role='officer',email='officer@example.org',name='Demo officer')
        def api(route):
            path=route.request.url.split('/api/v1/')[1]
            if path=='auth/me':return route.fulfill(status=401,json={})
            if path=='auth/methods':return route.fulfill(json={'email_code':True})
            if path=='auth/email/request':
                assert route.request.post_data_json==dict(role='officer',email=user['email'])
                return route.fulfill(status=202,json={'status':'REQUEST_RECEIVED'})
            if path=='auth/email/verify':
                if route.request.post_data_json.get('code')=='01234567':return route.fulfill(json=user)
                return route.fulfill(status=401,json={'detail':'Code expired'})
            return route.fulfill(status=503,json={'detail':'Mock API'})
        page.route('**/api/v1/**',api)
        page.goto('http://127.0.0.1:'+str(server.server_port))
        page.get_by_role('button',name='Email code').click()
        page.get_by_label('Workspace role').select_option('officer')
        page.get_by_label('Email address').fill(user['email'])
        page.get_by_text('Send code',exact=True).click()
        box=page.get_by_label('One-time code')
        expect(box).to_be_visible()
        expect(box).to_have_value("")
        page.evaluate('document.fonts.ready')
        page.screenshot(path='Email-Code.png')
        page.set_viewport_size({'width':375,'height':810})
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        expect(page.get_by_text('Resend in',exact=False)).to_be_disabled()
        box.fill('999999')
        page.get_by_text('Verify and sign in').click()
        expect(page.get_by_role('alert')).to_contain_text('Code expired')
        box.fill('01234567')
        page.get_by_text('Verify and sign in').click()
        expect(page.get_by_role('heading',name='Evidence Operations')).to_be_visible()
        b.close()
    server.shutdown()
if __name__=='__main__':main()
