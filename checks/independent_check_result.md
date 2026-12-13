# 獨立交叉檢查結果

日期：2026-12-12
本腳本 checks/independent_check.py 在未閱讀原始程式碼（src/、run_all.py）的情況下，只依文字定義撰寫。

## A. 輪胎衰退斜率
- 我的組數：113；原表組數：113；兩邊都有：113
- n_laps 完全相同：113/113
- n_stints 完全相同：113/113
- 斜率最大絕對差：2.78e-17 秒/圈

## B. Undercut 偵測
- 門檻：max_gap_s=3.0、max_response_laps=3、gain_threshold_s=1.0、slow_pit_extra_s=5、dry_only=True
- 我的筆數：97；原表筆數：97
- 兩邊都有：97；只有我有：0；只有原表有：0
- 配對中 success 一致：97/97；success_gain 一致：97/97
- 配對中欄位不一致（defender、防守進站圈、差距或 success）：0
