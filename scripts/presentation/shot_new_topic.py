"""截「輸入新主題 → LLM 產生分鏡」的畫面；失敗時也截下錯誤訊息。"""
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(sys.argv[1])
topic = sys.argv[2]
name = sys.argv[3]
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    page = b.new_page(viewport={"width": 1600, "height": 900})
    page.goto("http://127.0.0.1:7860/")
    page.wait_for_selector("text=載入範例")
    page.get_by_label("故事主題").fill(topic)
    page.get_by_role("button", name="產生分鏡（呼叫 LLM）").click()
    try:
        page.wait_for_function("document.querySelectorAll('table tr').length > 3", timeout=120000)
        print("ok")
    except Exception:
        print("failed")
    time.sleep(3)
    page.screenshot(path=str(OUT / name), full_page=True)
    b.close()
