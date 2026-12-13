"""步驟 4：undercut（提前進站搶位）分析 → outputs/tables/undercut.csv、undercut_by_event.csv

擁有者：B（A 負責挑 3 次 undercut 對照比賽報導驗收）
狀態：AI 初稿的「基準版」定義。B 要能為每個門檻辯護，或改成自己的定義，並寫進 team/INTERFACES.md 第 4 節。

━━ 基準版定義 ━━
嘗試：攻擊者在第 L 圈進站（pit_in），且第 L−1 圈結束時，
      ① 防守者是攻擊者「路面上正前方」那台車（同一圈中完成時間比攻擊者早、最接近的那台）
      ② 差距 ≤ undercut.max_gap_s 秒
      ③ 防守者在第 L+1 ~ L+max_response_laps 圈內也進站（第 D 圈）
      ④ 從 L−1 到 D+1 圈都沒有安全車／虛擬安全車／紅旗（避免「便宜進站」混進來）
      ⑤ 這段期間兩人都用乾地胎（undercut.dry_only；換雨胎的進站是天氣決定的）
      ⑥ 兩人的進站時間都沒有比該站中位數慢超過 undercut.slow_pit_extra_s 秒
成功（主判準 success）：第 D+1 圈（防守者出站圈）結束時，攻擊者已在防守者前面。
成功（替代判準 success_gain）：差距縮小超過 undercut.gain_threshold_s 秒（不一定超車）。
兩個判準的結論若不同，要在報告中說明 → 這就是穩健性檢查。
"""
from __future__ import annotations

import math

import pandas as pd

from src.common import DRY_COMPOUNDS, LAPS_CLEAN_COLUMNS, PATHS, UNDERCUT_COLUMNS, check_columns, get_logger

log = get_logger("undercut")
NEUTRAL = set("456")  # 4 = SC、5 = 紅旗、6 = VSC（7 = VSC 結束，FastF1 才有）


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """成功率的 Wilson 95% 信賴區間（小樣本比常態近似可靠）。"""
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def find_undercuts(laps: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    c = cfg["undercut"]
    rows = []
    for (season, rnd, event), race in laps.groupby(["season", "round", "event"]):
        t = race.pivot_table(index="lap_number", columns="driver", values="lap_end_time_s")
        dry = race.assign(d=race["compound"].isin(DRY_COMPOUNDS)).pivot_table(index="lap_number", columns="driver", values="d", aggfunc="all")
        status = race.groupby("lap_number")["track_status"].agg(lambda s: "".join(sorted(set("".join(map(str, s))))))
        pits = race[race["pit_in"].astype(bool)]
        pit_laps = pits.groupby("driver")["lap_number"].apply(sorted).to_dict()
        pit_s = dict(zip(zip(pits["driver"], pits["lap_number"]), pits["pit_duration_s"]))
        slow_limit = pits["pit_duration_s"].median() + c["slow_pit_extra_s"] if c.get("slow_pit_extra_s") is not None else None

        for attacker, a_laps in pit_laps.items():
            for L in a_laps:
                if L - 1 not in t.index or L - 1 < 1:
                    continue
                row = t.loc[L - 1].dropna()
                if attacker not in row:
                    continue
                ahead = row[row < row[attacker]]
                if ahead.empty:
                    continue
                defender = ahead.idxmax()                      # 正前方那台
                gap_before = row[attacker] - row[defender]
                if gap_before > c["max_gap_s"]:
                    continue
                d_pits = [d for d in pit_laps.get(defender, []) if L < d <= L + c["max_response_laps"]]
                if not d_pits:
                    continue
                D = d_pits[0]
                if D + 1 not in t.index:
                    continue
                if slow_limit is not None and max(pit_s.get((attacker, L), 0), pit_s.get((defender, D), 0)) > slow_limit:
                    continue  # 慢進站（例：卡輪胎）不算正常的 undercut 嘗試
                if c.get("dry_only", True) and not dry.reindex(range(L - 1, D + 2))[[attacker, defender]].fillna(False).all().all():
                    continue  # 換雨胎／從雨胎換回乾胎的進站是天氣決定的，不是 undercut
                window = "".join(status.reindex(range(L - 1, D + 2)).fillna("").astype(str))
                if set(window) & NEUTRAL:
                    continue
                ta, td = t.at[D + 1, attacker], t.at[D + 1, defender]
                if pd.isna(ta) or pd.isna(td):
                    continue
                gap_after = ta - td                             # 負數 = 攻擊者已在前面
                rows.append({
                    "season": season, "round": rnd, "event": event,
                    "attacker": attacker, "defender": defender,
                    "attacker_pit_lap": L, "defender_pit_lap": D,
                    "gap_before_s": round(gap_before, 3), "gap_after_s": round(gap_after, 3),
                    "gap_change_s": round(gap_after - gap_before, 3),
                    "success": bool(gap_after < 0),
                    "success_gain": bool(gap_before - gap_after > c["gain_threshold_s"]),
                })
    return pd.DataFrame(rows, columns=UNDERCUT_COLUMNS)


def summarize(uc: pd.DataFrame) -> pd.DataFrame:
    out = []
    for keys, g in list(uc.groupby(["season", "event"])) + [(("全部", "全部"), uc)]:
        n, k, k2 = len(g), int(g["success"].sum()), int(g["success_gain"].sum())
        lo, hi = wilson(k, n)
        out.append({"season": keys[0], "event": keys[1], "n_attempts": n,
                    "success_rate": k / n if n else math.nan, "ci_low": lo, "ci_high": hi,
                    "success_gain_rate": k2 / n if n else math.nan,
                    "small_sample": n < 5})
    return pd.DataFrame(out)


def main(cfg: dict) -> pd.DataFrame:
    laps = pd.read_csv(PATHS.laps_clean, dtype={"track_status": str})
    check_columns(laps, LAPS_CLEAN_COLUMNS, "laps_clean")
    # 注意：undercut 用「全部圈」（包含被排除的進站圈），因為要看進站前後的差距
    out = find_undercuts(laps, cfg)
    PATHS.tables.mkdir(parents=True, exist_ok=True)
    out.to_csv(PATHS.undercut, index=False)
    summarize(out).to_csv(PATHS.tables / "undercut_by_event.csv", index=False)
    if out.empty:
        log.warning("沒有找到符合定義的 undercut 嘗試")
    else:
        lo, hi = wilson(int(out["success"].sum()), len(out))
        log.info("undercut 嘗試 %d 次；主判準成功率 %.1f%%（95%% CI %.1f–%.1f%%）；替代判準 %.1f%%",
                 len(out), 100 * out["success"].mean(), 100 * lo, 100 * hi, 100 * out["success_gain"].mean())
    return out
