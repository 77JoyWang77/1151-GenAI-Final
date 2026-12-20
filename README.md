# 繪本生成 Agent（Picture Book Agent）

生成式 AI：文字與圖像生成的原理與實務｜期末專案

輸入一句故事主題，自動產生一本 6 頁的兒童繪本：

**LLM 分鏡 → SDXL 逐格生圖 → IP-Adapter 角色一致性 → GPT 看圖檢查、不合格重生 → 排版成 PDF**

## 使用的模型

| 用途 | 模型 |
| --- | --- |
| 分鏡（故事、角色、每格場景與台詞） | OpenAI `gpt-4.1-mini`（結構化輸出） |
| 生圖 | Stable Diffusion XL base 1.0（DPM++ 2M Karras、30 步、CFG 6.5、1024×1024） |
| 角色一致性 | IP-Adapter Plus SDXL（ViT-H），scale 0.3 |
| 看圖檢查（Reflection 評審） | OpenAI `gpt-4.1`（vision） |
| 評估 | CLIP ViT-B/32、Grounding DINO ＋ SAM 去背 ＋ DINOv2 |

## 實驗結果

5 個故事、每篇 6 格，比較四種方案：

| 方案 | 說明 | 角色一致性（DINOv2 去背） | CLIP 分數 | 人評：角色一致 | 人評：劇情符合 |
| --- | --- | --- | --- | --- | --- |
| A | 只用 prompt | 0.572 | 32.12 | 2.50 | 2.75 |
| B v1 | IP-Adapter，首輪參考圖 | **0.717** | 29.36 | **4.50** | 1.38 |
| **B** | IP-Adapter，第二輪參考圖 | 0.672 | 30.48 | 3.25 | **3.12** |
| B_R | B ＋ reflection 重生 | 0.694 | 30.52 | 3.00 | 2.75 |

人評為 1–5 分盲測，取固定抽樣的 8 個位置。

- **IP-Adapter 有效，但會照抄參考圖。** 首輪參考圖都是正面站姿，生成的每一格也都正面看鏡頭，所以角色一致性最高、劇情最差。第二輪改用三分之四側面、站姿的參考圖，是唯一在人評兩項都贏過 A 的方案。
- **Reflection 的瓶頸在評審。** GPT 評審的合格率從 30% 升到 60%，但人評看 15 個重生過的格子，劇情分只從 3.00 升到 3.33（變好 3 格、變差 2 格）。GPT 改判合格的 9 格裡，人也看得出變好的只有 2 格，另外 4 格是評審過嚴，3 格是評審放水。

![三種方案對照](docs/figures/02_schemes.jpg)

![人評：角色一致 vs 劇情](docs/figures/04_results.png)

完整數據與分析見 [`docs/research_notes.md`](docs/research_notes.md) 第七節。

## 執行環境

本機沒有 NVIDIA GPU，所以分成兩邊：

- **本機（CPU）**：分鏡 Agent、評估、排版、人工評分、Gradio 介面（示範模式讀已生成的圖）
- **Colab（T4）**：SDXL 生圖、IP-Adapter、reflection 重生。Colab 用 `git clone` 取得本 repo，結果存在 Google Drive

| Notebook | 內容 | Colab |
| --- | --- | --- |
| `01_sdxl_baseline` | 方案 A 逐格生圖 | [開啟](https://colab.research.google.com/github/77JoyWang77/1151-GenAI-Final/blob/main/notebooks/01_sdxl_baseline.ipynb) |
| `02_ip_adapter` | 參考圖候選 → 人工挑選 → scale 掃描 → 方案 B | [開啟](https://colab.research.google.com/github/77JoyWang77/1151-GenAI-Final/blob/main/notebooks/02_ip_adapter.ipynb) |
| `03_reflect_regen` | GPT 檢查 → 改 prompt／換 seed 重生（每格最多 3 次） | [開啟](https://colab.research.google.com/github/77JoyWang77/1151-GenAI-Final/blob/main/notebooks/03_reflect_regen.ipynb) |

已執行、含輸出的版本放在 [`runs/`](runs/)。

## 快速開始（本機）

```bash
pip install -r requirements.txt
copy .env.example .env                 # 填入 OPENAI_API_KEY
python scripts/test_offline.py         # 不呼叫 API 的測試
python scripts/run_storyboard.py "小女孩在雨天找到一隻迷路的小貓" --panels 6
python scripts/run_app.py              # Gradio 介面（--share 產生公開網址）
```

評估、排版與人評需要額外套件（`torch`、`transformers`、`gradio`、`matplotlib` 等），並讀取 Drive 上的生成結果：

```bash
python scripts/run_eval.py --schemes A B_s0.3        # 自動指標 → outputs/eval/
python scripts/make_book.py --scheme B_s0.3          # 排版 → outputs/books/
python scripts/run_rating.py --schemes A B_s0.3      # 盲測人評
python scripts/analyze_ratings.py                    # 人評統計、人與 GPT 一致率
```

## 專案結構

```text
src/comic_agent/
  schema.py       分鏡資料結構（Character / Dialogue / Panel / Storyboard）
  llm.py          OpenAI 結構化輸出 ＋ 磁碟快取；驗證失敗時把錯誤回饋給模型重試
  storyboard.py   分鏡生成、邏輯驗證、SD prompt 組合
  render.py       生圖設定、seed 規則、輸出路徑（不 import torch）
  reflect.py      GPT 看圖回報事實 → 規則決定 pass／改 prompt／換 seed
  evaluate.py     CLIP、去背角色一致性、構圖多樣性
  layout.py       對話框（尾巴指向說話者）、旁白、封面、PDF
  human_eval.py   盲測抽樣、Cohen's kappa、Spearman
  app.py / app_logic.py   Gradio 介面
notebooks/        Colab notebook（由 scripts/build_notebooks.py 產生）
runs/             已執行、含輸出的 notebook
scripts/          CLI（分鏡、評估、排版、人評、介面）
data/storyboards/ 凍結的 5 份實驗分鏡
data/human_eval/  人評原始資料
docs/             企畫書、研究筆記
```

## 設計重點

- **角色外觀只定義一次**：外觀寫在 `Character.appearance`，每格只寫場景與動作，最終 prompt 由 `build_sd_prompt()` 組合，外觀放在前面，避免被 CLIP 的 77 tokens 截斷。
- **文字不交給 diffusion**：中文台詞由 Pillow 後製成對話框，negative prompt 排除文字。
- **可重現**：固定 seed、scheduler、步數、CFG；同一 seed 重生兩次像素差為 0。
- **評審只回報事實**：GPT 回報看到什麼（缺漏元素、視線方向），是否重生由程式規則決定，方便檢查評審在哪裡出錯。

## 限制與未來

- 多色外觀的人類角色會出現顏色互換（例如雨衣一格藍、一格黃）。
- 動作與劇情關鍵物件常被 IP-Adapter 參考圖的姿勢壓過，改 prompt 也救不回。
- 人評樣本小（每方案 8 格，reflection 15 組成對比較），結論以趨勢為主。
- 未來：自訓角色 LoRA 並與 IP-Adapter 疊加；先改進評審準確度再重跑 reflection。
