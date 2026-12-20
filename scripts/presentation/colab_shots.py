"""在 Colab（未登入）打開 runs/ 的已執行 notebook，截下較高（多半含圖片輸出）的 cell。"""
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
NOTEBOOKS = sys.argv[2:]
BASE = "https://colab.research.google.com/github/77JoyWang77/1151-GenAI-Final/blob/main/runs/"

with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    pg = b.new_page(viewport={"width": 1600, "height": 1000})
    for nb in NOTEBOOKS:
        pg.goto(BASE + nb, timeout=120000)
        time.sleep(12)
        pg.screenshot(path=str(OUT / f"{nb[:-6]}_top.png"))  # 含 Colab 介面（標題列、執行階段 T4）
        cells = pg.query_selector_all(".cell")
        for i, c in enumerate(cells):
            h = c.bounding_box()["height"] if c.bounding_box() else 0
            if h < 500:
                continue
            c.scroll_into_view_if_needed()
            time.sleep(4)  # 等輸出（含圖片）載入
            c.screenshot(path=str(OUT / f"{nb[:-6]}_cell{i:02d}.png"))
            print(nb, i, int(h))
    b.close()
