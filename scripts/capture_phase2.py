"""Verify real browser playback and capture listener-facing catalog screens."""
import argparse
import json
import os
from pathlib import Path

from playwright.sync_api import sync_playwright


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:4173")
    parser.add_argument("--phase",type=int,default=2)
    args = parser.parse_args()
    results = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            for name, width, height in (("desktop",1440,1100),("mobile",390,844)):
                page = browser.new_page(viewport={"width":width,"height":height},device_scale_factor=1)
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(args.url,wait_until="networkidle")
                page.get_by_role("heading",name="The original sessions").wait_for()
                page.get_by_text("12 tracks",exact=True).wait_for(timeout=20000)
                assert not page.get_by_text("Your local runtime",exact=True).count()
                page.get_by_role("button",name="Play Still Water",exact=True).click()
                page.wait_for_function("document.querySelector('audio').currentTime > 0.5 && !document.querySelector('audio').paused",timeout=30000)
                current = page.locator("audio").evaluate("element => ({time:element.currentTime,duration:element.duration,paused:element.paused})")
                page.locator("audio").evaluate("element => element.currentTime = 12")
                page.wait_for_function("document.querySelector('audio').currentTime >= 12 && !document.querySelector('audio').seeking",timeout=15000)
                overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
                assert not overflow and not errors, errors
                page.locator("audio").evaluate("element => element.pause()")
                page.screenshot(path=f"docs/artifacts/phase-{args.phase}-{name}-full.png",full_page=True)
                page.screenshot(path=f"docs/artifacts/phase-{args.phase}-{name}.png",full_page=False)
                results.append({"viewport":name,"width":width,"playback":current,"seek_to_12s":True,"horizontal_overflow":overflow,"page_errors":errors,"concept_pages_present":False})
                page.close()
        finally:
            browser.close()
    Path(f"docs/artifacts/phase-{args.phase}-browser-checks.json").write_text(json.dumps(results,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(results,indent=2))


if __name__ == "__main__":
    temporary = Path(".cache/browser-temp").resolve()
    temporary.mkdir(parents=True,exist_ok=True)
    os.environ["TEMP"] = os.environ["TMP"] = str(temporary)
    main()
