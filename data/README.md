# 資料取得方式

本專題不附原始資料：F1 計時資料的權利屬於 Formula One 相關權利人，FastF1 僅供非商業使用（**A 需查證 FastF1 文件的確切說法並寫進 `docs/02_合規檢核.md`**）。

所有資料由程式自動下載：

```
python run_all.py            # 下載 config.yaml 指定的全部賽季
python run_all.py --quick    # 只下載一站
```

| 資料夾 | 內容 | 是否進 git |
|---|---|---|
| `data/cache/` | FastF1 快取（原始 API 回應） | 否 |
| `data/interim/laps_raw.csv` | 逐圈資料（契約見 `team/INTERFACES.md`） | 否 |
| `data/processed/laps_clean.csv` | 加上排除標記的逐圈資料 | 否 |
| `data/sample/` | 授權允許時才放小型樣本；目前為空 | — |

## 檔案雜湊值（W14 功能凍結時填）

在 PowerShell 執行 `Get-FileHash data\interim\laps_raw.csv -Algorithm SHA256`：

| 檔案 | SHA256 | 產生日期 | FastF1 版本 |
|---|---|---|---|
| laps_raw.csv | | | |
| laps_clean.csv | | | |

註：FastF1 上游資料若被修正，雜湊值可能改變；此時以 `outputs/key_numbers.json` 的關鍵數字比對為準，並在 docs/04 說明差異。
