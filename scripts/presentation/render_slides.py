"""slides.html → slides.pdf ＋ 每頁 PNG（影片用）。"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

html = Path(sys.argv[1]).resolve()
out = html.parent
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    page = b.new_page(viewport={"width": 1920, "height": 1080})
    page.goto(html.as_uri())
    page.wait_for_load_state("networkidle")
    page.pdf(path=str(out / "slides.pdf"), width="1920px", height="1080px", print_background=True)
    (out / "slide_png").mkdir(exist_ok=True)
    sections = page.query_selector_all("section")
    for i, s in enumerate(sections, 1):
        s.screenshot(path=str(out / "slide_png" / f"slide_{i:02d}.png"))
    print(len(sections), "slides")
    b.close()
