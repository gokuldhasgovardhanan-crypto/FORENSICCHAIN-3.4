"""Exercise the production bundle locally with synthetic recovery responses."""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright, expect

def main():
    root=Path('frontend/dist').resolve()
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=os.getenv('FC2_CHROMIUM'),args=['--no-sandbox'])
        for width in [1360,375]:
            p=b.new_page(viewport={'width':width,'height':810})
            sent=[]
            def route(r):
                path=r.request.url.split('https://mock.invalid/')[1].split('?')[0]
                if path=='api/v1/auth/me': return r.fulfill(status=401,json={})
                if path=='api/v1/auth/methods': return r.fulfill(json={'password_reset':True,'email_code':False})
                if path.startswith('api/'):
                    sent.append((path,r.request.post_data_json))
                    return r.fulfill(status=204) if path.endswith('/complete') else r.fulfill(status=202,json={})
                return r.fulfill(path=root/('index.html' if path in ('','reset-password') else path))
            p.route('**/*',route)
            p.goto('https://mock.invalid/')
            p.get_by_text('Forgot password?',exact=True).click()
            p.get_by_label('Email address').fill('user@example.org')
            p.get_by_text('Send reset link',exact=True).click()
            expect(p.get_by_text('Check your email')).to_be_visible()
            expect(p.get_by_text('Resend in',exact=False)).to_be_disabled()
            assert sent==[('api/v1/auth/recovery/request',{'email':'user@example.org'})]
            p.goto('https://mock.invalid/reset-password?error=expired')
            expect(p.get_by_text('Link unavailable')).to_be_visible()
            p.get_by_text('Request a new link').click()
            expect(p.get_by_text('Send reset link')).to_be_visible()
            p.goto('https://mock.invalid/reset-password?code=synthetic-qualifying-code')
            expect(p.get_by_text('Set a new password')).to_be_visible()
            assert '?' not in p.url and p.evaluate('!localStorage.length && !sessionStorage.length')
            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
            p.get_by_label('Email address').fill('user@example.org')
            p.get_by_label('New password',exact=True).fill('synthetic-phrase-one')
            p.get_by_label('Confirm new password').fill('synthetic-phrase-two')
            p.get_by_text('Update password',exact=True).click()
            expect(p.get_by_role('alert')).to_contain_text('do not match')
            assert len(sent)==1
            p.get_by_label('Confirm new password').fill('synthetic-phrase-one')
            p.get_by_text('Update password',exact=True).click()
            expect(p.get_by_text('Password changed',exact=True)).to_be_visible()
            assert len(sent)==2 and sent[-1][1]['code']=='synthetic-qualifying-code'
            p.get_by_text('Back to sign in').click()
            expect(p.get_by_text('Forgot password?',exact=True)).to_be_visible()
            p.close()
            print('Recovery UI passed for width',width)
        b.close()
if __name__=='__main__':main()
