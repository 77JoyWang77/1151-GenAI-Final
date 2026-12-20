"""錄 Gradio 示範操作：載入範例 → 生圖 → 排版；另外截新主題產生分鏡的畫面。"""
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
URL = "http://127.0.0.1:7860/"


def pause(s):
    time.sleep(s)


with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    ctx = b.new_context(viewport={"width": 1600, "height": 900}, device_scale_factor=1,
                        record_video_dir=str(OUT / "video"), record_video_size={"width": 1600, "height": 900})
    page = ctx.new_page()
    page.goto(URL)
    page.wait_for_selector("text=載入範例")
    pause(2)
    # 範例故事 1
    page.get_by_label("或載入範例故事（不需呼叫 API）").click()
    pause(1)
    page.get_by_role("option").first.click()
    pause(1)
    page.get_by_role("button", name="載入範例").click()
    page.wait_for_selector("table")
    pause(3)
    page.screenshot(path=str(OUT / "app_01_storyboard.png"), full_page=True)
    page.mouse.wheel(0, 500)
    pause(2)
    page.get_by_role("button", name="生圖", exact=True).click()
    page.wait_for_selector("[data-testid='gallery'] img, .gallery img, button.thumbnail-item", timeout=120000)
    pause(4)
    page.get_by_role("button", name="生圖", exact=True).scroll_into_view_if_needed()
    pause(2)
    page.screenshot(path=str(OUT / "app_02_panels.png"), full_page=True)
    page.mouse.wheel(0, 600)
    pause(2)
    page.get_by_role("button", name="排版成繪本").click()
    pause(15)
    page.get_by_role("button", name="排版成繪本").scroll_into_view_if_needed()
    page.mouse.wheel(0, 300)
    pause(4)
    page.screenshot(path=str(OUT / "app_03_book.png"), full_page=True)
    pause(2)
    # 新主題：呼叫 LLM 產生分鏡（有快取）
    page.mouse.wheel(0, -5000)
    pause(2)
    page.get_by_label("故事主題").fill("小女孩在雨天找到一隻迷路的小貓")
    pause(1)
    page.get_by_role("button", name="產生分鏡（呼叫 LLM）").click()
    page.wait_for_function("document.body.innerText.includes('小貓') && document.querySelectorAll('table tr').length > 3",
                           timeout=180000)
    pause(5)
    page.screenshot(path=str(OUT / "app_04_new_topic.png"), full_page=True)
    pause(2)
    ctx.close()
    b.close()
print("done")
