# CLAUDE.md

給 Claude Code 在這個專案工作時讀的說明，兩位組員共用。2026-11-28 建立，2026-12-12 依《專題要求與網頁規格整理》補上規則。

## 專案概要

課程「運動情報蒐集與大數據分析實務研究」兩人一組的期末專題，題目 15：**F1 進站策略：輪胎衰退與圈速分析**

- 資料：OpenF1 API（https://openf1.org）2024、2025 兩季的正賽：單圈時間、輪胎、進站、賽事管制訊息、天氣
- 讀者：F1 車迷頻道的影片製作團隊（做「進站策略」科普影片）
- 規劃：`docs/00_PRD.md`；分工：`team/`；過程：`docs/專題過程.md`；結果：`docs/05_情報報告.md`、`index.html`（成果網頁）、`talk/index.html`（10 分鐘報告版）
- 課程三條紀律：**查證、可重現、誠實**
- 最後交付：PRD、`CLAUDE.md`、Skill（`.claude/skills/f1-check/`）、成果網頁，全部放在 GitHub（網頁用 GitHub Pages）；發表約 10 分鐘，只講結果

## 開始前：先問是 A、B，還是總檢查

- 先問使用者：「你是 A（資料與查證）、B（模型與策略），還是總檢查？」然後只改該角色擁有的檔案（擁有權表在 `team/COLLAB_GUIDE.md` 第 1 節）。要改對方的檔案，先停下來提醒。
- 總檢查：照 `checks/CLAUDE.md` 的規則（AI 不替本人讀官方數字），人工複核用 `.claude/skills/manual-review/`。總檢查擁有 `checks/manual_review*.md`、`checks/test_undercut_baseline.py`、`src/s08_undercut_baseline.py`、`docs/00_PRD_總檢查.md`
- 中間檔案的欄位以 `team/INTERFACES.md` 為準，程式版在 `src/common.py`。增刪欄位要兩人同意，並更新 `docs/03_資料字典.md`。

## 常用指令

```powershell
.venv\Scripts\python run_all.py --from-cache   # 用快取重跑全部（約 1 分鐘）
.venv\Scripts\python run_all.py --quick        # 只跑一站（開發用）
.venv\Scripts\python run_all.py                # 從零下載（約 17 分鐘；F1 比賽進行中 OpenF1 會擋，要等比賽結束）
.venv\Scripts\python checks\independent_check.py   # 獨立撰寫的第二套程式，比對衰退斜率和 undercut
.venv\Scripts\python tools\build_site.py       # outputs/ 變了之後，把數字寫進 index.html 和 talk/index.html
.venv\Scripts\python tools\make_submission_zip.py  # 打包繳交檔（先把資料夾改成兩人學號）
```

PowerShell 中文亂碼時先執行 `$env:PYTHONUTF8 = "1"`。

## 流程（`run_all.py` 依序執行）

`s01_fetch_openf1` → `s02_clean` → `s03_degradation` → `s04_undercut` → `s08_undercut_baseline` → `s07_sensitivity` → `s05_figures` → `s06_check_outputs`

- `s08_undercut_baseline` 是 undercut 的比較基準（晚進站、都不進站），只讀 `s04` 的結果，不改它
- 設定全部在 `config.yaml`；隨機性一律用 `seed: 42`
- 下載只透過 `s01_fetch_openf1.py`，保留四件必做事：節流、重試、快取、紀錄。不另外爬 F1 官網，不用需要付費帳號的資料
- `checks/independent_check.py` 是另一個 Subagent 沒看過 `src/` 獨立寫的。**不要**為了讓它和主程式一致而改它；不一致時先查資料，判斷哪一邊錯
- 抽樣核對的 10 圈凍結在 `checks/official_sample_10laps.csv`，不要重抽

## 數字的唯一來源

- 報告、簡報、網頁上的每個數字，都要能在 `outputs/` 找到或算出來；`outputs/key_numbers.json` 是基準
- 網頁的數字由 `tools/build_site.py` 從 `outputs/` 寫進 `index.html` 的 `<script id="site-data">`，不要手改；頁面上寫死的文字要另外核對
- 改了程式：重跑，確認 `s06` 的檢查沒有失敗，比對 `key_numbers.json`。數字變了，照 `.claude/skills/f1-check/SKILL.md` 第 5 步同步改

## 不能做的事

- **不上傳原始資料**：`data/` 底下是 Formula One 計時資料的副本，已列在 `.gitignore`，Hook（`tools/guard_commit.py`）也會擋
- **不代寫 `docs/07_AI揭露書_A.md`／`_B.md`**：課程規定本人撰寫。只能問問題、把本人的回答套進句子、修排版和錯字
- **不把 AI 做的決定寫成組員的決定**：誰提出、誰同意，照 `docs/06_AI使用紀錄.md` 寫（A、B 或 AI）
- **不宣稱沒做過的檢查**：沒有本人複核寫「未複核」；AI 代查的寫「AI 查」
- 條款界線不明確的（例如 OpenF1 的非商業使用範圍），寫「待問老師」，不能寫成已確認
- 不把組員的 email、電腦使用者名稱放進要公開或繳交的檔案
- 不 commit、不 push，除非使用者明確要求；不用 `git add -A`／`git add .`
- 不用圓餅圖、雙 Y 軸、截斷長條圖；圖要有標題、單位、樣本數、期間

## 兩人協作（GitHub）

- 一人做初版，另一人當總檢查複核、修正；流程和紀錄在 `docs/00_PRD.md` 第 9 節
- 各自開 branch、送 PR，PR 寫明改了什麼、怎麼驗證、請誰確認；不直接 push 對方的 branch
- 合併組員的 PR 前：看修改內容、試合併確認沒有衝突；數字有變的，用本機資料重算一次
- 合併後：`git pull`，照 f1-check Skill 重跑，確認 `key_numbers.json` 沒變；兩個網頁重新產生後沒有多出修改
- 開始改之前先 `git pull`，避免改到舊版本

## 每次工作後

在 `docs/06_AI使用紀錄.md` 的表格加一列：日期、誰的提示（A／B）、提示重點、AI 產出、AI 怎麼檢查、有沒有出錯、本人複核。

## 寫作風格

- 繁體中文、台灣用語，句子短、口語，不用艱深術語
- 兩人共寫的文件用「我們」；揭露書、個人紀錄用「我」
- 名詞第一次出現要解釋（例如「95% 信賴區間」寫成「可能範圍」、undercut 寫成「提前進站搶位」）
- 限制照實寫，不淡化；推估原因只能用資料拆解，寫明「不是因果證明」，沒證據的只能寫「很可能」
