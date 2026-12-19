# 題目 15｜F1 進站策略：輪胎衰退與圈速分析（雙人組）

**成果網頁：https://aafe9222-maker.github.io/f1-pitstop-strategy/**

**最後交付：**

| 規劃書 PRD | 專案規則 | 重跑與核對的 Skill | 成果網頁 | 10 分鐘報告講稿 | AI 揭露書 |
|:---:|:---:|:---:|:---:|:---:|:---:|
| 📄 [`00_PRD.md`](docs/00_PRD.md) | 📄 [`CLAUDE.md`](CLAUDE.md) | 📄 [`SKILL.md`](.claude/skills/f1-check/SKILL.md) | 📄 [`index.html`](index.html) | 📄 [`10分鐘講稿.md`](docs/10分鐘講稿.md) | 📄 [`07_AI揭露書_A.md`](docs/07_AI揭露書_A.md) |

| 角色 | 學號 | 姓名 | 負責 |
|---|---|---|---|
| A 資料與查證 | Mxxxxxxx | | 擷取、清洗、合規、資料字典、查證紀錄、一鍵重跑 |
| B 模型與策略 | Mxxxxxxx | | 衰退模型、undercut 分析、圖表 |

> 資料夾名稱請改成 `學號A_學號B_15_F1_pitstop`。路徑避免中文與空白：建議把整個資料夾放在像 `C:\projects\` 這種純英文路徑下。

**兩人先讀：** [`team/COLLAB_GUIDE.md`](team/COLLAB_GUIDE.md)（分工與規則）→ [`team/TASKS.md`](team/TASKS.md)（每週任務）→ [`team/INTERFACES.md`](team/INTERFACES.md)（中間檔案格式）→ [`team/TALK_PLAN.md`](team/TALK_PLAN.md)（30 分鐘發表）

> ⚠️ **資料來源（2026-11-28 實測）**：FastF1 現在需要付費的 F1TV 訂閱，所以 `config.yaml` 用 `source: openf1`（免費）。OpenF1 在 F1 直播期間會暫停免費存取，遇到時程式會說明原因並停下，等直播結束再跑；已下載的部分都在快取裡。最終決定見 `team/TASKS.md`「待決定」第 1 項。

## 研究問題
- **主問題**：在選定賽季，軟、中、硬胎的圈速衰退速度差多少？
- **子問題**：哪些分站的「提前進站搶位（undercut）」成功率較高？
- **情報使用者**：F1 車迷頻道，用於「進站策略」科普影片。

## 從零開始重跑

需求：Python 3.11 以上（開發時使用 3.12）、可連網（第一次下載）、約 ＿＿ GB 磁碟空間（A 在 W11 實測後填）。

Windows PowerShell：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt      # W14 後改用 requirements-lock.txt
python run_all.py
```

macOS / Linux：

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python run_all.py
```

| 指令 | 用途 | 預計耗時 |
|---|---|---|
| `python run_all.py` | 完整流程 | 第一次約 17 分鐘（下載，總檢查 2026-12-19 實測 1,034 秒），之後讀快取約 1 分鐘 |
| `python run_all.py --quick` | 只跑一站（2024 第 1 站） | 不到 1 分鐘（有快取時約 4 秒） |
| `python run_all.py --from-cache` | 不連網，只用快取 | 約 1 分鐘（實測 22–52 秒） |
| `python run_all.py --only clean degradation` | 只重跑部分步驟 | |

## 預期輸出（關鍵數字）

跑完後比對 `outputs/key_numbers.json`（2026-12-13 用快取重跑的結果；W14 功能凍結時由 A 從零下載再確認一次）：

| 項目 | 預期值 |
|---|---|
| 分站數 `n_events` | 48 |
| 原始圈數 `n_laps_raw` | 52,894 |
| 保留圈數 `n_laps_kept` | 40,151 |
| 2024 軟胎中位衰退斜率 | 0.0165 秒/圈 |
| 2024 中性胎中位衰退斜率 | 0.0172 秒/圈 |
| 2024 硬胎中位衰退斜率 | −0.0029 秒/圈 |
| undercut 嘗試次數 | 97 |
| undercut 成功率 | 0.4948 |
| 隨機種子 | 42 |

## 重現測試結果

| 日期 | 方式 | 耗時 | 硬性錯誤 | key_numbers.json 相同？ |
|---|---|---|---|---|
| 2026-12-13 | 快取（`--from-cache`），AI 執行 | 22 秒 | 0 | 基準版 |
| 2026-12-16 | 快取（`--from-cache`），AI 執行 | 39 秒 | 0 | 相同 |
| 2026-12-19 | 從零下載（加了比較基準 s08 之後），總檢查用 AI 執行 | 1,034 秒 | 0 | 相同（原本所有 outputs 都沒變） |
| 2026-12-19 | 快取（`--from-cache`），合併 PR #2 後 AI 執行 | 52 秒 | 0 | 相同 |

## 專案結構

```
├── run_all.py            一鍵重跑
├── config.yaml           賽季、規則門檻、種子（共同擁有）
├── src/
│   ├── common.py         路徑、紀錄、介面契約欄位（共同）
│   ├── s01_fetch_openf1.py OpenF1 下載（A，目前使用）
│   ├── s01_fetch.py      FastF1 下載（A，需 F1TV 訂閱，備用）
│   ├── s02_clean.py      排除規則（A）
│   ├── s03_degradation.py 衰退斜率（B）
│   ├── s04_undercut.py   undercut 分析（B）
│   ├── s08_undercut_baseline.py undercut 比較基準：晚進站、都不進站（總檢查）
│   ├── s07_sensitivity.py 敏感度分析：換規則重跑
│   ├── s05_figures.py    圖表（B）
│   └── s06_check_outputs.py 關鍵數字（A）
├── data/                 下載方式見 data/README.md（資料不進 git）
├── outputs/              tables/、figures/、key_numbers.json
├── docs/                 課程要求文件 01–07、ai_logs/
└── team/                 協作指南、任務看板、介面契約、發表規劃
```

## 資料來源
OpenF1 API（https://openf1.org，免費、非官方）；備用 FastF1（需 F1TV 訂閱）。使用限制與合規檢核見 [`docs/02_合規檢核.md`](docs/02_合規檢核.md)。限非商業、學術用途。
