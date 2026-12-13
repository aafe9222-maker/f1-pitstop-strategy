"""步驟 7：敏感度分析 → outputs/tables/sensitivity.csv

擁有者：B（A 審查情境是否涵蓋 docs/05 列出的限制）
做法：每個情境只改一個設定，重新跑「清洗 → 衰退 → undercut」，看主要結論還在不在。
基準情境就是 config.yaml 的設定，所以第一列必須和 key_numbers.json 一致（s06 會檢查）。
"""
from __future__ import annotations

import copy

import pandas as pd

from src import s02_clean, s03_degradation, s04_undercut
from src.common import LAPS_RAW_COLUMNS, PATHS, check_columns, get_logger, set_seed

log = get_logger("sensitivity")

# (情境代號, 中文說明, 要改的設定 {區塊: {鍵: 值}})
SCENARIOS = [
    ("baseline", "基準（config.yaml）", {}),
    ("rain_any_rainfall", "雨戰改用舊規則：整場有降雨紀錄就排除", {"clean": {"rain_rule": "any_rainfall"}}),
    ("rain_none", "完全不排除雨戰", {"clean": {"rain_rule": "none"}}),
    ("keep_yellow", "保留黃旗圈", {"clean": {"allowed_track_status": ["1", "2"]}}),
    ("slow_lap_1.05", "慢圈門檻改嚴：中位數 × 1.05", {"clean": {"slow_lap_ratio": 1.05}}),
    ("min_stint_8", "每段 stint 至少 8 圈才估斜率", {"degradation": {"min_laps_per_stint": 8}}),
    ("keep_slow_pits", "undercut 不排除慢進站", {"undercut": {"slow_pit_extra_s": None}}),
    ("include_wet_stops", "undercut 也算換雨胎的進站", {"undercut": {"dry_only": False}}),
    ("gap_2s", "undercut 起始差距 ≤ 2 秒", {"undercut": {"max_gap_s": 2.0}}),
    ("gap_5s", "undercut 起始差距 ≤ 5 秒", {"undercut": {"max_gap_s": 5.0}}),
]


def run_scenario(raw: pd.DataFrame, cfg: dict) -> dict:
    rng = set_seed(cfg["seed"])
    clean = s02_clean.apply_rules(raw, cfg)
    deg = s03_degradation.estimate(clean, cfg, rng)
    pairs = s03_degradation.compound_pairs(deg, rng, cfg["degradation"]["bootstrap_n"])
    uc = s04_undercut.find_undercuts(clean, cfg)
    k = int(uc["success"].sum())
    lo, hi = s04_undercut.wilson(k, len(uc))
    row = {"n_laps_kept": int(clean["keep"].sum()),
           "n_events_with_slopes": int(deg[["season", "round"]].drop_duplicates().shape[0]),
           "n_undercut": len(uc), "undercut_rate": k / len(uc) if len(uc) else None,
           "undercut_ci_low": lo, "undercut_ci_high": hi}
    for _, p in pairs[pairs["pair"] == "SOFT-HARD"].iterrows():
        s = int(p["season"])
        row[f"soft_hard_{s}"] = p["median_diff_s_per_lap"]
        row[f"soft_hard_{s}_ci_low"] = p["ci_low"]
        row[f"soft_hard_{s}_ci_high"] = p["ci_high"]
        row[f"soft_hard_{s}_n"] = int(p["n_events"])
    return row


def main(cfg: dict) -> pd.DataFrame:
    raw = pd.read_csv(PATHS.laps_raw, dtype={"track_status": str})
    check_columns(raw, LAPS_RAW_COLUMNS, "laps_raw")
    rows = []
    for code, desc, override in SCENARIOS:
        c = copy.deepcopy(cfg)
        for block, kv in override.items():
            c[block].update(kv)
        rows.append({"scenario": code, "description": desc, **run_scenario(raw, c)})
        log.info("情境 %-18s 保留 %6d 圈；undercut %3d 次，成功 %.1f%%", code, rows[-1]["n_laps_kept"],
                 rows[-1]["n_undercut"], 100 * (rows[-1]["undercut_rate"] or 0))
    out = pd.DataFrame(rows)
    out.to_csv(PATHS.tables / "sensitivity.csv", index=False)
    return out
