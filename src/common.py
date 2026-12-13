"""共用設定：路徑、設定檔、紀錄、隨機種子、介面契約欄位。

擁有者：共同（改之前先告知對方）。
欄位清單必須和 team/INTERFACES.md 一致。
"""
from __future__ import annotations

import logging
import random
from pathlib import Path

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]


class PATHS:
    cache = ROOT / "data" / "cache"            # FastF1 快取（不進 git）
    interim = ROOT / "data" / "interim"        # laps_raw.csv（不進 git）
    processed = ROOT / "data" / "processed"    # laps_clean.csv（不進 git）
    tables = ROOT / "outputs" / "tables"
    figures = ROOT / "outputs" / "figures"
    logs = ROOT / "outputs" / "logs"

    laps_raw = interim / "laps_raw.csv"
    laps_clean = processed / "laps_clean.csv"
    degradation = tables / "degradation.csv"
    undercut = tables / "undercut.csv"
    exclusion_summary = tables / "exclusion_summary.csv"
    key_numbers = ROOT / "outputs" / "key_numbers.json"


# ---- 介面契約（team/INTERFACES.md 的程式版）----
LAPS_RAW_COLUMNS = [
    "season", "round", "event", "driver", "team", "lap_number", "lap_time_s",
    "lap_end_time_s", "stint", "compound", "tyre_life", "fresh_tyre",
    "track_status", "is_accurate", "deleted", "pit_in", "pit_out", "pit_duration_s",
    "position", "rain_any",
]
LAPS_CLEAN_COLUMNS = LAPS_RAW_COLUMNS + ["keep", "exclude_reason"]
DEGRADATION_COLUMNS = [
    "season", "round", "event", "compound", "slope_s_per_lap", "ci_low",
    "ci_high", "n_laps", "n_stints", "method",
]
UNDERCUT_COLUMNS = [
    "season", "round", "event", "attacker", "defender", "attacker_pit_lap",
    "defender_pit_lap", "gap_before_s", "gap_after_s", "gap_change_s", "success",
    "success_gain",
]
DRY_COMPOUNDS = ["SOFT", "MEDIUM", "HARD"]


def load_config(path: Path | None = None) -> dict:
    path = path or ROOT / "config.yaml"
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def set_seed(seed: int) -> np.random.Generator:
    random.seed(seed)
    np.random.seed(seed)
    return np.random.default_rng(seed)


def get_logger(name: str) -> logging.Logger:
    """同時輸出到畫面與 outputs/logs/run.log（四件必做事之「紀錄」）。"""
    PATHS.logs.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(name)
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        fmt = logging.Formatter("%(asctime)s [%(name)s] %(levelname)s %(message)s")
        for h in (logging.StreamHandler(), logging.FileHandler(PATHS.logs / "run.log", encoding="utf-8")):
            h.setFormatter(fmt)
            logger.addHandler(h)
    return logger


def check_columns(df, expected: list[str], where: str) -> None:
    """違反介面契約時直接報錯，避免 A、B 之間默默對不上。"""
    missing = [c for c in expected if c not in df.columns]
    if missing:
        raise ValueError(f"{where} 缺少契約欄位：{missing}（見 team/INTERFACES.md）")
