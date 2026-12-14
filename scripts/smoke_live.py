"""Verify a real signed-in session, mood queue and every HLS level without logging capabilities.

Set WAVEFORM_SMOKE_TOKEN to a short-lived app session from a dedicated test identity.
--demo performs local-only email login. --browser adds decoded playback/analyser checks.
"""
import argparse
import json
import os
from urllib.parse import urljoin, urlsplit, parse_qsl, urlencode, urlunsplit
from uuid import uuid4
import httpx


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--api', default=os.getenv('WAVEFORM_SMOKE_API_URL', 'http://127.0.0.1:4173/api'))
    parser.add_argument('--web', default=os.getenv('WAVEFORM_SMOKE_WEB_URL', 'http://127.0.0.1:4173'))
    parser.add_argument('--demo', action='store_true')
    parser.add_argument('--browser', action='store_true')
    args = parser.parse_args()
    origin = args.web.rstrip('/')
    api = args.api.rstrip('/')
    with httpx.Client(timeout=90, follow_redirects=False) as client:
        def request(method, path, **kwargs):
            result = client.request(method, api+path, **kwargs)
            if result.status_code >= 400:
                raise RuntimeError(f'Smoke check failed: {method} {path} HTTP {result.status_code}')
            return result
        health = request('GET', '/healthz').json()
        assert health['status'] == 'ok'
        expected = os.getenv('RELEASE_SHA', '')
        if expected:
            assert health['release'] == expected, 'API release mismatch'
            assert client.get(origin+'/version.json').json()['release'] == expected, 'Frontend release mismatch'
        assert request('GET', '/readyz').json()['status'] == 'ready'
        config = request('GET', '/app/config').json()
        token = os.getenv('WAVEFORM_SMOKE_TOKEN', '')
        if args.demo:
            if config['auth_mode'] != 'local_demo':
                raise RuntimeError('Demo login cannot be used on a public deployment')
            identity = request('POST', '/auth/login', json={'email':f'smoke-{uuid4().hex}@waveform.local'}).json()
            token = identity['access_token']
        if not token:
            raise RuntimeError('Set WAVEFORM_SMOKE_TOKEN from a real dedicated test-account login; no authentication bypass is provided')
        headers = {'Authorization':'Bearer '+token}
        user = request('GET', '/me', headers=headers).json()
        result = request('POST', '/aura/play', headers=headers, json={'text':'calming peaceful music', 'consent':True}).json()
        assert result['queue'], 'No playable mood queue'
        track = result['queue'][0]
        stream = request('GET', f"/tracks/{track['id']}/stream", headers=headers).json()['url']
        def get_media(url):
            response = client.get(urljoin(api+'/', url), headers={'Origin':origin})
            if response.status_code != 200:
                raise RuntimeError(f'Media fetch failed (HTTP {response.status_code}; URL omitted)')
            assert response.headers.get('access-control-allow-origin') == origin
            return response
        master = get_media(stream)
        variants = [line for line in master.text.splitlines() if line and not line.startswith('#')]
        assert len(variants) == 2
        segment_count = 0
        for variant in variants:
            playlist = get_media(urljoin(stream, variant))
            segments = [line for line in playlist.text.splitlines() if line and not line.startswith('#')]
            assert segments
            for segment in segments:
                assert get_media(urljoin(variant, segment)).content[0] == 0x47
                segment_count += 1
        parsed = urlsplit(stream)
        tampered = urlunsplit(parsed._replace(query=urlencode([(key, 'invalid' if key=='token' else value) for key,value in parse_qsl(parsed.query)])))
        assert client.get(urljoin(api+'/', tampered)).status_code == 403
        rejected = client.options(api+'/aura/play', headers={'Origin':'https://untrusted.invalid', 'Access-Control-Request-Method':'POST'})
        assert 'access-control-allow-origin' not in rejected.headers
        for route in ('/', '/search', '/library', '/auth/callback'):
            response = client.get(origin+route)
            assert response.status_code == 200 and 'text/html' in response.headers.get('content-type','')
        if args.browser:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(channel='chrome', headless=True)
                try:
                    page = browser.new_page()
                    page.add_init_script('sessionStorage.setItem("waveform-session", '+json.dumps(json.dumps({'access_token':token, 'user':user}))+');')
                    page.add_init_script('''const Original=window.AudioContext;window.smokeAnalyser=null;
                    window.AudioContext=class extends Original {createAnalyser(){const analyser=super.createAnalyser();window.smokeAnalyser=analyser;return analyser}};''')
                    page.goto(origin, wait_until='networkidle')
                    page.get_by_role('button', name='Play '+track['title'], exact=True).first.click()
                    page.wait_for_function("document.querySelector('audio').currentTime>.5 && !document.querySelector('audio').paused")
                    page.wait_for_function('''()=>{const a=window.smokeAnalyser;if(!a)return false;const values=new Uint8Array(a.frequencyBinCount);a.getByteFrequencyData(values);return values.some(v=>v>0)}''')
                finally:
                    browser.close()
        print(json.dumps({'health':True,'readiness':True,'verified_login_session':True,'mood_queue':True,'hls_segments_checked':segment_count,'tampered_token_rejected':True,'strict_cors':True,'spa_refresh':True,'browser_playback_and_analyser':args.browser}))


if __name__ == '__main__':
    try:
        main()
    except httpx.HTTPError:
        raise SystemExit('Smoke network request failed (URLs and credentials omitted)') from None
