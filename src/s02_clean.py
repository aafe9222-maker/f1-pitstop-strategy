"""步驟 2：標記不能用於衰退分析的圈 → data/processed/laps_clean.csv

擁有者：A（B 負責交叉驗收規則是否合理，見 team/COLLAB_GUIDE.md 第 4 節）
原則：被排除的圈「不刪除、只標記」，exclude_reason 記第一個命中的規則。
狀態：AI 初稿。每條規則都要能回答「為什麼排除」，並在 docs/04 記錄排除了多少圈。
"""
from __future__ import annotations

import pandas as pd

from src.common import DRY_COMPOUNDS, LAPS_CLEAN_COLUMNS, LAPS_RAW_COLUMNS, PATHS, check_columns, get_logger

log = get_logger("clean")

# 規則代碼 → 說明（報告和資料字典直接引用這張表）
RULES = {
    "no_lap_time": "沒有單圈時間（例如退賽、計時缺漏）",
    "rain_race": "雨戰（有車手換上雨胎），乾地胎衰退不可比",
    "first_lap": "第 1 圈：起跑、滿油、車陣擁擠",
    "pit_in_lap": "進站圈：最後一段包含進維修區",
    "pit_out_lap": "出站圈：包含出維修區與暖胎",
    "track_status": "非綠旗圈（黃旗、安全車 SC、虛擬安全車 VSC、紅旗）",
    "deleted": "被大會刪除的圈（例如超出賽道界線）",
    "inaccurate": "FastF1 判定計時不可靠（IsAccurate = False）",
    "non_dry_compound": "非乾地胎（INTERMEDIATE / WET / UNKNOWN）",
    "slow_outlier": "比該車手在該站保留圈中位數慢超過門檻（例如交通、失誤）",
}


def _status_ok(status: str, allowed: set[str]) -> bool:
    # TrackStatus 是該圈經歷過的所有狀態碼串在一起，例如 "124"
    return set(str(status)) <= allowed


def apply_rules(df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    c = cfg["clean"]
    allowed = set(c["allowed_track_status"])
    df = df.copy()
    reason = pd.Series(pd.NA, index=df.index, dtype="object")

    def mark(mask, code):
        nonlocal reason
        reason = reason.mask(reason.isna() & mask, code)

    mark(df["lap_time_s"].isna(), "no_lap_time")
    if c["rain_rule"] == "wet_tyres":  # 有任何車手用了雨胎，整場才算雨戰
        wet = df["compound"].isin(["INTERMEDIATE", "WET"]).groupby([df["season"], df["round"]]).transform("any")
        mark(wet, "rain_race")
    elif c["rain_rule"] == "any_rainfall":  # 舊規則：整場有任何降雨紀錄
        mark(df["rain_any"].astype(bool), "rain_race")
    if c["exclude_first_lap"]:
        mark(df["lap_number"] == 1, "first_lap")
    mark(df["pit_in"].astype(bool), "pit_in_lap")
    mark(df["pit_out"].astype(bool), "pit_out_lap")
    mark(~df["track_status"].apply(_status_ok, allowed=allowed), "track_status")
    mark(df["deleted"].astype(bool), "deleted")
    mark(~df["is_accurate"].fillna(False).astype(bool), "inaccurate")
    mark(~df["compound"].isin(DRY_COMPOUNDS), "non_dry_compound")

    # 慢圈：用「目前仍保留」的圈算中位數，避免被 SC 圈拉高
    kept = reason.isna()
    med = df[kept].groupby(["season", "round", "driver"])["lap_time_s"].median().rename("med")
    df = df.join(med, on=["season", "round", "driver"])
    mark(df["lap_time_s"] > df["med"] * c["slow_lap_ratio"], "slow_outlier")
    df = df.drop(columns="med")

    df["exclude_reason"] = reason
    df["keep"] = reason.isna()
    return df


def main(cfg: dict) -> pd.DataFrame:
    raw = pd.read_csv(PATHS.laps_raw, dtype={"track_status": str})
    check_columns(raw, LAPS_RAW_COLUMNS, "laps_raw")
    out = apply_rules(raw, cfg)

    PATHS.processed.mkdir(parents=True, exist_ok=True)
    PATHS.tables.mkdir(parents=True, exist_ok=True)
    out[LAPS_CLEAN_COLUMNS].to_csv(PATHS.laps_clean, index=False)

    summary = (out["exclude_reason"].fillna("kept").value_counts()
               .rename_axis("reason").reset_index(name="n_laps"))
    summary["description"] = summary["reason"].map(RULES).fillna("保留")
    summary.to_csv(PATHS.exclusion_summary, index=False)
    log.info("共 %d 圈，保留 %d 圈（%.1f%%）", len(out), out["keep"].sum(), 100 * out["keep"].mean())
    for _, r in summary.iterrows():
        log.info("  %-18s %6d  %s", r["reason"], r["n_laps"], r["description"])
    return out
