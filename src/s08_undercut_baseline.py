"""步驟 4b：undercut 的比較基準 → outputs/tables/undercut_baseline.csv

擁有者：總檢查（新增檔案，不改 B 的 s04_undercut.py；判定條件沿用 s04 和 config.yaml 的 undercut 段）

為什麼要有基準：「undercut 成功 49.5%」單看不知道算高還是低。
同樣是「後車在前車後方 3 秒內、沒有安全車、乾地胎」的情況，比較三種做法，後車最後跑到前面的比率：

  undercut  後車先進站，前車 3 圈內才進站（= s04 的結果，這裡只重新分組）
  overcut   前車先進站，後車 3 圈內才進站（後車晚進站）
  no_pit    兩台車都沒進站，經過一樣多圈數（undercut 經過圈數的中位數），後車自己在賽道上超車
            另附 no_pit_{n}laps：圈數少 1 圈、多 1 圈的敏感度

成功一律是：最後一圈結束時，後車在前車前面。
"""
from __future__ import annotations

import pandas as pd

from src.common import DRY_COMPOUNDS, LAPS_CLEAN_COLUMNS, PATHS, check_columns, get_logger
from src.s04_undercut import NEUTRAL, wilson

log = get_logger("undercut_baseline")
GAP_BINS = [0, 1, 2, 3]
GAP_LABELS = ["0–1 秒", "1–2 秒", "2–3 秒"]


def _race_tables(race: pd.DataFrame):
    t = race.pivot_table(index="lap_number", columns="driver", values="lap_end_time_s")
    dry = race.assign(d=race["compound"].isin(DRY_COMPOUNDS)).pivot_table(index="lap_number", columns="driver", values="d", aggfunc="all")
    status = race.groupby("lap_number")["track_status"].agg(lambda s: "".join(sorted(set("".join(map(str, s))))))
    pits = race[race["pit_in"].astype(bool)]
    return t, dry, status, pits


def _clean_window(status, dry, cars, first, last, dry_only) -> bool:
    """first..last 圈都沒有安全車／VSC／紅旗，且（dry_only 時）兩台車都在乾地胎上。"""
    window = "".join(status.reindex(range(first, last + 1)).fillna("").astype(str))
    if set(window) & NEUTRAL:
        return False
    return not dry_only or bool(dry.reindex(range(first, last + 1))[cars].fillna(False).all().all())


def find_overcuts(laps: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """前車在第 L 圈先進站；第 L−1 圈結束時正後方的後車差距 ≤ max_gap_s，且在 L+1～L+max_response_laps 圈進站（第 D 圈）。"""
    c = cfg["undercut"]
    rows = []
    for (season, rnd, event), race in laps.groupby(["season", "round", "event"]):
        t, dry, status, pits = _race_tables(race)
        pit_laps = pits.groupby("driver")["lap_number"].apply(sorted).to_dict()
        pit_s = dict(zip(zip(pits["driver"], pits["lap_number"]), pits["pit_duration_s"]))
        slow_limit = pits["pit_duration_s"].median() + c["slow_pit_extra_s"] if c.get("slow_pit_extra_s") is not None else None
        for leader, l_laps in pit_laps.items():
            for L in l_laps:
                if L - 1 < 1 or L - 1 not in t.index:
                    continue
                row = t.loc[L - 1].dropna()
                if leader not in row:
                    continue
                behind = row[row > row[leader]]
                if behind.empty:
                    continue
                follower = behind.idxmin()                     # 正後方那台
                gap_before = row[follower] - row[leader]
                if gap_before > c["max_gap_s"]:
                    continue
                f_pits = [d for d in pit_laps.get(follower, []) if L < d <= L + c["max_response_laps"]]
                if not f_pits:
                    continue
                D = f_pits[0]
                if D + 1 not in t.index:
                    continue
                if slow_limit is not None and max(pit_s.get((leader, L), 0), pit_s.get((follower, D), 0)) > slow_limit:
                    continue
                if not _clean_window(status, dry, [leader, follower], L - 1, D + 1, c.get("dry_only", True)):
                    continue
                tf, tl = t.at[D + 1, follower], t.at[D + 1, leader]
                if pd.isna(tf) or pd.isna(tl):
                    continue
                rows.append({"season": season, "round": rnd, "event": event, "follower": follower, "leader": leader,
                             "start_lap": L - 1, "laps_elapsed": D + 2 - L,
                             "gap_before_s": round(gap_before, 3), "success": bool(tf < tl)})
    return pd.DataFrame(rows)


def find_no_pit(laps: pd.DataFrame, cfg: dict, horizon: int) -> pd.DataFrame:
    """兩台車在第 S 圈結束時前後相鄰、差距 ≤ max_gap_s，之後 horizon 圈都沒進站；看第 S+horizon 圈結束時誰在前。
    同一對車手的窗口不重疊（取完一個就往後跳 horizon 圈），避免同一段追逐被重複計算。"""
    c = cfg["undercut"]
    rows = []
    for (season, rnd, event), race in laps.groupby(["season", "round", "event"]):
        t, dry, status, pits = _race_tables(race)
        pitted = set(zip(pits["driver"], pits["lap_number"]))
        next_free = {}                                         # (後車, 前車) → 下一個可用的起始圈
        for S in t.index:
            if S < 1 or S + horizon not in t.index:
                continue
            row = t.loc[S].dropna().sort_values()
            for leader, follower in zip(row.index[:-1], row.index[1:]):
                gap_before = row[follower] - row[leader]
                if gap_before > c["max_gap_s"] or S < next_free.get((follower, leader), 0):
                    continue
                if any((d, lap) in pitted for d in (leader, follower) for lap in range(S, S + horizon + 1)):
                    continue
                if not _clean_window(status, dry, [leader, follower], S, S + horizon, c.get("dry_only", True)):
                    continue
                tf, tl = t.at[S + horizon, follower], t.at[S + horizon, leader]
                if pd.isna(tf) or pd.isna(tl):
                    continue
                next_free[(follower, leader)] = S + horizon
                rows.append({"season": season, "round": rnd, "event": event, "follower": follower, "leader": leader,
                             "start_lap": S, "laps_elapsed": horizon,
                             "gap_before_s": round(gap_before, 3), "success": bool(tf < tl)})
    return pd.DataFrame(rows)


def summarize(named: dict[str, pd.DataFrame]) -> pd.DataFrame:
    out = []
    for scenario, df in named.items():
        df = df.assign(gap_group=pd.cut(df["gap_before_s"], GAP_BINS, labels=GAP_LABELS, include_lowest=True))
        groups = [("全部", df)] + [(lab, df[df["gap_group"] == lab]) for lab in GAP_LABELS]
        for gap_group, g in groups:
            n, k = len(g), int(g["success"].sum())
            lo, hi = wilson(k, n)
            out.append({"scenario": scenario, "gap_group": gap_group, "n": n, "successes": k,
                        "success_rate": k / n if n else float("nan"), "ci_low": lo, "ci_high": hi,
                        "laps_median": float(g["laps_elapsed"].median()) if n else float("nan")})
    return pd.DataFrame(out)


def main(cfg: dict) -> pd.DataFrame:
    laps = pd.read_csv(PATHS.laps_clean, dtype={"track_status": str})
    check_columns(laps, LAPS_CLEAN_COLUMNS, "laps_clean")
    uc = pd.read_csv(PATHS.undercut)
    uc_elapsed = uc["defender_pit_lap"] - uc["attacker_pit_lap"] + 2
    horizon = int(uc_elapsed.median())                          # no_pit 經過的圈數，對齊 undercut 的中位數
    oc = find_overcuts(laps, cfg)
    named = {"undercut": uc[["gap_before_s", "success"]].assign(laps_elapsed=uc_elapsed), "overcut": oc,
             "no_pit": find_no_pit(laps, cfg, horizon)}
    for h in (horizon - 1, horizon + 1):                        # 敏感度：圈數少 1 圈、多 1 圈
        named[f"no_pit_{h}laps"] = find_no_pit(laps, cfg, h)
    out = summarize(named)
    out.to_csv(PATHS.tables / "undercut_baseline.csv", index=False)
    allrow = out[out["gap_group"] == "全部"].set_index("scenario")
    log.info("比較基準（後車最後在前面的比率）：%s；no_pit 主情境 %d 圈",
             "、".join(f"{s} {r.success_rate:.1%}（{r.n} 次）" for s, r in allrow.iterrows()), horizon)
    return out
