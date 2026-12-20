"""發表／影片用的圖（1920×1080）：問題對照、方案比較、reflection 前後、人評結果。

用法：python scripts/make_figures.py
讀 G: 上的 Colab 結果與 data/human_eval/ratings.csv，輸出到 outputs/figures/。
"""
import sys
from collections import defaultdict
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")  # Windows 終端機預設 cp950，印不出部分符號
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from PIL import Image  # noqa: E402

from comic_agent import human_eval as he  # noqa: E402
from comic_agent import render  # noqa: E402

RENDER = Path("G:/我的雲端硬碟/02 課程/1151-AI-Final/outputs/render")
OUT = ROOT / "outputs" / "figures"
FONT = "C:/Windows/Fonts/msjh.ttc"  # 微軟正黑體
font_manager.fontManager.addfont(FONT)
plt.rcParams["font.family"] = font_manager.FontProperties(fname=FONT).get_name()

INK, INK2, SURFACE, BLUE, GRID = "#191919", "#666666", "#ffffff", "#257de0", "#e6e6e6"
W, H, DPI = 19.2, 10.8, 100  # 1920×1080


def panel(scheme, story, idx):
    return Image.open(RENDER / scheme / f"story_{story}" / f"panel_{idx:02d}.png").convert("RGB")


def strip_figure(rows, title, out, subtitle=None):
    """rows: [(列標題, scheme, story)]，每列 6 格。"""
    fig = plt.figure(figsize=(W, H), dpi=DPI, facecolor=SURFACE)
    fig.text(0.04, 0.93, title, fontsize=34, color=INK, weight="bold")
    if subtitle:
        fig.text(0.04, 0.885, subtitle, fontsize=20, color=INK2)
    top, bottom, left = 0.84, 0.04, 0.17
    n = len(rows)
    row_h = (top - bottom) / n
    for r, (label, scheme, story) in enumerate(rows):
        y0 = top - (r + 1) * row_h
        fig.text(0.04, y0 + row_h / 2, label, fontsize=22, color=INK, va="center", linespacing=1.4)
        size = min(row_h * 0.94 * H / W, (1 - left - 0.02) / 6 * 0.96)
        for c in range(6):
            ax = fig.add_axes([left + c * (1 - left - 0.02) / 6, y0 + (row_h - size * W / H) / 2, size, size * W / H])
            ax.imshow(panel(scheme, story, c + 1))
            ax.axis("off")
    fig.savefig(out, facecolor=SURFACE)
    plt.close(fig)
    print(f"[OK] {out}")


def grid_figure(scheme, story, title, out, subtitle=None, cols=3):
    """單一方案的 6 格排成 2×3 大圖，填滿標題下方的空間。"""
    fig = plt.figure(figsize=(W, H), dpi=DPI, facecolor=SURFACE)
    fig.text(0.04, 0.93, title, fontsize=34, color=INK, weight="bold")
    if subtitle:
        fig.text(0.04, 0.885, subtitle, fontsize=20, color=INK2)
    rows, gap_px, cap_px = 2, 24, 40
    top_px, bottom_px = 0.15 * H * DPI, 0.03 * H * DPI  # 標題區、下緣留白（px）
    size_px = (H * DPI - top_px - bottom_px - rows * cap_px - (rows - 1) * gap_px) / rows
    x0_px = (W * DPI - cols * size_px - (cols - 1) * gap_px) / 2
    for k in range(rows * cols):
        r, c = divmod(k, cols)
        x = x0_px + c * (size_px + gap_px)
        y = H * DPI - top_px - (r + 1) * (size_px + cap_px) - r * gap_px + cap_px  # 圖的下緣（由下往上算）
        ax = fig.add_axes([x / (W * DPI), y / (H * DPI), size_px / (W * DPI), size_px / (H * DPI)])
        ax.imshow(panel(scheme, story, k + 1))
        ax.axis("off")
        fig.text((x + size_px / 2) / (W * DPI), (y - 8) / (H * DPI), f"第 {k + 1} 格", fontsize=18, color=INK2,
                 ha="center", va="top")
    fig.savefig(out, facecolor=SURFACE)
    plt.close(fig)
    print(f"[OK] {out}")


def reflect_figure(cases, out):
    """cases: [(故事, 格, 劇情描述, GPT 指出的缺漏, 人評前, 人評後)]"""
    fig = plt.figure(figsize=(W, H), dpi=DPI, facecolor=SURFACE)
    fig.text(0.04, 0.93, "Reflection：GPT 看圖指出缺漏 → 改 prompt 重生", fontsize=34, color=INK, weight="bold")
    fig.text(0.04, 0.885, "15 格重生中，人評看得出明顯變好的例子（人評劇情符合 1–5 分）", fontsize=20, color=INK2)
    img_w, pair_gap, case_gap = 0.19, 0.04, 0.08  # 圖寬（figure 比例）、前後兩張間距（放箭頭）、兩組間距
    img_h = img_w * W / H
    group_w = 2 * img_w + pair_gap
    x_start = (1 - (2 * group_w + case_gap)) / 2
    img_y = 0.405 - img_h / 2  # 圖＋上方兩行文字＋下方圖說，整組在標題下方（0–0.86）置中
    for k, (story, idx, text, missing, before, after) in enumerate(cases):
        x0 = x_start + k * (group_w + case_gap)
        fig.text(x0, img_y + img_h + 0.075, f"故事 {story} 第 {idx} 格：{text}", fontsize=20, color=INK, weight="bold")
        fig.text(x0, img_y + img_h + 0.03, f"GPT 指出缺少「{missing}」→ 改 prompt 重生", fontsize=19, color=INK2)
        for j, (scheme, label, score) in enumerate([("B_s0.3", "重生前", before), ("B_s0.3_R", "重生後", after)]):
            x = x0 + j * (img_w + pair_gap)
            ax = fig.add_axes([x, img_y, img_w, img_h])
            ax.imshow(panel(scheme, story, idx))
            ax.axis("off")
            fig.text(x + img_w / 2, img_y - 0.045, f"{label}　人評 {score} 分", fontsize=20,
                     color=INK if j else INK2, weight="bold" if j else "normal", ha="center")
        fig.text(x0 + img_w + pair_gap / 2, img_y + img_h / 2, "→", fontsize=40, color=INK2, ha="center", va="center")
    fig.savefig(out, facecolor=SURFACE)
    plt.close(fig)
    print(f"[OK] {out}")


def results_figure(out):
    """各方案人評（固定 8 個位置）：角色一致 vs 劇情符合，看取捨。"""
    boards = render.load_frozen_storyboards(ROOT / "data" / "storyboards")
    fixed = set(he.sample_positions(boards))
    agg = defaultdict(lambda: [[], []])
    for r in he.load_ratings(ROOT / "data" / "human_eval" / "ratings.csv"):
        if (r["story"], r["panel"]) in fixed:
            agg[r["scheme"]][0].append(r["identity"])
            agg[r["scheme"]][1].append(r["plot"])
    mean = {s: (sum(a) / len(a), sum(b) / len(b)) for s, (a, b) in agg.items()}
    labels = {"A": "A：只用 prompt", "B_s0.3_v1": "B：IP-Adapter\n（首輪參考圖）",
              "B_s0.3": "B：IP-Adapter\n（第二輪參考圖）", "B_s0.3_R": "B + Reflection"}
    offsets = {"A": (-18, 0), "B_s0.3_v1": (-18, 0), "B_s0.3": (18, 28), "B_s0.3_R": (18, -34)}
    align = {"A": "right", "B_s0.3_v1": "right"}

    fig, ax = plt.subplots(figsize=(W, H), dpi=DPI, facecolor=SURFACE)
    fig.subplots_adjust(left=0.1, right=0.95, top=0.8, bottom=0.12)
    fig.text(0.04, 0.93, "人評：角色一致與劇情符合的取捨", fontsize=34, color=INK, weight="bold")
    fig.text(0.04, 0.885, "盲測、每方案同樣 8 格、1–5 分；越往右上越好", fontsize=20, color=INK2)
    # 參考圖改版的路徑
    order = ["B_s0.3_v1", "B_s0.3", "B_s0.3_R"]
    for a, b in zip(order, order[1:]):
        ax.annotate("", xy=mean[b], xytext=mean[a],
                    arrowprops={"arrowstyle": "-|>", "color": INK2, "lw": 2, "shrinkA": 14, "shrinkB": 14})
    for s, (x, y) in mean.items():
        ax.scatter([x], [y], s=260, color=BLUE, edgecolors=SURFACE, linewidths=2, zorder=3)
        dx, dy = offsets.get(s, (14, 0))
        ax.annotate(f"{labels.get(s, s)}\n一致 {x:.2f}／劇情 {y:.2f}", (x, y), xytext=(dx, dy),
                    textcoords="offset points", fontsize=19, color=INK, va="center", ha=align.get(s, "left"))
    ax.set_xlim(1.5, 5)
    ax.set_ylim(1, 4)
    ax.set_xlabel("角色一致（人評）", fontsize=20, color=INK)
    ax.set_ylabel("劇情符合（人評）", fontsize=20, color=INK)
    ax.tick_params(labelsize=16, colors=INK2)
    ax.grid(color=GRID, lw=1)
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)
    for side in ["left", "bottom"]:
        ax.spines[side].set_color(INK2)
    fig.savefig(out, facecolor=SURFACE)
    plt.close(fig)
    print(f"[OK] {out}")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    grid_figure("A", 3, "問題：同一個角色，每一格都長得不一樣", OUT / "01_problem.png",
                "只用 prompt（方案 A）｜故事 3《雨天裡的溫暖小幫手》：雨衣、雨傘的顏色每格都在變")
    strip_figure([("A：只用 prompt", "A", 1), ("B：首輪參考圖", "B_s0.3_v1", 1), ("B：第二輪參考圖", "B_s0.3", 1)],
                 "方案比較：IP-Adapter 讓角色一致，但參考圖會被照抄", OUT / "02_schemes.png",
                 "故事 1《小女孩第一次去海邊》；首輪參考圖是正面半身 → 每格都正面看鏡頭")
    reflect_figure([(3, 1, "小傑撐著藍色雨傘走在雨中", "藍色雨傘", 2, 5),
                    (1, 6, "莉莉牽著媽媽的手離開海邊", "莉莉牽著媽媽的手", 1, 4)], OUT / "03_reflection.png")
    results_figure(OUT / "04_results.png")
    # 各 scale 的參考圖記錄在每格 json 的 ref_image：0.2–0.4 為 refs/6，0.5、0.7 為較早的 refs/1
    strip_figure([("scale 0.2", "B_s0.2", 3), ("scale 0.3", "B_s0.3", 3), ("scale 0.4", "B_s0.4", 3),
                  ("scale 0.5\n（參考圖 #1）", "B_s0.5", 3), ("scale 0.7\n（參考圖 #1）", "B_s0.7", 3)],
                 "IP-Adapter scale 掃描：越高越一致，也越照抄參考圖", OUT / "05_scale.png",
                 "故事 3；0.2–0.4 用參考圖 #6，0.5、0.7 用參考圖 #1。0.5 起姿勢與背景被照抄，0.7 六格幾乎同一張 → 選 0.3")


if __name__ == "__main__":
    main()
