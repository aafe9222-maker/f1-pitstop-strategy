# 介面契約（A 與 B 之間的中間檔案格式）

> 改這份文件 = 改兩人的合作方式。必須兩人同意，並同步更新 `docs/03_資料字典.md`。
> 程式 `src/common.py` 裡的 `LAPS_RAW_COLUMNS`、`LAPS_CLEAN_COLUMNS` 是這份文件的程式版，兩邊要一致。

## 流程與檔案

```
FastF1 API ──s01_fetch (A)──> data/interim/laps_raw.csv
                               │
                  s02_clean (A)┘──> data/processed/laps_clean.csv
                                        │
          ┌──────────── s03_degradation (B) ──> outputs/tables/degradation.csv
          └──────────── s04_undercut (B)    ──> outputs/tables/undercut.csv
                                        │
                     s05_figures (B) ──> outputs/figures/*.png
                     s06_check_outputs (A) ──> outputs/key_numbers.json
```

## 1. `data/interim/laps_raw.csv`（A 產出）

一列 = 一位車手在一場正賽的一圈。

| 欄位 | 型態 | 單位 | 來源（FastF1 `session.laps`） | 說明 |
|---|---|---|---|---|
| season | int | 年 | 參數 | 賽季 |
| round | int | — | `RoundNumber` | 分站序號 |
| event | str | — | `EventName` | 分站名稱 |
| driver | str | — | `Driver` | 車手三字母代碼 |
| team | str | — | `Team` | 車隊 |
| lap_number | int | 圈 | `LapNumber` | 第幾圈 |
| lap_time_s | float | 秒 | `LapTime` | 單圈時間；缺值保留為空 |
| lap_end_time_s | float | 秒 | `Time` | 該圈結束時的 session 時間，用來算車手間差距 |
| stint | int | — | `Stint` | 第幾段輪胎 |
| compound | str | — | `Compound` | SOFT / MEDIUM / HARD / INTERMEDIATE / WET / UNKNOWN |
| tyre_life | float | 圈 | `TyreLife` | 這組胎已跑圈數（含之前的排位賽使用） |
| fresh_tyre | bool | — | `FreshTyre` | 是否新胎 |
| track_status | str | — | `TrackStatus` | 賽道狀態碼字串，例如 `"1"`、`"4"`、`"124"` |
| is_accurate | bool | — | `IsAccurate` | FastF1 判定計時是否可靠 |
| deleted | bool | — | `Deleted` | 是否因違規被刪圈 |
| pit_in | bool | — | `PitInTime` 非空 | 這圈結束時進站 |
| pit_out | bool | — | `PitOutTime` 非空 | 這圈是出站圈 |
| pit_duration_s | float | 秒 | OpenF1 `pit.pit_duration` | 進站圈才有值：進出維修區道的總秒數（2026-12-12 新增，給 undercut 排除慢進站） |
| position | float | 名次 | `Position` | 該圈結束時名次 |
| rain_any | bool | — | `session.weather_data.Rainfall` | 這場比賽是否有任何時間下雨 |

## 2. `data/processed/laps_clean.csv`（A 產出）

= `laps_raw.csv` 的全部欄位 + 下面兩欄。**被排除的圈不刪除，只標記**（這樣 B 和查證時才看得到被排除了什麼）。

| 欄位 | 型態 | 說明 |
|---|---|---|
| keep | bool | True = 可用於衰退分析 |
| exclude_reason | str | 第一個命中的排除規則代碼；保留的圈為空。代碼表見 `src/s02_clean.py` 的 `RULES` |

## 3. `outputs/tables/degradation.csv`（B 產出）

一列 = 一個（賽季, 分站, 輪胎配方）。

| 欄位 | 型態 | 單位 | 說明 |
|---|---|---|---|
| season, round, event | | | 同上 |
| compound | str | | SOFT / MEDIUM / HARD |
| slope_s_per_lap | float | 秒/圈 | 胎齡每多 1 圈，圈速變慢多少（已控制燃油，方法見 `docs/05`） |
| ci_low, ci_high | float | 秒/圈 | 95% 信賴區間 |
| n_laps | int | 圈 | 用到的圈數 |
| n_stints | int | 段 | 用到的 stint 數 |
| method | str | | 例如 `ols_lap_number_ctrl+bootstrap_stint` |

## 4. `outputs/tables/undercut.csv`（B 產出，判準由 B 定義後填入此處）

一列 = 一次 undercut 嘗試。

| 欄位 | 型態 | 說明 |
|---|---|---|
| season, round, event | | |
| attacker, defender | str | 先進站的車手、被攻擊的車手 |
| attacker_pit_lap, defender_pit_lap | int | 兩人各自進站的圈 |
| gap_before_s | float | 攻擊者進站前一圈與防守者的差距 |
| gap_after_s | float | 防守者出站圈結束時的差距（負數 = 攻擊者已在前面） |
| gap_change_s | float | gap_after_s − gap_before_s |
| success | bool | 主判準（AI 基準版，B 待確認）：防守者出站圈結束時攻擊者已在前面 |
| success_gain | bool | 替代判準（穩健性檢查）：差距縮小超過 `undercut.gain_threshold_s` 秒 |

另有 `outputs/tables/undercut_by_event.csv`：各分站嘗試次數、成功率、Wilson 95% 信賴區間、`small_sample`（< 5 次）。

## 變更紀錄

| 日期 | 誰改 | 改了什麼 | 對方同意？ |
|---|---|---|---|
| 2026-11-28 | Claude Code 產生初稿 | 建立契約 | 待兩人確認 |
| 2026-11-28 | Claude Code | undercut 表加 gap_change_s、success_gain；新增 undercut_by_event.csv | 待兩人確認 |
| 2026-12-12 | Claude Code | laps_raw／laps_clean 新增 `pit_duration_s`；undercut 新增排除條件：慢進站（`slow_pit_extra_s`）、雨胎（`dry_only`） | 待兩人確認 |
