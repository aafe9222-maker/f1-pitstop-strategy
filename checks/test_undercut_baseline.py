"""s08_undercut_baseline 的小測試（合成資料）：python checks/test_undercut_baseline.py"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.s08_undercut_baseline import find_no_pit, find_overcuts  # noqa: E402

CFG = {"undercut": {"max_gap_s": 3.0, "max_response_laps": 3, "slow_pit_extra_s": 5, "dry_only": True}}


def race(times: dict, pits=(), sc_laps=()) -> pd.DataFrame:
    """times = {車手: [每圈結束時間]}；pits = [(車手, 圈)]。"""
    rows = []
    for drv, ts in times.items():
        for lap, t in enumerate(ts, start=1):
            rows.append({"season": 2024, "round": 1, "event": "Test", "driver": drv, "lap_number": lap,
                         "lap_end_time_s": t, "compound": "MEDIUM", "track_status": "4" if lap in sc_laps else "1",
                         "pit_in": (drv, lap) in pits, "pit_duration_s": 22.0 if (drv, lap) in pits else None})
    return pd.DataFrame(rows)


# overcut：LEA 第 3 圈先進站，FOL 第 4 圈才進站，第 5 圈結束時 FOL 在前 → 成功 1 次
t = {"LEA": [90, 180, 295, 385, 475, 565], "FOL": [91, 182, 273, 390, 474, 564]}
oc = find_overcuts(race(t, pits=[("LEA", 3), ("FOL", 4)]), CFG)
assert len(oc) == 1 and oc["success"].iloc[0] and oc["gap_before_s"].iloc[0] == 2.0, oc
# 同一場加安全車就不算
assert find_overcuts(race(t, pits=[("LEA", 3), ("FOL", 4)], sc_laps=[4]), CFG).empty

# no_pit：兩車都不進站，FOL 第 4 圈超車；3 圈窗口不重疊 → 起點第 1、4 圈各一次
t = {"LEA": [90, 180, 270, 360, 450, 540, 630], "FOL": [91, 181, 270.5, 359, 449, 539, 629]}
np_ = find_no_pit(race(t), CFG, 3)
assert list(np_["start_lap"]) == [1, 4] and list(np_["success"]) == [True, False], np_
# 任一車在窗口內進站就不算
assert 1 not in set(find_no_pit(race(t, pits=[("LEA", 2)]), CFG, 3)["start_lap"])
print("test_undercut_baseline OK")
