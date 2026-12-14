"""Check resume, rendition selection, signed-link recovery and expired login."""
import argparse
import json
import os
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import sync_playwright, expect


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--url', default='http://127.0.0.1:4173')
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=True)
        page = browser.new_page(viewport={'width': 1280, 'height': 900})
        page.add_init_script("""const original=HTMLMediaElement.prototype.canPlayType;
        HTMLMediaElement.prototype.canPlayType=function(type){return type.includes('mpegurl')?'':original.call(this,type)};""")
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        try:
            page.goto(args.url, wait_until='networkidle')
            page.get_by_label('Or use your own demo email').fill(f'player-{uuid4().hex[:8]}@waveform.local')
            page.get_by_role('button', name='Continue', exact=True).click()
            page.get_by_role('button', name='Play Still Water', exact=True).click()
            page.wait_for_function("document.querySelector('audio').currentTime>.5 && !document.querySelector('audio').paused")
            page.get_by_label('Seek', exact=True).fill('8000')
            page.get_by_role('button', name='Pause', exact=True).click()
            page.evaluate("window.dispatchEvent(new Event('online'))")
            page.get_by_role('button', name='Resume Still Water', exact=True).wait_for(timeout=20000)
            page.get_by_role('button', name='Resume Still Water', exact=True).click()
            page.wait_for_function("document.querySelector('audio').currentTime>=8 && !document.querySelector('audio').paused")
            expect(page.locator('audio')).to_have_count(1)
            page.get_by_role('button', name='Settings', exact=True).click()
            page.get_by_role('dialog').get_by_label('Audio quality', exact=True).select_option('96')
            page.get_by_role('dialog').get_by_role('button', name='Save preferences', exact=True).click()
            expect(page.get_by_role('dialog')).not_to_be_visible()
            page.reload(wait_until='networkidle')
            page.get_by_role('button', name='Settings', exact=True).click()
            expect(page.get_by_role('dialog').get_by_label('Audio quality', exact=True)).to_have_value('96')
            page.get_by_role('button', name='Close Make it feel like you', exact=True).click()
            request_counts = {'stream': 0, 'rejected_manifest': 0, 'v96': 0}

            def stream(route):
                request_counts['stream'] += 1
                route.continue_()

            def master(route):
                if request_counts['stream'] == 1:
                    request_counts['rejected_manifest'] += 1
                    route.fulfill(status=403, body='Expired media link')
                else:
                    route.continue_()

            page.route('**/api/tracks/*/stream', stream)
            page.route('**/api/media/**/master.m3u8?*', master)
            page.on('request', lambda request: request_counts.__setitem__('v96', request_counts['v96'] + 1) if '/v96/' in request.url else None)
            page.get_by_role('button', name='Play After the Rain', exact=True).click()
            page.wait_for_function("document.querySelector('audio').currentTime>.5 && !document.querySelector('audio').paused", timeout=45000)
            assert request_counts['stream'] >= 2 and request_counts['rejected_manifest'] >= 1 and request_counts['v96'] > 0, request_counts
            page.get_by_role('button', name='Settings', exact=True).click()
            page.get_by_role('dialog').get_by_label('Audio quality', exact=True).select_option('192')
            with page.expect_request(lambda request: '/v192/index.m3u8' in request.url, timeout=15000):
                page.get_by_role('dialog').get_by_role('button', name='Save preferences', exact=True).click()
            # The queue is the full catalog: next/previous keep the same audio element.
            page.locator('audio').evaluate("element=>element.dataset.identity='one'")
            page.get_by_role('button', name='Next track', exact=True).click()
            expect(page.locator('.player-track strong')).to_have_text('Blue Hour')
            page.wait_for_function("document.querySelector('audio').currentTime>.3 && !document.querySelector('audio').paused")
            page.get_by_role('button', name='Previous track', exact=True).click()
            expect(page.locator('.player-track strong')).to_have_text('After the Rain')
            assert page.locator('audio').get_attribute('data-identity') == 'one'
            page.wait_for_function("document.querySelector('audio').currentTime>.3 && !document.querySelector('audio').paused")
            page.get_by_label('Seek', exact=True).fill('23000')
            expect(page.locator('.player-track strong')).to_have_text('Blue Hour', timeout=15000)
            page.wait_for_function("document.querySelector('audio').currentTime>.3 && !document.querySelector('audio').paused")
            page.get_by_role('button', name='Pause', exact=True).click()
            page.wait_for_function("""async()=>{const session=JSON.parse(sessionStorage.getItem('waveform-session'));const response=await fetch('/api/history',{headers:{Authorization:'Bearer '+session.access_token}});const data=await response.json();return data.events.some(event=>event.event_type==='complete')}""", timeout=15000)
            # Simulate login expiration independently of media signatures.
            page.route('**/api/home', lambda route: route.fulfill(status=401, content_type='application/json', body='{"detail":"Session expired"}'))
            page.reload(wait_until='networkidle')
            page.get_by_role('heading', name='Make yourself at home.', exact=True).wait_for()
            assert page.locator('audio').evaluate('element=>element.paused')
            assert not errors, errors
            result = {'resume_at_8_seconds': True, 'quality_persists_reload': True, 'explicit_96_and_192_renditions': True, 'expired_media_403_recovers': True, 'media_requests': request_counts, 'previous_next_single_element': True, 'automatic_next_and_completion_event': True, 'expired_session_returns_to_profiles': True, 'page_errors': errors}
            Path('docs/artifacts/phase-4-player-checks.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
            print(json.dumps(result, indent=2))
        except Exception:
            page.screenshot(path='docs/artifacts/phase-4-player-failure.png', full_page=True)
            raise
        finally:
            browser.close()


if __name__ == '__main__':
    temporary = Path('.cache/browser-temp').resolve()
    temporary.mkdir(parents=True, exist_ok=True)
    os.environ['TEMP'] = os.environ['TMP'] = str(temporary)
    main()
