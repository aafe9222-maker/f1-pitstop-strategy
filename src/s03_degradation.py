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


def usable_stints(laps: pd.DataFrame, cfg: dict) -> tuple[pd.DataFrame, str]:
    """保留的乾地胎圈、夠長的 stint；y = 圈速（有設燃油係數時加上修正）。"""
    c = cfg["degradation"]
    d = laps[laps["keep"].astype(bool) & laps["compound"].isin(DRY_COMPOUNDS)].copy()
    fuel = c.get("fuel_correction_s_per_lap")
    d["y"] = d["lap_time_s"] + (fuel or 0.0) * (d["lap_number"] - 1)
    method = ("no_fuel_ctrl" if fuel is None else f"fuel_{fuel}s_per_lap") + "+within_stint_ols+bootstrap_stint"
    d["stint_key"] = d["driver"] + "_" + d["stint"].astype(str)
    n_per_stint = d.groupby(["season", "round", "stint_key"])["y"].transform("size")
    return d[n_per_stint >= c["min_laps_per_stint"]], method


def estimate(laps: pd.DataFrame, cfg: dict, rng) -> pd.DataFrame:
    """每個 賽季×分站×配方 的衰退斜率與 bootstrap CI（s07 敏感度分析也呼叫這裡）。"""
    c = cfg["degradation"]
    d, method = usable_stints(laps, cfg)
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


CURVE_MIN_STINTS = 30   # 某一圈數的 stint 少於這個數就不畫，避免尾端只剩少數長 stint


def degradation_curve(d: pd.DataFrame, rng, n: int, level: float) -> pd.DataFrame:
    """衰退曲線：這套胎跑了 k 圈後，平均比這段 stint 的第一個有效圈慢幾秒。

    只用同一 stint 內相鄰兩圈（胎齡差 1）的圈速差，車手、車隊、賽道的差異會互相抵銷；
    第 k 圈的值 = 第 1..k 圈「平均每圈變慢多少」的累加。可能範圍以 stint 為單位重抽。
    沒扣燃油：曲線同時包含「輪胎變慢」和「油變少變快」。"""
    d = d.sort_values(["season", "round", "stint_key", "tyre_life"]).copy()
    key = d["season"].astype(str) + "_" + d["round"].astype(str) + "_" + d["stint_key"]
    g = d.groupby(key)
    d["k"] = (d["tyre_life"] - g["tyre_life"].transform("min")).astype(int)
    d["dy"] = g["y"].diff().where(g["tyre_life"].diff() == 1)
    d["key"] = key
    q = (1 - level) / 2
    rows = []
    for (season, comp), h in d.dropna(subset=["dy"]).groupby(["season", "compound"]):
        S = h.pivot_table(index="key", columns="k", values="dy", aggfunc="sum").fillna(0.0)
        C = h.pivot_table(index="key", columns="k", values="dy", aggfunc="count").fillna(0.0)
        enough = (C > 0).sum().reindex(range(1, int(C.columns.max()) + 1), fill_value=0) >= CURVE_MIN_STINTS
        K = int(enough.idxmin()) - 1 if not enough.all() else int(enough.index.max())
        if K < 1:
            continue
        cols = list(range(1, K + 1))
        S, C = S.reindex(columns=cols, fill_value=0.0).to_numpy(), C.reindex(columns=cols, fill_value=0.0).to_numpy()
        curve = np.cumsum(S.sum(0) / C.sum(0))
        W = np.zeros((n, len(S)))                       # 每次重抽中，每個 stint 被抽到幾次
        np.add.at(W, (np.repeat(np.arange(n), len(S)), rng.integers(0, len(S), size=n * len(S))), 1)
        boot = np.cumsum((W @ S) / np.where((W @ C) > 0, W @ C, np.nan), axis=1)
        lo, hi = np.nanquantile(boot, q, axis=0), np.nanquantile(boot, 1 - q, axis=0)
        rows.append({"season": season, "compound": comp, "laps_on_tyre": 0, "delta_s": 0.0,
                     "ci_low": 0.0, "ci_high": 0.0, "n_stints": int((C[:, 0] > 0).sum())})
        for i, k in enumerate(cols):
            rows.append({"season": season, "compound": comp, "laps_on_tyre": k, "delta_s": float(curve[i]),
                         "ci_low": float(lo[i]), "ci_high": float(hi[i]), "n_stints": int((C[:, i] > 0).sum())})
    out = pd.DataFrame(rows)
    assert (out.loc[out["laps_on_tyre"] == 0, "delta_s"] == 0).all() and (out["ci_low"] <= out["ci_high"] + 1e-12).all()
    return out


def main(cfg: dict) -> pd.DataFrame:
    laps = pd.read_csv(PATHS.laps_clean, dtype={"track_status": str})
    check_columns(laps, LAPS_CLEAN_COLUMNS, "laps_clean")
    rng = set_seed(cfg["seed"])
    out = estimate(laps, cfg, rng)
    fuel = cfg["degradation"].get("fuel_correction_s_per_lap")
    PATHS.tables.mkdir(parents=True, exist_ok=True)
    out.to_csv(PATHS.degradation, index=False)
    compound_pairs(out, rng, cfg["degradation"]["bootstrap_n"]).to_csv(PATHS.tables / "compound_pairs.csv", index=False)
    c = cfg["degradation"]
    degradation_curve(usable_stints(laps, cfg)[0], rng, c["bootstrap_n"], c["ci_level"]).to_csv(
        PATHS.tables / "degradation_curve.csv", index=False)
    if fuel is None:
        log.warning("尚未設定燃油修正（fuel_correction_s_per_lap = null），斜率會低估輪胎衰退")
    log.info("衰退斜率：%d 組（賽季×分站×配方）→ %s", len(out), PATHS.degradation)
    return out
