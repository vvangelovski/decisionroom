"""Check offline navigation, topic filtering, code blocks and narrow-screen layout."""

import os
from pathlib import Path

from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page.set_default_timeout(3500)
    page.goto(Path("decisionroom-handbook.html").resolve().as_uri())
    assert page.locator("aside img").evaluate("img => img.naturalWidth") == 100
    assert page.locator("pre code.language-python").count() == 38
    assert page.locator("article").count() == 11
    page.get_by_label("Search").fill("nearest")
    assert page.locator("section:visible").count() >= 1
    page.locator('nav a[href="#page2"]').click()
    assert page.url.endswith("#page2")
    assert page.locator("#search").input_value() == ""
    assert not page.locator('a[href$=".md"]:not([href^="https://"])').count()
    page.set_viewport_size({"width": 390, "height": 870})
    assert page.evaluate("document.documentElement.scrollWidth <= 390")
    browser.close()
    print("Handbook checks passed")
