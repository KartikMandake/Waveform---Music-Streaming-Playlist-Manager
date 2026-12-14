"""Capture real Phase 1 browser artifacts (requires Playwright and Chrome)."""
import argparse
import json
import os
from pathlib import Path

from playwright.sync_api import sync_playwright


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:4173")
    parser.add_argument("--expect-ready", action="store_true")
    args = parser.parse_args()
    output = Path("docs/artifacts")
    observations = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            for label, width, height in (("desktop", 1440, 1100), ("mobile", 390, 844)):
                page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(args.url, wait_until="networkidle")
                page.get_by_role("heading", name="Your local runtime").wait_for()
                if args.expect_ready:
                    page.get_by_text("All services are ready", exact=True).wait_for(timeout=20000)
                else:
                    page.wait_for_function("!document.body.innerText.includes('Checking the local services')", timeout=20000)
                overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
                assert not overflow, f"Horizontal overflow at {width}px"
                assert not errors, errors
                status = page.get_by_role("status").inner_text()
                page.screenshot(path=str(output / f"phase-1-{label}.png"), full_page=True)
                observations.append({"viewport": label, "width": width, "height": height, "status_text": status, "page_errors": errors, "horizontal_overflow": overflow})
                page.close()
        finally:
            browser.close()
    (output / "phase-1-browser-checks.json").write_text(json.dumps({"url": args.url, "checks": observations}, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(observations, indent=2))


if __name__ == "__main__":
    # Keep temporary browser profile writes on the workspace drive.
    temporary = Path(".cache/browser-temp").resolve()
    temporary.mkdir(parents=True, exist_ok=True)
    os.environ["TEMP"] = str(temporary)
    os.environ["TMP"] = str(temporary)
    main()
