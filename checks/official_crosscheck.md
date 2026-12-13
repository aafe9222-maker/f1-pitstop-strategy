# 抽樣 10 圈與 FIA 官方計時比對

查證者：Claude subagent（AI 查，人工未複核），日期 2026-12-12

- 樣本：`checks/official_sample_10laps.csv`（凍結，未重抽）
- 官方來源：FIA 在 fia.com 公開的各站正賽「Race Lap Analysis」PDF（由 Formula One World Championship Limited 製作），列出每位車手每一圈的時間。AI 讀取 PDF 文字後，依車手和圈數取值，並看前後一圈確認沒有對錯行。
- 判定：差 ≤ 0.001 秒算「一致」。

| 賽季 | 分站 | 車手 | 圈 | 我們的資料(秒) | 官方(m:ss.sss 和秒) | 差(秒) | 來源網址 | 結果 |
|---|---|---|---|---|---|---|---|---|
| 2024 | 巴林 | ALO | 28 | 97.256 | 1:37.256（97.256） | 0.000 | https://api.fia.com/sites/default/files/2024_01_brn_f1_r0_timing_racelapanalysis_v01-2.pdf | 一致 |
| 2024 | 巴林 | BOT | 47 | 96.604 | 1:36.604（96.604） | 0.000 | https://api.fia.com/sites/default/files/2024_01_brn_f1_r0_timing_racelapanalysis_v01-2.pdf | 一致 |
| 2024 | 邁阿密 | STR | 26 | 93.698 | 1:33.698（93.698） | 0.000 | https://api.fia.com/sites/default/files/2024_06_usa_f1_r0_timing_racelapanalysis_v01.pdf | 一致 |
| 2024 | 摩納哥 | SAI | 28 | 79.281 | 1:19.281（79.281） | 0.000 | https://www.fia.com/sites/default/files/2024_08_mon_f1_r0_timing_racelapanalysis_v01.pdf | 一致 |
| 2024 | 奧地利 | ZHO | 10 | 72.335 | 1:12.335（72.335） | 0.000 | https://www.fia.com/sites/default/files/2024_11_aut_f1_r0_timing_racelapanalysis_v01.pdf | 一致 |
| 2024 | 新加坡 | SAI | 23 | 98.424 | 1:38.424（98.424） | 0.000 | https://www.fia.com/sites/default/files/2024_18_sgp_f1_r0_timing_racelapanalysis_v01.pdf | 一致 |
| 2025 | 加拿大 | HAM | 25 | 76.589 | 1:16.589（76.589） | 0.000 | https://www.fia.com/sites/default/files/2025_10_can_f1_r0_timing_racelapanalysis_v01.pdf | 一致 |
| 2025 | 荷蘭 | ALB | 12 | 76.614 | 1:16.614（76.614） | 0.000 | https://www.fia.com/sites/default/files/2025_15_ned_f1_r0_timing_racelapanalysis_v01.pdf | 一致 |
| 2025 | 新加坡 | TSU | 23 | 98.116 | 1:38.116（98.116） | 0.000 | https://www.fia.com/sites/default/files/2025_18_sgp_f1_r0_timing_racelapanalysis_v01.pdf | 一致 |
| 2025 | 新加坡 | HAM | 57 | 95.241 | 1:35.241（95.241） | 0.000 | https://www.fia.com/sites/default/files/2025_18_sgp_f1_r0_timing_racelapanalysis_v01.pdf | 一致 |

## 輪胎配方抽查（2 圈）

| 圈 | 我們的資料 | 外部來源說法 | 結果 |
|---|---|---|---|
| 2024 摩納哥 SAI 第 28 圈 | HARD，胎齡 28 | F1 官網賽後報導：第 1 圈紅旗時多數車手換胎，第 23 圈時前四名（含 Sainz）都在硬胎上。FIA Lap Analysis 裡 Sainz 只有第 1 圈標 P（進站），之後沒再進站，所以第 28 圈仍是紅旗時換上的那組胎。來源：https://www.formula1.com/en/latest/article/leclerc-clinches-long-awaited-home-win-in-monaco-ahead-of-piastri-and-sainz.4EmeQeb2P27aS8yGIVMOEO | 配方一致；胎齡 28 和「第 1 圈換胎」對得上 |
| 2025 新加坡 HAM 第 57 圈 | SOFT，胎齡 14 | GrandPrix.com 賽事紀錄：第 47 圈進站換軟胎（FIA Lap Analysis 在第 46 圈標 P，差一圈是「進站圈／出站圈」的記法不同）。來源：https://www.grandprix.com/races/singapore-gp-2025-race-notes.html | 配方一致；胎齡沒查證（新胎的話第 57 圈只用了約 11 圈，和 14 差 3 圈，可能是裝上的是用過的舊胎，但沒找到來源證實） |

## 限制

- 這是 AI 代查，組員還沒有自己打開 PDF 複核。
- 圈時是從 PDF 用程式（PyMuPDF）抽文字後比對，沒有逐頁看圖。
- 輪胎資料來自賽後報導，不是 Pirelli 官方的輪胎使用紀錄。

**總結：10/10 一致（圈時差都是 0.000 秒）；輪胎配方抽查 2/2 一致，HAM 那圈的胎齡未查證。**
