"""Exercise browser PKCE/state handling with a simulated provider and real app session.

Server RS256/claim verification is covered separately by test_deployment.py.
This cannot substitute for a live provider registration/login.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlencode
from uuid import uuid4
import httpx
from playwright.sync_api import sync_playwright, expect


def main():
    url = 'http://127.0.0.1:4173'
    identity = httpx.post(url+'/api/auth/login', json={'email':f'identity-browser-{uuid4().hex}@waveform.local'}).json()
    results = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=True)
        try:
            for valid in (True, False):
                context = browser.new_context()
                page = context.new_page()
                errors, requests = [], []
                pending = {}
                page.on('pageerror', lambda error:errors.append(str(error)))
                page.route('**/api/app/config', lambda route:route.fulfill(json={'auth_mode':'oidc','mood_processing':'local'}))
                def start(route):
                    pending.update(route.request.post_data_json)
                    assert len(pending['challenge']) == 43
                    state = pending['state'] if valid else 'wrong-state'
                    route.fulfill(json={'authorization_url':url+'/auth/callback?'+urlencode({'code':'simulated-provider-code','state':state})})
                def exchange(route):
                    body = route.request.post_data_json
                    requests.append(body)
                    challenge = base64.urlsafe_b64encode(hashlib.sha256(body['verifier'].encode()).digest()).decode().rstrip('=')
                    assert challenge == pending['challenge']
                    assert body['nonce'] == pending['nonce']
                    route.fulfill(json=identity)
                page.route('**/api/auth/oidc/start', start)
                page.route('**/api/auth/oidc/exchange', exchange)
                page.goto(url, wait_until='networkidle')
                assert page.get_by_label('Or use your own demo email').count() == 0
                page.get_by_role('button', name='Continue with secure sign-in').click()
                if valid:
                    page.get_by_role('heading', name='How are you feeling today?').wait_for()
                    assert len(requests) == 1, 'One-use code was exchanged more than once'
                    assert page.evaluate('location.search') == ''
                    assert page.evaluate("sessionStorage.getItem('waveform-oidc-pending')") is None
                else:
                    expect(page.get_by_role('alert')).to_contain_text('Sign-in expired or was cancelled')
                    assert not requests
                    assert page.evaluate("sessionStorage.getItem('waveform-session')") is None
                assert not errors, errors
                results.append({'provider_simulated':True,'valid_state':valid,'exchange_count':len(requests),'pkce_nonce_and_state_checks':True,'page_errors':errors})
                context.close()
        finally:
            browser.close()
    Path('docs/artifacts/phase-5-identity-browser-checks.json').write_text(json.dumps(results, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    temporary = Path('.cache/browser-temp').resolve()
    temporary.mkdir(parents=True, exist_ok=True)
    os.environ['TEMP'] = os.environ['TMP'] = str(temporary)
    main()
