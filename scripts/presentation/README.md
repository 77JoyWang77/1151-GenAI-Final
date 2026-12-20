# 簡報與 demo 影片的製作腳本

產出都在 `outputs/presentation/`（不納入版本控制）。在該資料夾執行，路徑以它為準。

| 腳本 | 用途 |
|---|---|
| `render_slides.py` | `slides.html` → `slides.pdf` ＋ 每頁 PNG（`slide_png/`，影片用）。需要 Playwright |
| `make_video.py` | 旁白 JSON → TTS → 每段畫面（投影片 PNG 或錄影片段）→ 串接 → 燒字幕。用法見下 |
| `tts_winrt.ps1` | Windows 內建語音（Yating 等）合成，`make_video.py` 呼叫 |
| `record_live.py` | 錄 Colab 上 Gradio 的現場操作；視窗打開後由使用者自己登入，偵測到介面後自動操作 |
| `record_demo.py` | 錄本機示範模式（DemoRenderer）的操作 |
| `shot_new_topic.py` | 截「新主題 → 產生分鏡」的畫面 |
| `colab_shots.py` | 未登入打開 `runs/` 的 notebook，截含輸出的 cell |

```
cd outputs/presentation
python ../../scripts/presentation/render_slides.py slides.html
# 第二個參數：Edge 神經語音寫成「聲音@語速」，Windows 語音寫成速率數字（如 0.95）
python ../../scripts/presentation/make_video.py . "zh-TW-HsiaoChenNeural@-12%" narration_v4.json demo_v4.mp4
```

- Edge 語音需要 `pip install edge-tts`，旁白文字會送到微軟的服務；逐句快取在 `video_build/edge_cache/`。
- 影片版面：畫面縮放到 1600×900，上方留 60 px（避開 YouTube 標題列）、下方 120 px 字幕帶。
- 旁白 JSON 每段 `visual` 可為投影片 PNG，或 `"live"`（`video` 指定錄影檔、`clips` 為 `[開始, 結束, 相對速度]`）。
