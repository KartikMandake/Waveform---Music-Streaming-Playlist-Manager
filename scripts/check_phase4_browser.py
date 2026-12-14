"""Exercise actual listener flows against the running API with Chrome."""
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
    results = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=True)
        try:
            for viewport, width, height in [('desktop', 1440, 1100), ('mobile', 390, 844)]:
                context = browser.new_context(viewport={'width': width, 'height': height}, device_scale_factor=1)
                page = context.new_page()
                errors = []
                event_batches = {}
                page.on('pageerror', lambda error: errors.append(str(error)))
                def capture_events(request):
                    if request.method == 'POST' and request.url.endswith('/api/events'):
                        key = request.headers.get('idempotency-key')
                        event_batches.setdefault(key, set()).add(json.dumps(request.post_data_json, sort_keys=True))
                page.on('request', capture_events)
                page.add_init_script('''window.audioGraphs = {contexts:0, sources:0, analysers:[]};
                const Original=window.AudioContext;
                window.AudioContext=class extends Original {
                  constructor(...args){super(...args);window.audioGraphs.contexts++}
                  createMediaElementSource(...args){window.audioGraphs.sources++; return super.createMediaElementSource(...args)}
                  createAnalyser(){const value=super.createAnalyser();window.audioGraphs.analysers.push(value);return value}
                };''')
                page.goto(args.url, wait_until='networkidle')
                page.get_by_label('Or use your own demo email').fill(f'ui-{viewport}-{uuid4().hex[:8]}@waveform.local')
                page.get_by_role('button', name='Continue', exact=True).click()
                page.get_by_role('heading', name='How are you feeling today?').wait_for()
                page.get_by_role('button', name='Play Still Water', exact=True).click()
                page.wait_for_function("document.querySelector('audio').currentTime>.5 && !document.querySelector('audio').paused")
                page.locator('audio').evaluate("element=>element.dataset.identity='original'")
                page.get_by_label('Seek', exact=True).fill('12000')
                page.wait_for_function("document.querySelector('audio').currentTime>=12")
                page.get_by_role('button', name='Save Still Water', exact=True).first.click()
                page.get_by_role('button', name='Unsave Still Water', exact=True).first.wait_for()
                nav = page.get_by_role('navigation', name='Mobile navigation' if viewport == 'mobile' else 'Main navigation', exact=True)
                nav.get_by_role('link', name='Library' if viewport == 'mobile' else 'Your library', exact=True).click()
                page.get_by_role('button', name='New playlist', exact=True).click()
                dialog = page.get_by_role('dialog')
                dialog.get_by_label('Playlist name', exact=True).fill('Browser listening')
                dialog.get_by_role('button', name='Create playlist', exact=True).click()
                page.get_by_role('heading', name='Browser listening', exact=True).wait_for()
                playlist_url = page.url
                page.get_by_role('button', name='Add tracks', exact=True).click()
                dialog = page.get_by_role('dialog')
                dialog.get_by_role('button', name='Still Water', exact=True).click()
                expect(dialog.get_by_role('button', name='Still Water', exact=True)).to_be_disabled()
                dialog.get_by_role('button', name='Paper Lanterns', exact=True).click()
                expect(dialog.get_by_role('button', name='Paper Lanterns', exact=True)).to_be_disabled()
                dialog.get_by_role('button', name='Close Add tracks', exact=True).click()
                page.get_by_label('Move Still Water down', exact=True).click()
                expect(page.locator('.playlist-tracks li').first).to_contain_text('Paper Lanterns')
                page.get_by_role('button', name='Rename', exact=True).click()
                dialog.get_by_label('Playlist name', exact=True).fill('Evening collection')
                dialog.get_by_role('button', name='Save name', exact=True).click()
                page.get_by_role('heading', name='Evening collection', exact=True).wait_for()
                page.get_by_role('button', name='Play playlist', exact=True).click()
                page.wait_for_function("document.querySelector('audio').currentTime>.3 && !document.querySelector('audio').paused")
                page.get_by_role('button', name='Shuffle', exact=True).click()
                page.locator('.mobile-queue' if viewport == 'mobile' else '.player-extras button').click()
                expect(page.get_by_role('region', name='Playback queue')).to_contain_text('Still Water')
                page.get_by_role('button', name='Close queue', exact=True).click()
                nav.get_by_role('link', name='Search', exact=True).click()
                page.get_by_role('textbox', name='Search music', exact=True).fill('Still Water')
                page.get_by_role('heading', name='Sounds for “Still Water”', exact=True).wait_for()
                page.get_by_role('button', name='Add Still Water to playlist', exact=True).click()
                dialog.get_by_role('button', name='Evening collection', exact=True).click()
                expect(dialog).not_to_be_visible()
                assert page.locator('audio').get_attribute('data-identity') == 'original'
                page.get_by_role('button', name='Settings', exact=True).click()
                dialog.get_by_label('Audio quality', exact=True).select_option('96')
                dialog.get_by_label('Mood sensitivity', exact=True).fill('0.8')
                dialog.get_by_role('button', name='Save preferences', exact=True).click()
                expect(dialog).not_to_be_visible()
                nav.get_by_role('link', name='Home', exact=True).click()
                page.get_by_label('Describe your mood', exact=True).fill('Help me unwind')
                expect(page.get_by_role('button', name='Play Waveform', exact=True)).to_be_disabled()
                page.get_by_role('checkbox').check()
                page.get_by_role('button', name='Play Waveform', exact=True).click()
                page.wait_for_function("document.querySelector('audio').currentTime>.3 && !document.querySelector('audio').paused")
                page.wait_for_function('''()=>{const analyser=window.audioGraphs.analysers[0];if(!analyser)return false;const bins=new Uint8Array(analyser.frequencyBinCount);analyser.getByteFrequencyData(bins);return analyser.context.state==='running' && bins.some(value=>value>0)}''', timeout=10000)
                graph = page.evaluate('''()=>{const graph=window.audioGraphs;const analyser=graph.analysers[0];const bins=new Uint8Array(analyser.frequencyBinCount);analyser.getByteFrequencyData(bins);return {contexts:graph.contexts,sources:graph.sources,fftSize:analyser.fftSize,contextState:analyser.context.state,nonzero:bins.some(value=>value>0)}}''')
                assert graph == {'contexts': 1, 'sources': 1, 'fftSize': 2048, 'contextState':'running', 'nonzero': True}, graph
                # Offline playback events stay queued and drain after reconnect.
                context.set_offline(True)
                page.get_by_role('button', name='Pause', exact=True).click()
                page.wait_for_timeout(5200)
                assert page.evaluate("Object.keys(localStorage).filter(key=>key.startsWith('waveform-events:')).some(key=>JSON.parse(localStorage[key]).length>0)")
                context.set_offline(False)
                page.wait_for_function("Object.keys(localStorage).filter(key=>key.startsWith('waveform-events:')).every(key=>JSON.parse(localStorage[key]).length===0)", timeout=20000)
                # Delete only the playlist created by this test.
                page.goto(playlist_url, wait_until='networkidle')
                page.get_by_role('button', name='Remove Still Water', exact=True).click()
                expect(page.locator('.playlist-tracks li')).to_have_count(1)
                page.get_by_role('button', name='Delete playlist', exact=True).click()
                dialog.get_by_role('button', name='Delete playlist', exact=True).click()
                page.get_by_role('heading', name='Your library.', exact=True).wait_for()
                page.get_by_role('button', name='Switch profile', exact=True).click()
                dialog.get_by_role('button', name='Take it slow', exact=False).click()
                page.get_by_role('heading', name='How are you feeling today?').wait_for()
                expect(page.get_by_role('heading', name='Evening collection', exact=True)).to_have_count(0)
                page.get_by_role('button', name='Play Still Water', exact=True).first.wait_for()
                page.get_by_role('button', name='Play Still Water', exact=True).first.click()
                page.wait_for_function("document.querySelector('audio').currentTime>.5 && !document.querySelector('audio').paused")
                page.wait_for_load_state('networkidle')
                page.wait_for_function("!document.querySelector('[role=status]') && [...document.querySelectorAll('.track-card img')].filter(img=>img.getBoundingClientRect().top<innerHeight).every(img=>img.complete && img.naturalWidth>0)")
                page.evaluate('window.scrollTo(0,0)')
                page.screenshot(path=f'docs/artifacts/phase-4-{viewport}.png')
                page.screenshot(path=f'docs/artifacts/phase-4-{viewport}-full.png', full_page=True)
                assert not page.evaluate('document.documentElement.scrollWidth>innerWidth')
                assert not errors, errors
                assert all(len(payloads) == 1 for payloads in event_batches.values())
                max_batch = max(len(json.loads(next(iter(payloads)))['events']) for payloads in event_batches.values())
                assert max_batch > 1, max_batch
                results.append({'viewport': viewport, 'playlist_crud_order_play_shuffle': True, 'library_and_search': True, 'typed_mood_consent': True, 'preferences': True, 'playback_seek_navigation': True, 'audio_graph': graph, 'offline_events_recovered': True, 'largest_event_batch': max_batch, 'immutable_retry_payloads': True, 'profile_switch': True, 'page_errors': errors, 'horizontal_overflow': False})
                context.close()
        except Exception:
            page.screenshot(path='docs/artifacts/phase-4-check-failure.png', full_page=True)
            raise
        finally:
            browser.close()
    Path('docs/artifacts/phase-4-browser-checks.json').write_text(json.dumps(results, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    temporary = Path('.cache/browser-temp').resolve()
    temporary.mkdir(parents=True, exist_ok=True)
    os.environ['TEMP'] = os.environ['TMP'] = str(temporary)
    main()
