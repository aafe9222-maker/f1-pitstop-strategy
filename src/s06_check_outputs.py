"""步驟 6：算出關鍵數字 → outputs/key_numbers.json

擁有者：A
用途：README 的「預期輸出」就是這裡的數字。試跑同學比對這個檔案即可判斷是否重現成功。
"""
from __future__ import annotations

import json

import pandas as pd

from src.common import PATHS, get_logger
from src.s04_undercut import wilson

log = get_logger("check")


def main(cfg: dict) -> dict:
    laps = pd.read_csv(PATHS.laps_clean, dtype={"track_status": str})
    deg = pd.read_csv(PATHS.degradation)
    uc = pd.read_csv(PATHS.undercut)
    pairs = pd.read_csv(PATHS.tables / "compound_pairs.csv")
    sens = pd.read_csv(PATHS.tables / "sensitivity.csv")
    k = int(uc["success"].sum())
    lo, hi = wilson(k, len(uc))
    rain = laps.loc[laps["exclude_reason"] == "rain_race", ["season", "event"]].drop_duplicates()

    # 網頁、簡報用的彙總表（每個數字都要能在 outputs/ 找到）
    g = laps.groupby(["season", "round", "event"])
    ev = pd.DataFrame({
        "n_laps": g.size(), "n_kept": g["keep"].sum(),
        "rain_race": g["exclude_reason"].agg(lambda s: (s == "rain_race").any()),
        "median_stops_per_driver": laps[laps["pit_in"].astype(bool)].groupby(["season", "round", "event", "driver"]).size()
            .reindex(laps[["season", "round", "event", "driver"]].drop_duplicates().set_index(["season", "round", "event", "driver"]).index, fill_value=0)
            .groupby(["season", "round", "event"]).median(),
        "n_undercut": uc.groupby(["season", "round", "event"]).size(),
        "n_undercut_success": uc.groupby(["season", "round", "event"])["success"].sum(),
    }).fillna({"n_undercut": 0, "n_undercut_success": 0}).reset_index()
    ev.to_csv(PATHS.tables / "event_summary.csv", index=False)
    bins = pd.cut(uc["gap_before_s"], [0, 1, 2, cfg["undercut"]["max_gap_s"]])
    gap = uc.groupby(bins, observed=True)["success"].agg(n="size", k="sum").reset_index()
    gap["gap_bin"] = gap["gap_before_s"].astype(str)
    gap[["ci_low", "ci_high"]] = [wilson(int(k), int(n)) for k, n in zip(gap["k"], gap["n"])]
    gap.drop(columns="gap_before_s").to_csv(PATHS.tables / "undercut_by_gap.csv", index=False)
    assert ev["n_laps"].sum() == len(laps) and ev["n_undercut"].sum() == len(uc), "分站彙總加總不等於全部"

    kn = {
        "n_events": int(laps[["season", "round"]].drop_duplicates().shape[0]),
        "n_laps_raw": int(len(laps)),
        "n_laps_kept": int(laps["keep"].astype(bool).sum()),
        "median_slope_s_per_lap": {
            f"{s}_{c}": round(float(v), 4)
            for (s, c), v in deg.groupby(["season", "compound"])["slope_s_per_lap"].median().items()
        },
        "n_undercut_attempts": int(len(uc)),
        "undercut_success_rate": round(float(uc["success"].mean()), 4) if len(uc) else None,
        "undercut_success_gain_rate": round(float(uc["success_gain"].mean()), 4) if len(uc) else None,
        "undercut_ci": [round(lo, 5), round(hi, 5)],
        "rain_events": [f"{s} {e}" for s, e in rain.itertuples(index=False)],
        "compound_pairs": {
            f"{r.season}_{r.pair}": {"median": round(r.median_diff_s_per_lap, 4), "ci": [round(r.ci_low, 4), round(r.ci_high, 4)],
                                     "n_events": int(r.n_events)}
            for r in pairs.itertuples()
        },
        "seed": cfg["seed"],
    }
    PATHS.key_numbers.write_text(json.dumps(kn, ensure_ascii=False, indent=2), encoding="utf-8")

    # 最基本的自我檢查：失敗就停，不讓錯誤的結果繼續往下走
    assert kn["n_laps_kept"] > 0, "沒有任何保留圈，請檢查清洗規則"
    assert kn["n_laps_kept"] <= kn["n_laps_raw"]
    base = sens.set_index("scenario").loc["baseline"]
    assert base["n_laps_kept"] == kn["n_laps_kept"] and base["n_undercut"] == kn["n_undercut_attempts"], \
        "敏感度分析的基準情境和正式結果不一致"
    log.info("關鍵數字：\n%s", json.dumps(kn, ensure_ascii=False, indent=2))
    return kn
