# 人工抽查：undercut 比較基準的個案（總檢查）

複核者：郭昱承 615736011（總檢查）　日期：2026-12-19

目的：`src/s08_undercut_baseline.py` 判定的「晚進站」「都不進站」，抽 3 個個案，用 FIA 官方 PDF 確認程式判定的進站圈和前後順序是對的。

抽樣方式：`find_overcuts`／`find_no_pit(…, 3)` 的結果，用 `sample(1, random_state=42)` 從「晚進站成功」「晚進站失敗」「都不進站成功」各抽 1 個。

盲核：先在 PDF 讀出答案填表，填完才對照最下面「程式判定」。

- **Lap Chart**（逐圈名次表）：看某一圈結束時，兩位車手誰的名次在前
- **Lap Analysis**（逐圈計時）：車手那一欄，圈數旁邊標 **P** 的是進站。FIA 的 P 可能標在進站圈或出站圈，差 1 圈屬於記法不同

## 個案 1：2025 拉斯維加斯，COL（前）和 TSU（後）

PDF：[Lap Chart](https://www.fia.com/sites/default/files/2025_22_usa_f1_r0_timing_racelapchart_v01.pdf)、[Lap Analysis](https://www.fia.com/sites/default/files/2025_22_usa_f1_r0_timing_racelapanalysis_v01.pdf)

| 問題 | 我在 PDF 看到的 |
|---|---|
| 第 24 圈結束，COL 和 TSU 誰在前？ | COL（43）在前 |
| COL 第幾圈標 P？ | 第 25 圈 |
| TSU 第幾圈標 P？ | 第 27 圈 |
| 第 28 圈結束，COL 和 TSU 誰在前？ | TSU（22）在前 |

## 個案 2：2025 艾米利亞–羅馬涅，GAS（前）和 LAW（後）

PDF：[Lap Chart](https://www.fia.com/sites/default/files/2025_07_ita_f1_r0_timing_racelapchart_v01.pdf)、[Lap Analysis](https://www.fia.com/sites/default/files/2025_07_ita_f1_r0_timing_racelapanalysis_v01.pdf)

| 問題 | 我在 PDF 看到的 |
|---|---|
| 第 8 圈結束，GAS 和 LAW 誰在前？ | GAS（10）在前 |
| GAS 第幾圈標 P？ | 第 9 圈 |
| LAW 第幾圈標 P？ | 第 10 圈 |
| 第 11 圈結束，GAS 和 LAW 誰在前？ | GAS（10）在前 |

## 個案 3：2024 義大利，BOT（前）和 ALB（後）

PDF：[Lap Chart](https://www.fia.com/sites/default/files/2024_16_ita_f1_r0_timing_racelapchart_v01.pdf)、[Lap Analysis](https://www.fia.com/sites/default/files/2024_16_ita_f1_r0_timing_racelapanalysis_v01.pdf)

| 問題 | 我在 PDF 看到的 |
|---|---|
| 第 23 圈結束，BOT 和 ALB 誰在前？ | BOT（77）在前 |
| 第 23–26 圈之間，BOT 或 ALB 有沒有標 P？ | 沒有（BOT 的 P 在第 33 圈，ALB 的 P 在第 17 圈） |
| 第 26 圈結束，BOT 和 ALB 誰在前？ | ALB（23）在前 |

## 程式判定（填完上面才看）

<details><summary>展開</summary>

| 個案 | 做法 | 起點 | 進站圈（程式） | 終點 | 程式判定 |
|---|---|---|---|---|---|
| 1 | 晚進站 | 第 24 圈 COL 在前，差 0.498 秒 | COL 25、TSU 27 | 第 28 圈 | 成功：TSU 跑到前面 |
| 2 | 晚進站 | 第 8 圈 GAS 在前，差 1.122 秒 | GAS 9、LAW 10 | 第 11 圈 | 失敗：GAS 仍在前 |
| 3 | 都不進站 | 第 23 圈 BOT 在前，差 1.785 秒 | 都沒進站 | 第 26 圈 | 成功：ALB 跑到前面 |

</details>

## 結果

| 個案 | 和程式一致？ | 備註 |
|---|---|---|
| 1 | 一致 | 車號 COL 43、TSU 22，從 Lap Analysis 標題讀出 |
| 2 | 一致 | 車號 GAS 10、LAW 30 |
| 3 | 一致 | 車號 BOT 77、ALB 23 |

結論：3 個個案的進站圈和前後順序都和程式判定一致（3／3）。限制：只抽 3 個，而且是用 FIA 的名次表看順序，沒有核對差距秒數
