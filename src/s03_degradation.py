"""步驟 3：估計各輪胎配方的圈速衰退斜率 → outputs/tables/degradation.csv

擁有者：B（A 負責用 Excel 手算一個 stint 驗收）
狀態：AI 初稿的「基準版」，讓流程能先跑通。B 要把它改成自己能辯護的方法。

━━ 方法重點（答辯一定會被問）━━
同一個 stint 內，胎齡（tyre_life）和圈數（lap_number）每圈都同時 +1，
兩者在 stint 內「完全共線」——光靠資料本身分不開「輪胎變慢」和「燃油變輕變快」。
所以燃油影響只能用外部假設修正：
    corrected_time = lap_time_s + fuel_correction_s_per_lap × (lap_number − 1)
config.yaml 的 degradation.fuel_correction_s_per_lap：
    - null → 不修正（method 會標 no_fuel_ctrl），此時斜率 = 輪胎衰退 − 燃油減輕效果，會「低估」衰退
    - 數值 → B 必須在 docs/05 引用出處，並做敏感度分析（換幾個數值看結論變不變）

基準版作法：每個 stint 先減去自己的平均（去掉車手、車隊、賽道狀況差異），
再把所有 stint 合在一起對胎齡做回歸；信賴區間用「以 stint 為單位重抽」的 bootstrap
（同一 stint 內的圈不是獨立樣本，不能以單圈重抽）。
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.common import DEGRADATION_COLUMNS, DRY_COMPOUNDS, LAPS_CLEAN_COLUMNS, PATHS, check_columns, get_logger, set_seed

log = get_logger("degradation")


def stint_sums(df: pd.DataFrame) -> pd.DataFrame:
    """每個 stint 的 Sxx、Sxy（先在 stint 內去平均）。合併斜率 = ΣSxy / ΣSxx。"""
    x = df["tyre_life"] - df.groupby("stint_key")["tyre_life"].transform("mean")
    y = df["y"] - df.groupby("stint_key")["y"].transform("mean")
    return pd.DataFrame({"sxx": x * x, "sxy": x * y, "stint_key": df["stint_key"]}).groupby("stint_key").sum()


def within_stint_slope(sums: pd.DataFrame) -> float:
    denom = float(sums["sxx"].sum())
    return float(sums["sxy"].sum() / denom) if denom > 0 else np.nan


def bootstrap_ci(sums: pd.DataFrame, rng, n: int, level: float) -> tuple[float, float]:
    k = len(sums)
    if k < 3:
        return (np.nan, np.nan)
    sxx, sxy = sums["sxx"].to_numpy(), sums["sxy"].to_numpy()
    idx = rng.integers(0, k, size=(n, k))           # 以 stint 為單位重抽
    den = sxx[idx].sum(axis=1)
    slopes = np.where(den > 0, sxy[idx].sum(axis=1) / np.where(den > 0, den, 1), np.nan)
    a = (1 - level) / 2
    lo, hi = np.nanquantile(slopes, [a, 1 - a])
    return float(lo), float(hi)


def estimate(laps: pd.DataFrame, cfg: dict, rng) -> pd.DataFrame:
    """每個 賽季×分站×配方 的衰退斜率與 bootstrap CI（s07 敏感度分析也呼叫這裡）。"""
    c = cfg["degradation"]
    d = laps[laps["keep"].astype(bool) & laps["compound"].isin(DRY_COMPOUNDS)].copy()
    fuel = c.get("fuel_correction_s_per_lap")
    d["y"] = d["lap_time_s"] + (fuel or 0.0) * (d["lap_number"] - 1)
    method = ("no_fuel_ctrl" if fuel is None else f"fuel_{fuel}s_per_lap") + "+within_stint_ols+bootstrap_stint"
    d["stint_key"] = d["driver"] + "_" + d["stint"].astype(str)
    n_per_stint = d.groupby(["season", "round", "stint_key"])["y"].transform("size")
    d = d[n_per_stint >= c["min_laps_per_stint"]]

    rows = []
    for (season, rnd, event, comp), g in d.groupby(["season", "round", "event", "compound"]):
        sums = stint_sums(g)
        lo, hi = bootstrap_ci(sums, rng, c["bootstrap_n"], c["ci_level"])
        rows.append({
            "season": season, "round": rnd, "event": event, "compound": comp,
            "slope_s_per_lap": within_stint_slope(sums), "ci_low": lo, "ci_high": hi,
            "n_laps": len(g), "n_stints": g["stint_key"].nunique(), "method": method,
        })
    return pd.DataFrame(rows, columns=DEGRADATION_COLUMNS)


PAIRS = [("SOFT", "HARD"), ("SOFT", "MEDIUM"), ("MEDIUM", "HARD")]


def compound_pairs(deg: pd.DataFrame, rng, n: int = 1000, level: float = 0.95) -> pd.DataFrame:
    """同一站兩種胎的斜率差（例：軟−硬），每季取中位數，以「站」為單位 bootstrap。
    燃油修正對三種胎加上同一個數，相減後抵銷，所以這個差不受燃油係數影響。"""
    wide = deg.pivot_table(index=["season", "round"], columns="compound", values="slope_s_per_lap")
    rows = []
    for a, b in PAIRS:
        if a not in wide or b not in wide:
            continue
        for season, diff in (wide[a] - wide[b]).dropna().groupby(level="season"):
            v = diff.to_numpy()
            boot = np.median(v[rng.integers(0, len(v), size=(n, len(v)))], axis=1)
            q = (1 - level) / 2
            rows.append({"season": season, "pair": f"{a}-{b}", "median_diff_s_per_lap": float(np.median(v)),
                         "ci_low": float(np.quantile(boot, q)), "ci_high": float(np.quantile(boot, 1 - q)),
                         "n_events": len(v)})
    return pd.DataFrame(rows)


def main(cfg: dict) -> pd.DataFrame:
    laps = pd.read_csv(PATHS.laps_clean, dtype={"track_status": str})
    check_columns(laps, LAPS_CLEAN_COLUMNS, "laps_clean")
    rng = set_seed(cfg["seed"])
    out = estimate(laps, cfg, rng)
    fuel = cfg["degradation"].get("fuel_correction_s_per_lap")
    PATHS.tables.mkdir(parents=True, exist_ok=True)
    out.to_csv(PATHS.degradation, index=False)
    compound_pairs(out, rng, cfg["degradation"]["bootstrap_n"]).to_csv(PATHS.tables / "compound_pairs.csv", index=False)
    if fuel is None:
        log.warning("尚未設定燃油修正（fuel_correction_s_per_lap = null），斜率會低估輪胎衰退")
    log.info("衰退斜率：%d 組（賽季×分站×配方）→ %s", len(out), PATHS.degradation)
    return out
