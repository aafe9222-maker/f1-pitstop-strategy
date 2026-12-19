---
name: f1-check
description: 重跑 F1 進站策略分析並核對關鍵數字。改過 src/ 的程式、config.yaml 的規則、或要繳交／上傳之前使用；也用在使用者說「重跑」「核對數字」「檢查有沒有跑壞」「數字有沒有變」時。
---

# F1 進站策略：重跑與核對

結論全部來自 `outputs/`。以下指令都在專案根目錄的同一個 PowerShell 執行。

## 1. 先存一份舊的關鍵數字

```powershell
$checkDir = Join-Path $env:TEMP ("f1-check-" + [guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $checkDir | Out-Null
$before = Join-Path $checkDir 'key_numbers_before.json'
Copy-Item 'outputs/key_numbers.json' $before
```

## 2. 一鍵重跑

```powershell
$env:PYTHONUTF8 = '1'
& .\.venv\Scripts\python.exe run_all.py --from-cache *> (Join-Path $checkDir 'run.log')
if ($LASTEXITCODE -ne 0) { Get-Content (Join-Path $checkDir 'run.log') -Tail 30; throw '流程失敗' }
```

- 有快取約 1 分鐘（實測 22–52 秒）。`data/cache/openf1/` 是空的時，拿掉 `--from-cache` 從 OpenF1 下載（約 17 分鐘，總檢查實測 1,034 秒；背景執行；F1 比賽進行中 OpenF1 會回 401，等比賽結束再跑）
- `s06_check_outputs` 的 assert 失敗 = 硬性錯誤，不能往下走

## 3. 看三個檢查點

| 檢查點 | 怎麼看 | 合格標準 |
|---|---|---|
| 自動檢查 | 第 2 步 exit code | 0（s06 的 assert 全過，包含「敏感度分析基準 = 正式結果」） |
| 獨立程式比對 | `.venv\Scripts\python.exe checks\independent_check.py`，看 `checks/independent_check_result.md` | 衰退斜率 113／113 組一致；undercut 97／97 筆一致 |
| 衰退曲線 | `outputs/tables/degradation_curve.csv`、`outputs/figures/degradation_curve.png` | 兩季、三種胎各一條；第 0 圈都是 0。網頁第 3 章的說明句由程式算，數字變了不用手改 |
| 比較基準 | `outputs/tables/undercut_baseline.csv`（s08） | undercut 那幾列的次數 = `key_numbers.json` 的 97（`build_site.py` 會自動 assert）；undercut 成功率要明顯高於「晚進站」和「都不進站」，不然網頁「約 4 倍」那句要改 |
| 敏感度分析 | `outputs/tables/sensitivity.csv` | 基準情境「軟−硬」範圍包含 0；min_stint_8（兩季）和 rain_any_rainfall（2025）範圍大於 0。這三格變了要改網頁和報告的結論句。undercut 成功率隨起始差距變大而下降 |

## 4. 比對關鍵數字

```powershell
if ((Get-FileHash $before).Hash -eq (Get-FileHash 'outputs/key_numbers.json').Hash) { '完全相同' } else { '有差異' }
```

- 完全相同：回報「重跑通過，數字沒變」，到第 6 步
- 有差異：逐項列出「舊值 → 新值」，先查出是哪個改動造成的，確定是對的才繼續

## 5. 數字變了，要同步改的地方

1. 網頁：`.venv\Scripts\python.exe tools\build_site.py`（自動把 outputs/ 寫進 `index.html` 和 `talk/index.html` 兩頁）。頁面上寫死的句子要另外核對
2. 用 `Select-String -SimpleMatch` 搜尋舊值，逐一改：
   - `README.md` 預期輸出表
   - `docs/00_PRD.md` 驗收條件、`docs/01`～`05`
   - `docs/10分鐘講稿.md`（講稿裡的數字是手寫的，不會自動更新）
   - 改完用瀏覽器打開兩頁，看 console 沒有錯誤、字沒有超出框
3. 目前基準（2026-12-19 核對）：48 站、52,894 圈、保留 40,151 圈；undercut 97 次、成功 49.5%（可能範圍 39.7%–59.3%）

## 6. 記錄

在 `docs/06_AI使用紀錄.md` 自己的區塊加一列，並在 `README.md`「重現測試結果」補一行：日期、快取或從零下載、誰執行（初版製作者或總檢查）、耗時、硬性錯誤數、`key_numbers.json` 是否相同。

## 7. 合併組員的 PR 時

兩人用 GitHub PR 合作（`docs/00_PRD.md` 第 9 節）。合併前後各跑一次這個 Skill：

1. 合併前：`gh pr diff <編號>` 看修改內容；`git merge-tree --write-tree origin/main origin/<branch>` 試合併，確認沒有衝突
2. PR 有新的計算：把對方的程式拿來用本機資料重跑，數字要和 PR 裡的表一樣
3. 合併後：`git pull`，跑第 1～4 步；再跑 `tools\build_site.py`，`git status` 不能多出修改
4. 在 `docs/00_PRD.md` 第 9 節的合作紀錄補一列

## 注意

- 不要為了讓數字變回原樣去改 `checks/independent_check.py` 或檢查標準
- 不要把 `data/` 底下的檔案加進 git
- 數字變了找不到原因時，停下來告訴使用者，不要硬改文件去配合
