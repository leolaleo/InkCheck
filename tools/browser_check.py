"""Optional local smoke test with Playwright and Chromium."""

import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
os.chdir(root)
Path("runs").mkdir(exist_ok=True)
p = subprocess.Popen(
    [sys.executable, "-m", "inkcheck"],
    cwd=root,
    env={**os.environ, "INKCHECK_NO_BROWSER": "1", "INKCHECK_PORT": "8711"},
)
url = "http://127.0.0.1:8711/"
try:
    for _ in range(90):
        if p.poll() is not None:
            raise RuntimeError("Server process exited")
        try:
            status = urlopen(url + "health").read()
            print(status)
            break
        except Exception:
            time.sleep(0.25)
    else:
        raise ValueError("unable to start")
    with sync_playwright() as driver:
        browser = driver.chromium.launch(
            executable_path=os.environ.get("CHROMIUM_PATH"),
            headless=True,
            args=["--disable-dev-shm-usage"],
        )
        page = browser.new_page(viewport={"width": 1400, "height": 910})
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.on("console", lambda msg: print(msg.text[:140]) if msg.type == "error" else None)
        page.set_default_timeout(40000)
        page.goto(url)
        page.wait_for_selector("#edit")
        page.wait_for_function('document.querySelector("#crop").naturalWidth>0')
        page.screenshot(path="runs/desktop.png", full_page=True)
        print(page.locator("#edit").input_value())
        page.locator(".option").nth(1).click()
        assert "903" in page.locator("#edit").input_value()
        page.keyboard.press("Control+Enter")
        page.reload()
        page.wait_for_selector("#edit")
        assert "903" in page.locator("#edit").input_value()
        page.select_option("#sort", "score")
        page.fill("#edit", "=1+2")
        page.click("#accept")
        page.click("#export")
        for fmt in ("csv", "txt", "json"):
            with page.expect_download() as event:
                page.click("#" + fmt)
            event.value.save_as("runs/test." + fmt)
        assert "'=1+2" in Path("runs/test.csv").read_text(encoding="utf8")
        assert "903" in Path("runs/test.txt").read_text(encoding="utf8")
        page.keyboard.press("Escape")
        page.select_option("#sample", "number")
        page.wait_for_selector('#which:text("Number 01")')
        page.set_viewport_size({"width": 390, "height": 844})
        page.screenshot(path="runs/mobile.png", full_page=True)
        assert page.evaluate("document.documentElement.scrollWidth <= 390")
        page.set_viewport_size({"width": 1400, "height": 910})
        page.click("#open")
        page.set_input_files("#file", "samples/galveston/131_01_number.png")
        page.select_option("#mode", "number")
        page.click("#run")
        page.wait_for_selector('#location:text("Page 1")')
        print("Custom", page.locator("#edit").input_value())
        page.click("#open")
        page.set_input_files("#file", "samples/one-column.png")
        page.select_option("#mode", "column")
        page.click("#run")
        page.wait_for_selector('#which:text("Line 01")')
        print("column", page.locator("#list button").count())
        assert page.locator("#list button").count() == 4
        page.click("#open")
        page.select_option("#mode", "line")
        bounds = page.locator("#canvas").bounding_box()
        page.mouse.move(bounds["x"] + 1, bounds["y"] + 1)
        page.mouse.down()
        page.mouse.move(
            bounds["x"] + bounds["width"] * 0.76, bounds["y"] + bounds["height"] * 0.245, steps=8
        )
        page.mouse.up()
        page.click("#run")
        page.wait_for_selector("#upload", state="hidden")
        assert page.locator("#list button").count() == 1
        assert "Hanson" in page.locator("#edit").input_value()
        print("errors", errs)
        assert not errs
        browser.close()
finally:
    p.terminate()
    p.wait(timeout=10)
