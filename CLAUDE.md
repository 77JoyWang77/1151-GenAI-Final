# CLAUDE.md

生成式 AI 課程期末專案：**繪本生成 Agent**。完整企畫書見 `docs/proposal.md`（目標、架構、評估、時程都以它為準）。

## 一句話

使用者輸入故事主題 → LLM 產生分鏡 → Diffusion 逐格生圖 → 角色一致性（IP-Adapter / LoRA）→ CLIP + GPT 品質檢查、不合格重生 → 排版輸出。

## 執行環境（重要）

- 本機：Windows 筆電，**只有 Intel Iris Xe 內顯，沒有 NVIDIA GPU**，不能跑 diffusion。
- 本機只做：分鏡 Agent、LLM 呼叫、純 Python 邏輯、單元測試。
- Colab（免費 T4）做：SDXL / SD 1.5 生圖、IP-Adapter、LoRA 訓練、CLIP / DINOv2 評估、Gradio（`share=True`）。
- Colab 程式寫成 `notebooks/*.ipynb`；需要 GPU 的程式不要寫成假設本機能跑的形式。
- 專案資料夾在 OneDrive，Colab 讀不到；Colab 透過 GitHub `git clone` 取得 `src/comic_agent`。
- Colab 上的模型快取、LoRA 權重、生成結果存 Google Drive，以便斷線後續跑。

## 技術選型

- LLM：OpenAI API，模型由 `.env` 的 `OPENAI_MODEL` 控制（預設 `gpt-4.1-mini`）。預算約 5 美金，避免不必要的呼叫。
- 結構化輸出：`client.responses.parse(..., text_format=PydanticModel)`。
- 所有 LLM 呼叫經過 `src/comic_agent/llm.py` 的 `structured_call()`，自帶磁碟快取 `.cache/llm/`；可附圖（`images=`）、可設 temperature。
- Reflection 評審用 `gpt-4.1`（mini 會漏看明顯物件）；分鏡仍用 `.env` 的 `OPENAI_MODEL`。累計 API 花費約 1.30 美金（2026-12-20）。
- 圖像：HuggingFace `diffusers`、`peft`（LoRA）、`open_clip`。

## 專案結構

```
src/comic_agent/
  schema.py       Character / Dialogue / Panel / Storyboard（pydantic）
  llm.py          OpenAI 結構化輸出 + 磁碟快取
  storyboard.py   generate_storyboard / validate_storyboard / build_sd_prompt
  app.py          Gradio 介面（主題／範例 → 分鏡與台詞表 → 生圖 → 單格重生 → 排版下載）；renderer 可抽換
  app_logic.py    介面背後的邏輯（不 import gradio）：台詞表 ↔ 分鏡、DemoRenderer（本機無 GPU：讀 Drive 圖或占位圖）、組書
  human_eval.py   人工抽查：固定抽 8 個位置（各方案相同）或兩方案圖不同的位置、盲測順序、存檔續評、Cohen's kappa、Spearman
  evaluate.py     評估指標（CPU）：分 pass 一次載入一個模型、磁碟快取；含 SAM 去背的角色一致性
  layout.py       排版（Pillow）：台詞 → 對話框（尾巴指向說話者頭部、避開臉）、旁白 → 圖下方旁白區、封面、PDF
  reflect.py      Reflection：GPT（gpt-4.1）看圖回報事實，decide() 依規則決定 pass／revise_prompt／reseed；reflection_loop() 為不含模型的重生流程
  render.py       生圖設定 GenConfig、seed 規則、凍結分鏡 → 生圖工作、參考圖候選、輸出路徑與紀錄（不 import torch）
notebooks/
  01_sdxl_baseline.ipynb  Colab：方案 A（prompt only）SDXL 逐格生圖，結果存 Drive、可續跑
  02_ip_adapter.ipynb     Colab：方案 B，主角參考圖候選 → 人工挑選 → IP-Adapter scale 掃描 → 30 格
  03_reflect_regen.ipynb  Colab：reflection loop，GPT 檢查 → 改 prompt／換 seed 重生（每格最多 3 次）→ 輸出 <方案>_R；需 Secrets 的 OPENAI_API_KEY
  04_app.ipynb            Colab：Gradio 現場生圖（SDXLRenderer：自動產生主角參考圖 → IP-Adapter 0.3 逐格生圖）；share 連結加隨機密碼登入；需 T4 與 OPENAI_API_KEY
scripts/
  run_storyboard.py   CLI：產生分鏡並存 outputs/storyboard.json
  test_offline.py     不呼叫 API 的測試
  run_rating.py       人工抽查評分介面（盲測；存 data/human_eval/ratings.csv，可續評）
  analyze_ratings.py  各方案人評平均、人 vs GPT 一致率與 kappa、人評 vs 指標等級相關
  run_app.py          啟動 Gradio（本機示範模式；--share 產生公開網址）
  detect_characters.py  偵測配角位置（Grounding DINO，CPU）→ .cache/eval/char_boxes.json，讓配角的對話框也有尾巴
  make_book.py        排版 CLI：讀 G: 上的圖 + 評估快取的主角框 → outputs/books/<scheme>/story_N/（PNG + PDF）
  run_reflect.py      Reflection CLI：逐格看圖檢查，輸出 outputs/reflect/reflect_<scheme>.csv
  run_eval.py         評估 CLI：直接讀 G: 上的 Colab 結果，輸出 outputs/eval/*.csv
  build_notebooks.py  產生所有 notebooks/*.ipynb 的唯一來源（共用 cell 只寫一次、含語法檢查）；改 notebook 請改這裡再重跑
  set_art_style.py    統一替換凍結分鏡的 art_style 並重建 sd_prompts（不呼叫 LLM）
  make_figures.py     發表用圖（問題對照、方案比較、reflection 前後、人評散佈圖、scale 掃描）→ outputs/figures/
  presentation/       簡報 PDF、demo 影片（TTS、剪接、字幕）、Gradio 錄影與 Colab 截圖的腳本
runs/                 Colab「儲存至 GitHub」存回的已執行 notebook（含輸出，供檢視結果；存回前確認輸出沒有密碼或金鑰）
docs/proposal.md      企畫書（主版本，線上版已停止更新）
docs/research_notes.md  相關研究調查、採用／不採用理由、待確認清單
data/human_eval/      人工抽查評分（ratings.csv，研究資料，納入版本控制）
data/storyboards/     凍結的 5 份實驗分鏡（納入版本控制，供 Colab 讀取；不要修改或重生）
```

## 設計原則

- **角色外觀只定義一次**：外觀寫在 `Character.appearance`；`Panel.image_prompt` 只寫場景與動作、以角色 id 指稱；最終 SD prompt 由 `build_sd_prompt()` 組合。不要讓 LLM 在每格重寫外觀。`appearance` 只放整個故事不會變的特徵（表情、道具、淋濕等狀態寫在 `image_prompt`）；組合時外觀放在場景前，避免被 CLIP 77 tokens 截斷。
- 台詞不交給 diffusion 生成（中文會亂碼），由 Pillow 後製；negative prompt 排除文字。
- 實驗要可重現：固定 seed、記錄 scheduler、步數、CFG scale。
- 評估數字要附解讀（比較、比例、代表的取捨），不要只列分數。

## 工作慣例

- 使用者偏好：**最小 diff、漸進式修改**，不要整檔重寫；錯誤直接承認。
- 溝通用繁體中文，技術名詞中英並列。
- 改完執行 `python scripts/test_offline.py` 確認沒壞。
- 程式自己印的訊息不要用 `✓` 等 cp950 編不出的符號（Windows 終端機會報 `UnicodeEncodeError`）；scripts 開頭保留 `sys.stdout.reconfigure(encoding="utf-8")` 處理 LLM 輸出。
- 不要提交 `.env`、`.cache/`、`outputs/`、`*.safetensors`。
- Colab 存回 GitHub 時，路徑開頭不能有空格（OneDrive 無法同步，需用 `git mv` 修正）；Colab Secrets 的 `GH_TOKEN` 只能放 GitHub token（repo 是 public，通常不需要）。

## 目前進度（2026-12-21 更新）

| 階段 | 狀態 |
|---|---|
| 1. 分鏡 Agent | **完成**：5 個實驗主題皆產出合法分鏡並凍結於 `data/storyboards/`。驗證涵蓋格數、未定義角色、每格最多 2 角色、SD prompt 粗估 ≤ 75 tokens；不合格自動重試兩次，重試時把驗證錯誤回饋給模型（另限制外觀 ≤ 15 英文詞）、只快取合格結果；新主題 3 個通過 2 個 |
| 2. Colab 跑通 SDXL 逐格生圖 | 流程已在 Colab 跑通（watercolor 版 30 格：同 seed 像素差 0、每格 25 秒、實際 tokens 最長 61、實際/粗估 1.09 → `MAX_CLIP_TOKENS=68`）。畫風比較後改用 gouache；**方案 A 已以 gouache 重跑完成**（Drive `render/A` 每格 json 記錄為 gouache） |
| 3. IP-Adapter、LoRA | IP-Adapter（方案 B）提前進行：`02_ip_adapter.ipynb` 已用第二輪參考圖重跑 30 格（scale 0.3；首輪備份 `B_s0.3_v1`）。LoRA 決定不做（時間不足），報告列為未來方向 |
| 4. Reflection loop | 看圖檢查完成（gpt-4.1，A／B 各 30 格，抽查動作判斷合理 94%）；重生 `03_reflect_regen.ipynb` 已在 Colab 對第二輪 B 跑完 → Drive `B_s0.3_R`（16/30 格最終 pass，14 格重生 3 次仍不合格） |
| 5. 排版、Gradio、一致性實驗 | 排版完成（`make_book.py`，A 與第二輪 B@0.3 各 5 本；首輪 B 的書移到 `outputs/books/B_s0.3_v1`）；一致性實驗 A vs B 完成；Gradio：本機示範模式（DemoRenderer）＋ Colab 現場生圖（`04_app`，已在 T4 上走完新主題 → 分鏡 → 6 格生圖 → 重生 → 排版 PDF） |
| 6. 繳交 | **完成（2026-12-21）**：簡報 PDF 22 頁＋ demo 影片 2:44（YouTube 不公開 <https://youtu.be/PaVpoSbAdQk>，曉臻語音，含 Colab 現場操作錄影）。簡報、影片、錄影素材在 `outputs/presentation/`（不納入版本控制）；投影片 HTML→PDF、影片合成、錄影的腳本在 `scripts/presentation/`（用法見該資料夾 README） |

已知待處理：

- SD prompt 長度用 `estimate_clip_tokens()` 粗估（凍結分鏡最長約 57），需在 Colab 用 CLIP tokenizer 實測；若實際超過 77，調整 `MAX_CLIP_TOKENS` 或改用 `compel`。
- 固定服裝會與劇情衝突（例如室內仍穿雨衣）；實驗階段維持固定服裝，報告列為限制。
- 配角（如故事 1 的媽媽）LLM 不一定定義成角色，程式無法從中文劇情偵測；主實驗只量測主角一致性。
GitHub：<https://github.com/77JoyWang77/1151-GenAI-Final>（`main`），Colab 以 `git clone` 取得程式與 `data/storyboards/`。

評估（CPU，`scripts/run_eval.py`）已完成 A vs B@0.3 與 scale 掃描：去背後角色一致性 0.572 → 0.717（+25%，4/5 篇提升），代價為 CLIP −8.6%、構圖多樣性 −38%；細節見 `docs/research_notes.md` 7.1、7.2。

人工抽查完成（2026-12-12，16 張）：人評 B 角色一致 4.50 vs A 2.50，但劇情 1.38 vs 2.75；GPT 評審原本對視線／朝向放水（kappa −0.05），加強制視線檢查後 81%、kappa 0.48。細節見 `docs/research_notes.md` 7.4。

第二輪參考圖＋reflection（2026-12-12）：去背一致性 A 0.572／B v1 0.717／B 第二輪 0.672／B_R 0.694；第二輪換回 CLIP +3.8%、多樣性 +9%，reflection 再 +3% 一致性、+11% 多樣性、CLIP 持平。GPT 評審合格率 B 30% → B_R 60%，但人評全部 15 個重生過的格（2026-12-20）劇情只 3.00 → 3.33（變好 3、變差 2，不顯著），GPT 改判 pass 的 9 格中人看得出變好的只有 2 格（4 格評審過嚴、3 格放水）；第二輪參考圖則讓人評劇情 1.38 → 3.12，兩項都贏 A。細節見 `docs/research_notes.md` 7.5、7.6。

未來方向（已繳交，非必要）：reflection 的瓶頸是 GPT 評審誤判（過嚴與放水都有），若要改進應先修評審再重跑；自訓角色 LoRA 並與 IP-Adapter 疊加；視需要加「畫風一致性」指標與 InstantStyle。

方案 B 首輪已在 Colab 跑完（參考圖 6／7／5／8／8、掃描 0.2–0.4、30 格 @0.3；第二輪參考圖見 7.5；結果在 Drive，本機可由 `G:\我的雲端硬碟\02 課程\1151-AI-Final\outputs\render`（Colab 為 `/content/drive/MyDrive/02 課程/1151-AI-Final`） 直接讀取）。0.3 讓臉、服裝、畫風跨格一致；參考圖的構圖、背景（含素色底色）、顏色、姿勢都會被照抄並壓過 prompt。細節與參考圖挑選規則見 `docs/research_notes.md` 第七節。

watercolor 版觀察（gouache 版 A 已重跑，但這些觀察尚未在 gouache 版上重新確認）：單色系動物角色光靠 prompt 就相當一致，多色外觀的人類角色有屬性綁定錯置（顏色互換）；劇情關鍵物件常漏畫；shot_type 幾乎被忽略。
