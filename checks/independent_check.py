# 獨立第二實作：交叉檢查輪胎衰退斜率與 undercut 偵測（未讀原始程式碼）
# 用法：在專案根目錄執行 .venv\Scripts\python.exe checks/independent_check.py
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
laps = pd.read_csv(ROOT / "data/processed/laps_clean.csv", dtype={"track_status": str})
cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))["undercut"]
lines = []


def say(s=""):
    print(s)
    lines.append(s)


def as_bool(s):
    # CSV 讀回的布林欄可能是字串
    return s.astype(str).str.lower().isin(["true", "1", "1.0"])


for c in ["keep", "pit_in"]:
    laps[c] = as_bool(laps[c])

# ---------- A：衰退斜率 ----------
STINT = ["season", "round", "driver", "stint"]
d = laps[laps["keep"] & laps["compound"].isin(["SOFT", "MEDIUM", "HARD"])].copy()
d = d[d.groupby(STINT)["lap_time_s"].transform("size") >= 5]
# stint 內去平均
d["x"] = d["tyre_life"] - d.groupby(STINT)["tyre_life"].transform("mean")
d["y"] = d["lap_time_s"] - d.groupby(STINT)["lap_time_s"].transform("mean")
d["xy"], d["xx"] = d["x"] * d["y"], d["x"] * d["x"]
g = d.groupby(["season", "round", "compound"])
mine_a = pd.DataFrame({
    "slope": g["xy"].sum() / g["xx"].sum(),
    "n_laps": g.size(),
    "n_stints": g.apply(lambda t: t[["driver", "stint"]].drop_duplicates().shape[0]),
}).reset_index()

theirs_a = pd.read_csv(ROOT / "outputs/tables/degradation.csv")
ma = mine_a.merge(theirs_a, on=["season", "round", "compound"], how="outer", indicator=True)
both = ma[ma["_merge"] == "both"]
n_laps_ok = (both["n_laps_x"] == both["n_laps_y"]).sum()
n_st_ok = (both["n_stints_x"] == both["n_stints_y"]).sum()
max_diff = (both["slope"] - both["slope_s_per_lap"]).abs().max()

# ---------- B：undercut ----------
MAX_GAP, MAX_RESP = cfg["max_gap_s"], cfg["max_response_laps"]
GAIN, SLOW = cfg["gain_threshold_s"], cfg["slow_pit_extra_s"]
DRY_ONLY = cfg.get("dry_only", False)
rows = []
for (season, rnd), r in laps.groupby(["season", "round"]):
    t = r.set_index(["driver", "lap_number"])["lap_end_time_s"]
    # 乾地胎的 (車手, 圈)；缺列視為非乾地
    dry = set(map(tuple, r.loc[r["compound"].isin(["SOFT", "MEDIUM", "HARD"]), ["driver", "lap_number"]].values))
    dur = r.set_index(["driver", "lap_number"])["pit_duration_s"]
    pits = r[r["pit_in"]]
    med = pits["pit_duration_s"].median()
    max_lap = r["lap_number"].max()
    neutral_laps = set(r.loc[r["track_status"].fillna("").str.contains("[456]"), "lap_number"])
    for _, p in pits.iterrows():
        a, L = p["driver"], int(p["lap_number"])
        if L - 1 < 1 or pd.isna(t.get((a, L - 1))):
            continue
        ta = t[(a, L - 1)]
        prev = r[(r["lap_number"] == L - 1) & r["lap_end_time_s"].notna() & (r["lap_end_time_s"] < ta)]
        if prev.empty:
            continue
        dfd = prev.loc[prev["lap_end_time_s"].idxmax()]
        dname, gap_before = dfd["driver"], ta - dfd["lap_end_time_s"]
        if gap_before > MAX_GAP:
            continue
        dp = pits[(pits["driver"] == dname) & (pits["lap_number"] > L) & (pits["lap_number"] <= L + MAX_RESP)]
        if dp.empty:
            continue
        D = int(dp["lap_number"].min())
        if D + 1 > max_lap:
            continue
        if SLOW is not None:
            worst = max(np.nan_to_num(dur.get((a, L), 0)), np.nan_to_num(dur.get((dname, D), 0)))
            if worst > med + SLOW:
                continue
        if DRY_ONLY and not all((x, k) in dry for x in (a, dname) for k in range(L - 1, D + 2)):
            continue
        if neutral_laps & set(range(L - 1, D + 2)):
            continue
        ta2, td2 = t.get((a, D + 1)), t.get((dname, D + 1))
        if pd.isna(ta2) or pd.isna(td2):
            continue
        gap_after = ta2 - td2
        rows.append(dict(season=season, round=rnd, attacker=a, defender=dname, attacker_pit_lap=L,
                         defender_pit_lap=D, gap_before_s=gap_before, gap_after_s=gap_after,
                         success=gap_after < 0, success_gain=(gap_before - gap_after) > GAIN))
mine_b = pd.DataFrame(rows)
theirs_b = pd.read_csv(ROOT / "outputs/tables/undercut.csv")
for c in ["success", "success_gain"]:
    theirs_b[c] = as_bool(theirs_b[c])
KEY = ["season", "round", "attacker", "attacker_pit_lap"]
mb = mine_b.merge(theirs_b, on=KEY, how="outer", indicator=True, suffixes=("_m", "_t"))
mb_both = mb[mb["_merge"] == "both"]

# 自我檢查：兩邊至少要有重疊
assert len(mb_both) > 0 and len(both) > 0

say("# 獨立交叉檢查結果")
say()
say("日期：2026-12-12")
say("本腳本 checks/independent_check.py 在未閱讀原始程式碼（src/、run_all.py）的情況下，只依文字定義撰寫。")
say()
say("## A. 輪胎衰退斜率")
say(f"- 我的組數：{len(mine_a)}；原表組數：{len(theirs_a)}；兩邊都有：{len(both)}")
say(f"- n_laps 完全相同：{n_laps_ok}/{len(both)}")
say(f"- n_stints 完全相同：{n_st_ok}/{len(both)}")
say(f"- 斜率最大絕對差：{max_diff:.3g} 秒/圈")
say()
say("## B. Undercut 偵測")
say(f"- 門檻：max_gap_s={MAX_GAP}、max_response_laps={MAX_RESP}、gain_threshold_s={GAIN}、slow_pit_extra_s={SLOW}、dry_only={DRY_ONLY}")
say(f"- 我的筆數：{len(mine_b)}；原表筆數：{len(theirs_b)}")
say(f"- 兩邊都有：{len(mb_both)}；只有我有：{(mb['_merge'] == 'left_only').sum()}；只有原表有：{(mb['_merge'] == 'right_only').sum()}")
say(f"- 配對中 success 一致：{(mb_both['success_m'] == mb_both['success_t']).sum()}/{len(mb_both)}；"
    f"success_gain 一致：{(mb_both['success_gain_m'] == mb_both['success_gain_t']).sum()}/{len(mb_both)}")
diff = mb_both[(mb_both["defender_m"] != mb_both["defender_t"]) | (mb_both["defender_pit_lap_m"] != mb_both["defender_pit_lap_t"])
               | ((mb_both["gap_before_s_m"] - mb_both["gap_before_s_t"]).abs() > 1e-6)
               | ((mb_both["gap_after_s_m"] - mb_both["gap_after_s_t"]).abs() > 1e-6)
               | (mb_both["success_m"] != mb_both["success_t"])]
say(f"- 配對中欄位不一致（defender、防守進站圈、差距或 success）：{len(diff)}")
odd = mb[mb["_merge"] != "both"].head(10)
if len(odd) or len(diff):
    say()
    say("不一致的列（最多 10 筆）：")
    for _, x in pd.concat([odd, diff]).head(10).iterrows():
        say(f"- {x['season']} R{x['round']} {x['attacker']} 第 {x['attacker_pit_lap']} 圈：{x['_merge']}")

(ROOT / "checks/independent_check_result.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
