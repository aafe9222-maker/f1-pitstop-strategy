"""把 outputs/ 的數字寫進 index.html 和 talk/index.html 內嵌的 <script id="site-data">（網頁數字不手改）。

用法：python tools/build_site.py（先跑過 run_all.py）
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
T = ROOT / "outputs" / "tables"


def recs(name: str, cols=None) -> list:
    df = pd.read_csv(T / name)
    df = df[cols] if cols else df
    return json.loads(df.to_json(orient="records", force_ascii=False, double_precision=4))


def main() -> None:
    data = {
        "built": date.today().isoformat(),
        "key": json.loads((ROOT / "outputs" / "key_numbers.json").read_text(encoding="utf-8")),
        "events": recs("event_summary.csv"),
        "deg": recs("degradation.csv", ["season", "round", "event", "compound", "slope_s_per_lap", "ci_low", "ci_high", "n_stints"]),
        "pairs": recs("compound_pairs.csv"),
        "curve": recs("degradation_curve.csv"),
        "ucEvent": recs("undercut_by_event.csv"),
        "ucGap": recs("undercut_by_gap.csv"),
        "ucBase": recs("undercut_baseline.csv"),
        "usage": recs("compound_usage.csv"),
        "uc": recs("undercut.csv", ["season", "round", "attacker", "defender", "attacker_pit_lap", "defender_pit_lap", "gap_before_s", "gap_after_s", "success"]),
        "sens": recs("sensitivity.csv"),
        "excl": recs("exclusion_summary.csv"),
    }
    # 自我檢查：分站加總要等於總數，不然不寫進網頁
    assert sum(e["n_laps"] for e in data["events"]) == data["key"]["n_laps_raw"]
    assert sum(e["n_undercut"] for e in data["events"]) == data["key"]["n_undercut_attempts"]
    assert len(data["uc"]) == data["key"]["n_undercut_attempts"]
    assert next(r["n"] for r in data["ucBase"] if r["scenario"] == "undercut" and r["gap_group"] == "全部") == data["key"]["n_undercut_attempts"]
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    for page in (ROOT / "index.html", ROOT / "talk" / "index.html"):  # 成果網頁、10 分鐘報告頁
        html = page.read_text(encoding="utf-8")
        new, n = re.subn(r'(<script id="site-data" type="application/json">).*?(</script>)',
                         lambda m: m.group(1) + payload + m.group(2), html, flags=re.S)
        if n != 1:
            sys.exit(f"{page.relative_to(ROOT)} 找不到 <script id=\"site-data\">")
        page.write_text(new, encoding="utf-8")
        print(f"已更新 {page.relative_to(ROOT)}（{len(payload) / 1000:.0f} KB 資料，{data['built']}）")


if __name__ == "__main__":
    main()
