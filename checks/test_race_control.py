"""lap_status_from_race_control 的小測試：python checks/test_race_control.py"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.s01_fetch_openf1 import lap_status_from_race_control  # noqa: E402

rc = pd.DataFrame([
    {"date": "1", "lap_number": 30, "message": "VIRTUAL SAFETY CAR DEPLOYED", "flag": None},
    {"date": "2", "lap_number": 32, "message": "SAFETY CAR DEPLOYED", "flag": None},
    {"date": "3", "lap_number": 35, "message": "SAFETY CAR IN THIS LAP", "flag": None},
])
st = lap_status_from_race_control(rc, 50)
assert st[29] == "1" and st[30] == "6" and st[32] == "46" and st[35] == "4" and st[36] == "4", st
assert st[37] == "1" and st[50] == "1", "VSC 轉 SC 之後，VSC 不能延續到比賽結束"
print("test_race_control OK")
