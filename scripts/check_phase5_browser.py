"""Final visualizer, speech boundary, privacy and keyboard checks on real services.

Speech provider responses are simulated; playback and API requests are real.
No microphone recording or vendor speech availability is claimed by this test.
"""
import json
import os
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import sync_playwright, expect


def login(page):
    page.goto('http://127.0.0.1:4173', wait_until='networkidle')
    page.get_by_label('Or use your own demo email').fill(f'final-{uuid4().hex}@waveform.local')
    page.get_by_role('button', name='Continue', exact=True).click()
    page.get_by_role('heading', name='How are you feeling today?').wait_for()


def main():
    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='chrome', headless=True, args=['--enable-unsafe-swiftshader'])
        try:
            for mode in ['animated', 'reduced', 'fallback']:
                context = browser.new_context(viewport={'width': 390 if mode == 'reduced' else 1440, 'height': 1000}, reduced_motion='reduce' if mode == 'reduced' else 'no-preference')
                if mode == 'fallback':
                    context.add_init_script("const original=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(kind,...args){return kind==='webgl2'?null:original.call(this,kind,...args)}")
                context.add_init_script("""window.speechStarts=0;window.speechMode='success';
                window.SpeechRecognition=class {
                  start(){window.speechStarts++;setTimeout(()=>{
                    if(window.speechMode==='denied')this.onerror?.({error:'not-allowed'});
                    else this.onresult?.({results:[[{transcript:'calming peaceful music'}]]});
                    this.onend?.();},50)}
                  abort(){}
                };""")
                page = context.new_page()
                errors = []
                page.on('pageerror', lambda error: errors.append(str(error)))
                login(page)
                canvas = page.locator('.aurora canvas')
                expect(canvas).to_have_attribute('data-renderer', 'fallback' if mode == 'fallback' else 'webgl2')
                assert page.locator('.aurora').evaluate("element=>getComputedStyle(element).backgroundImage!=='none'")
                if mode == 'reduced':
                    expect(canvas).to_have_attribute('data-motion', 'reduced')
                    before = canvas.get_attribute('data-frames')
                    page.wait_for_timeout(700)
                    assert canvas.get_attribute('data-frames') == before
                elif mode == 'animated':
                    page.wait_for_timeout(2500)
                    assert int(canvas.get_attribute('data-frames')) > 10
                fps = canvas.get_attribute('data-fps')
                page.get_by_role('button', name='Describe mood with voice').click()
                dialog = page.get_by_role('dialog', name='Voice input consent')
                expect(dialog.get_by_role('button', name='Start listening')).to_be_disabled()
                assert page.evaluate('window.speechStarts') == 0
                page.keyboard.press('Tab')
                assert dialog.evaluate('element=>element.contains(document.activeElement)')
                dialog.get_by_role('checkbox').check()
                dialog.get_by_role('button', name='Start listening').click()
                expect(page.get_by_label('Describe your mood', exact=True)).to_have_value('calming peaceful music')
                expect(page.get_by_role('button', name='Play Waveform', exact=True)).to_be_disabled()
                page.get_by_role('checkbox').check()
                with page.expect_response(lambda response: response.url.endswith('/api/aura/play') and response.request.method == 'POST') as response:
                    page.get_by_role('button', name='Play Waveform', exact=True).click()
                payload = response.value.json()
                assert payload['queue'] and payload['trace']['stt']['source'] == 'client_reported'
                page.wait_for_function("document.querySelector('audio').currentTime>.3 && !document.querySelector('audio').paused")
                page.evaluate("window.speechMode='denied'")
                page.get_by_role('button', name='Describe mood with voice').click()
                dialog.get_by_role('checkbox').check()
                dialog.get_by_role('button', name='Start listening').click()
                expect(page.locator('.voice-status')).to_contain_text('Microphone access was denied')
                page.get_by_label('Describe your mood', exact=True).fill('typed fallback')
                page.evaluate('window.SpeechRecognition=undefined;window.webkitSpeechRecognition=undefined')
                page.get_by_role('button', name='Describe mood with voice').click()
                expect(page.locator('.voice-status')).to_contain_text('Voice is unavailable')
                page.get_by_role('button', name='Settings', exact=True).click()
                page.get_by_role('button', name='Clear my mood data', exact=True).click()
                expect(page.get_by_role('dialog')).not_to_be_visible()
                expect(page.get_by_label('Describe your mood', exact=True)).to_have_value('')
                state = page.evaluate("""async()=>{const session=JSON.parse(sessionStorage.getItem('waveform-session'));return (await fetch('/api/home',{headers:{Authorization:'Bearer '+session.access_token}})).json()}""")
                assert state['current_mood'] is None and state['current_queue'] == []
                page.get_by_role('button', name='Dismiss message').click()
                page.get_by_role('button', name='Play Still Water', exact=True).first.click()
                page.wait_for_function("document.querySelector('audio').currentTime>.3")
                page.evaluate('window.scrollTo(0,0)')
                page.screenshot(path=f'docs/artifacts/phase-5-{mode}.png', full_page=True)
                assert not page.evaluate('document.documentElement.scrollWidth>innerWidth')
                assert page.locator('h1').count() == 1
                assert page.get_by_role('main').count() == 1
                assert not errors, errors
                results.append({'mode': mode, 'fps_observed': fps, 'voice_consent_and_simulated_transcript_to_real_playback': True, 'denied_and_unsupported_typed_fallback': True, 'privacy_delete_and_queue_clear': True, 'keyboard_dialog_focus': True, 'horizontal_overflow': False, 'page_errors': errors})
                context.close()
        finally:
            browser.close()
    Path('docs/artifacts/phase-5-browser-checks.json').write_text(json.dumps(results, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    temporary = Path('.cache/browser-temp').resolve()
    temporary.mkdir(parents=True, exist_ok=True)
    os.environ['TEMP'] = os.environ['TMP'] = str(temporary)
    main()
