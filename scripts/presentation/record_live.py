"""錄 Colab 上的 Gradio 現場操作。視窗打開後由使用者自己登入；偵測到介面後自動操作。

用法：python record_live.py <URL> <輸出資料夾> <主題>
事件時間（相對於錄影開始，秒）寫到 <輸出資料夾>/events.json，剪片時用。
"""
import json
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

URL, OUT, TOPIC = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
OUT.mkdir(parents=True, exist_ok=True)
T0 = time.time()
events = []


def mark(name):
    t = round(time.time() - T0, 1)
    events.append({"t": t, "event": name})
    (OUT / "events.json").write_text(json.dumps(events, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[{t:7.1f}s] {name}", flush=True)


def wait_until(page, js, timeout, every=1.0):
    end = time.time() + timeout
    while time.time() < end:
        try:
            if page.evaluate(js):
                return True
        except Exception:
            pass
        time.sleep(every)
    return False


def run_and_wait(page, button, timeout):
    """按下按鈕 → 等 Gradio 的 processing 出現再消失；回傳是否在時限內完成。"""
    button.click()
    wait_until(page, "() => document.body.innerText.includes('processing')", 15, every=0.3)
    return wait_until(page, "() => !document.body.innerText.includes('processing')", timeout, every=1)


def smooth_scroll(page, dy, steps=12):
    for _ in range(steps):
        page.mouse.wheel(0, dy / steps)
        time.sleep(0.05)


IMG_SRCS = """() => [...document.querySelectorAll('img')].filter(i => i.naturalWidth >= 256 && i.getBoundingClientRect().width > 60).map(i => i.src)"""
ERROR = """() => [...document.querySelectorAll('.toast-body, .toast-wrap, [data-testid="toast-body"]')].map(e => e.innerText).join(' ')"""

with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=False, args=["--window-size=1640,1000"])
    ctx = b.new_context(viewport={"width": 1600, "height": 900}, record_video_dir=str(OUT / "video"),
                        record_video_size={"width": 1600, "height": 900})  # 不存登入 cookie：每次由使用者自己登入
    page = ctx.new_page()
    T0 = time.time()
    page.goto(URL, timeout=120000)
    mark("opened (waiting for user login)")
    if not wait_until(page, "() => document.body.innerText.includes('載入範例')", 900):
        mark("login timeout")
        sys.exit(1)
    time.sleep(3)
    mark("app ready")

    # 1. 輸入主題 → 產生分鏡（呼叫 LLM）
    page.get_by_label("故事主題").click()
    page.get_by_label("故事主題").press_sequentially(TOPIC, delay=90)
    time.sleep(1)
    mark("click storyboard")
    run_and_wait(page, page.get_by_role("button", name="產生分鏡（呼叫 LLM）"), 240)
    if not wait_until(page, "() => document.body.innerText.includes('《')", 5):
        mark(f"storyboard failed: {page.evaluate(ERROR)[:200]}")
        sys.exit(2)
    mark("storyboard ready")
    time.sleep(6)
    smooth_scroll(page, 450)
    time.sleep(5)

    # 2. 生圖：參考圖 + 6 格，逐格出現
    before = set(page.evaluate(IMG_SRCS))
    page.get_by_role("button", name="生圖", exact=True).click()
    mark("click render")
    # 逐格串流時 processing 提示在第一格出現後就消失，改數縮圖：6 格都出現才算完成
    THUMBS = "() => document.querySelectorAll('button.thumbnail-item').length"
    seen, end = 0, time.time() + 900
    while time.time() < end:
        n = page.evaluate(THUMBS)
        if n > seen:
            seen = n
            mark(f"panels visible: {n}")
        if n >= 6:
            break
        if "錯誤" in page.evaluate("() => document.body.innerText") or page.evaluate(ERROR):
            mark(f"render error: {page.evaluate(ERROR)[:300]}")
            sys.exit(3)
        time.sleep(2)
    time.sleep(3)
    mark(f"render done ({page.evaluate(THUMBS)} panels)")
    time.sleep(4)
    page.get_by_role("button", name="生圖", exact=True).scroll_into_view_if_needed()
    time.sleep(5)

    # 3. 重生第 3 格
    smooth_scroll(page, 500)
    time.sleep(2)
    dd = page.get_by_label("要重生的格")
    dd.click()
    time.sleep(1)
    page.get_by_role("option", name="3", exact=True).click()
    time.sleep(1.5)
    srcs = set(page.evaluate(IMG_SRCS))
    mark("click regen 3")
    run_and_wait(page, page.get_by_role("button", name="重生這一格"), 300)
    mark("regen done")
    time.sleep(5)

    # 4. 排版成繪本
    mark("click book")
    run_and_wait(page, page.get_by_role("button", name="排版成繪本"), 180)
    mark("book ready")
    time.sleep(3)
    page.get_by_role("button", name="排版成繪本").scroll_into_view_if_needed()
    time.sleep(2)
    smooth_scroll(page, 600, steps=30)
    time.sleep(6)
    smooth_scroll(page, 600, steps=30)
    time.sleep(6)
    page.screenshot(path=str(OUT / "final.png"), full_page=True)
    mark("end")
    ctx.close()
    b.close()
print("done")
