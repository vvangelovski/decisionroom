"""Optional browser checks. Start the local studio in another terminal."""

import json
import os

from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    page = browser.new_page(viewport={"width": 1390, "height": 950})
    page.set_default_timeout(4000)
    page.goto("http://127.0.0.1:8813/")
    assert page.locator("nav img").evaluate("img => img.naturalWidth") == 100
    page.wait_for_selector("#output b")
    page.get_by_label("urgent").select_option("false")
    page.get_by_label("asset").select_option("pump")
    page.get_by_label("cost").fill("750.00")
    page.get_by_label("inspection").fill("2026-01-01")
    page.locator("#run").click()
    page.wait_for_selector("#output b")
    assert page.locator("#output b").inner_text() == "quality"
    page.locator("#checkpoint").click()
    page.get_by_text("Saved v3").wait_for()
    page.locator("article").nth(2).get_by_text("Edit").click()
    page.get_by_label("Conditions", exact=True).fill('[["cost",">=","750.01"]]')
    page.locator("#apply").click()
    page.get_by_text("14 of 162 sample decisions changed").wait_for()
    assert page.locator("#output b").inner_text() == "manager"
    page.locator("#compare").click()
    page.get_by_text("Saved · Threshold", exact=False).wait_for()
    assert "Standard" in page.locator("#trace").inner_text()
    page.screenshot(path="studio.png", full_page=True)
    page.get_by_text("Find the smallest change").click()
    page.locator("#target").fill("quality")
    page.locator("#locked").fill("inspection")
    page.locator("#find").click()
    page.locator("#alternative").filter(has_text="750.01").wait_for()
    page.locator("#sheetOpen").click()
    cell = page.get_by_label("cost row 3", exact=True)
    cell.click()
    page.get_by_label("cost row 4", exact=True).click(modifiers=["Shift"])
    assert page.locator(".picked").count() == 2
    page.keyboard.press("Control+d")
    assert page.get_by_label("cost row 4", exact=True).input_value() == cell.input_value()
    page.locator("#undo").click()
    page.locator("#redo").click()
    page.locator("#undo").click()
    cell.fill(">= 750.00")
    cell.press("Enter")
    page.locator("#sheet").screenshot(path="grid.png")
    cell.evaluate(
        """el=>{let clip=new DataTransfer();clip.setData('text/plain','>= 750.00\\t');el.dispatchEvent(new ClipboardEvent('paste',{clipboardData:clip,bubbles:true,cancelable:true}))}"""
    )
    assert cell.input_value() == ">= 750.00"
    page.locator("#commit").click()
    page.get_by_text("0 of 162 sample decisions changed", exact=True).wait_for()
    page.locator("#sheetOpen").click()
    cell.fill(">= 750.01")
    page.locator("#commit").click()
    page.get_by_text("14 of 162 sample decisions changed").wait_for()
    with page.expect_download() as download:
        page.locator("#save").click()
    assert json.loads(download.value.path().read_text())["version"] == 4
    page.locator("#sheetOpen").click()
    page.get_by_label("cost row 3", exact=True).focus()
    page.locator("#formula").fill(">= 33.00")
    assert page.get_by_label("cost row 3", exact=True).input_value() == ">= 33.00"
    with page.expect_download() as tsv:
        page.locator("#tsv").click()
    assert ">= 33.00" in tsv.value.path().read_text()
    page.get_by_label("Rule row 1", exact=True).evaluate(
        """el=>{let clip=new DataTransfer();clip.setData('text/plain',Array.from({length:40},(_,i)=>'Item'+i).join('\\n'));el.dispatchEvent(new ClipboardEvent('paste',{clipboardData:clip,bubbles:true,cancelable:true}))}"""
    )
    page.locator("#next").click()
    assert page.get_by_label("Rule row 33", exact=True).input_value() == "Item32"
    page.locator("#prev").click()
    page.locator("#undo").click()
    assert page.locator("#next").is_disabled()
    page.locator("#discard").click()
    page.once("dialog", lambda dialog: dialog.accept())
    page.locator("#restore").click()
    page.get_by_text("maintenance · v3").wait_for()
    page.locator("#forget").click()
    page.locator("#domain").select_option("procurement")
    page.get_by_text("procurement · v3").wait_for()
    page.locator("#mode").select_option("unique")
    page.locator("#output.bad").wait_for()
    assert "overlap" in page.locator("#output").inner_text()
    assert page.locator("article.conflict").count() >= 2
    page.locator("#mode").select_option("count")
    page.wait_for_selector("#output b")
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= 390")
    browser.close()
    print("Both domains passed browser checks")
