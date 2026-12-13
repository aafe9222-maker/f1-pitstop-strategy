"""步驟 1（OpenF1 版）：用 OpenF1 API 下載正賽逐圈資料 → data/interim/laps_raw.csv

擁有者：A
為什麼有這個檔：2026-11-28 實測 FastF1 需要 F1TV 付費訂閱，改用 OpenF1（https://openf1.org）。
四件必做事：
  節流 —— 每個請求之間暫停 config.openf1.throttle_seconds 秒（OpenF1 免費版有請求頻率上限，A 需查官方文件確認數字）
  重試 —— HTTP 429／5xx 時等待後重試
  快取 —— 每個 API 回應存成 data/cache/openf1/<endpoint>_<參數>.json，重跑不重複下載
  紀錄 —— outputs/logs/run.log
狀態：AI 初稿。下面「和 FastF1 的差異」每一點都要 A 查 OpenF1 文件確認，並寫進 docs/03 資料字典。

━━ 和 FastF1 欄位的差異（OpenF1 沒有直接對應的欄位，用推算的）━━
- track_status：OpenF1 沒有逐圈狀態碼。這裡從 race_control 訊息推算：
    安全車出動 → 收車那圈，標 "4"；虛擬安全車出動 → 結束那圈，標 "6"；紅旗 → "5"；黃旗 → "2"。
  race_control 的 lap_number 是「領先者」的圈數，被套圈的車會有 1 圈誤差 → 這是限制，要寫進報告。
- tyre_life：tyre_age_at_start + (本圈 − 該 stint 第一圈) + 1，和 FastF1「含本圈」的算法對齊（需查證）。
- is_accurate：OpenF1 沒有，暫以「有單圈時間」代替。
- deleted：從 race_control 訊息「CAR 44 (HAM) TIME ... DELETED ... LAP 23」解析。
"""
from __future__ import annotations

import json
import re
import time

import pandas as pd
import requests

from src.common import LAPS_RAW_COLUMNS, PATHS, check_columns, get_logger

log = get_logger("fetch_openf1")
BASE = "https://api.openf1.org/v1"


class OpenF1:
    def __init__(self, cfg: dict, offline: bool = False):
        self.c = cfg["openf1"]
        self.offline = offline
        self.dir = PATHS.cache / "openf1"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.n_requests = 0

    def get(self, endpoint: str, **params) -> list[dict]:
        key = "_".join([endpoint] + [f"{k}-{v}" for k, v in sorted(params.items())])
        path = self.dir / f"{key}.json"
        if path.exists():                                   # 快取
            return json.loads(path.read_text(encoding="utf-8"))
        if self.offline:
            raise FileNotFoundError(f"離線模式但快取中沒有 {path.name}")
        for attempt in range(1, self.c["max_retries"] + 1):  # 重試
            time.sleep(self.c["throttle_seconds"])           # 節流
            r = requests.get(f"{BASE}/{endpoint}", params=params, timeout=60)
            self.n_requests += 1
            if r.status_code == 200:
                data = r.json()
                path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                return data
            if r.status_code == 404:                         # OpenF1 查無資料時回 404
                path.write_text("[]", encoding="utf-8")
                return []
            log.warning("%s %s → HTTP %s（第 %d 次）：%s", endpoint, params, r.status_code, attempt, r.text[:200])
            if r.status_code == 401:
                raise RuntimeError(
                    "OpenF1 回 401。若訊息是 'Live F1 session in progress'，代表正在直播，"
                    "免費版暫停開放歷史資料，等直播結束再跑一次即可（已下載的部分都在快取裡）。")
            time.sleep(self.c["retry_wait_seconds"] * attempt)
        raise RuntimeError(f"{endpoint} {params} 重試 {self.c['max_retries']} 次仍失敗")


DELETED_RE = re.compile(r"CAR (\d+).*DELETED.*LAP (\d+)", re.I)


def lap_status_from_race_control(rc: pd.DataFrame, max_lap: int) -> dict[int, str]:
    """回傳 {圈數: 狀態碼字串}。綠旗圈為 "1"。"""
    status = {lap: set() for lap in range(1, max_lap + 1)}
    if rc.empty:
        return {lap: "1" for lap in status}
    rc = rc.sort_values("date")
    sc_start = vsc_start = None
    for _, m in rc.iterrows():
        lap = m.get("lap_number")
        if pd.isna(lap):
            continue
        lap = int(lap)
        msg = str(m.get("message", "")).upper()
        flag = str(m.get("flag", "")).upper()
        if "VIRTUAL SAFETY CAR DEPLOYED" in msg:
            vsc_start = lap
        elif "VIRTUAL SAFETY CAR ENDING" in msg and vsc_start is not None:
            for x in range(vsc_start, lap + 1):
                status.setdefault(x, set()).add("6")
            vsc_start = None
        elif "SAFETY CAR DEPLOYED" in msg:
            if vsc_start is not None:  # VSC 直接轉成 SC 時不會有 VSC ENDING 訊息
                for x in range(vsc_start, lap + 1):
                    status.setdefault(x, set()).add("6")
                vsc_start = None
            sc_start = lap
        elif "SAFETY CAR IN THIS LAP" in msg and sc_start is not None:
            for x in range(sc_start, lap + 2):  # +1 圈：重新起跑那圈仍明顯偏慢（subagent 審查 2026-12-13）
                status.setdefault(x, set()).add("4")
            sc_start = None
        if flag == "RED":
            status.setdefault(lap, set()).add("5")
        elif flag in ("YELLOW", "DOUBLE YELLOW"):
            status.setdefault(lap, set()).add("2")
    for start, code in ((sc_start, "4"), (vsc_start, "6")):   # 沒有結束訊息就延續到最後
        if start is not None:
            for x in range(start, max_lap + 1):
                status.setdefault(x, set()).add(code)
    return {lap: ("1" if not s else "".join(sorted(s))) for lap, s in status.items()}


def race_frame(api: OpenF1, season: int, round_no: int, sess: dict) -> pd.DataFrame:
    sk = sess["session_key"]
    laps = pd.DataFrame(api.get("laps", session_key=sk))
    if laps.empty:
        log.warning("%s R%02d 沒有逐圈資料，跳過", season, round_no)
        return pd.DataFrame(columns=LAPS_RAW_COLUMNS)
    drivers = pd.DataFrame(api.get("drivers", session_key=sk)).drop_duplicates("driver_number")
    stints = pd.DataFrame(api.get("stints", session_key=sk))
    pits = pd.DataFrame(api.get("pit", session_key=sk))
    rc = pd.DataFrame(api.get("race_control", session_key=sk))
    weather = pd.DataFrame(api.get("weather", session_key=sk))

    t0 = pd.to_datetime(sess["date_start"], utc=True)
    laps["start"] = pd.to_datetime(laps["date_start"], utc=True, format="ISO8601")
    laps["lap_end_time_s"] = (laps["start"] - t0).dt.total_seconds() + laps["lap_duration"]

    # 輪胎：把每個 stint 展開到每一圈
    rows = []
    for _, s in stints.iterrows():
        if pd.isna(s["lap_start"]) or pd.isna(s["lap_end"]):
            continue
        for lap in range(int(s["lap_start"]), int(s["lap_end"]) + 1):
            age0 = s.get("tyre_age_at_start")
            rows.append({"driver_number": s["driver_number"], "lap_number": lap,
                         "stint": s["stint_number"], "compound": s.get("compound") or "UNKNOWN",
                         "tyre_life": (age0 if pd.notna(age0) else float("nan")) + lap - s["lap_start"] + 1,
                         "fresh_tyre": age0 == 0 if pd.notna(age0) else pd.NA})
    tyres = pd.DataFrame(rows).drop_duplicates(["driver_number", "lap_number"], keep="last")
    df = laps.merge(tyres, on=["driver_number", "lap_number"], how="left")
    df = df.merge(drivers[["driver_number", "name_acronym", "team_name"]], on="driver_number", how="left")

    pit_dur = {} if pits.empty else {(d, l): s for d, l, s in zip(pits["driver_number"], pits["lap_number"], pits["pit_duration"])}
    keys = list(zip(df["driver_number"], df["lap_number"]))
    df["pit_in"] = [k in pit_dur for k in keys]
    df["pit_duration_s"] = [pit_dur.get(k) for k in keys]  # OpenF1 pit_duration：進出維修區道的總秒數

    deleted = set()
    for msg in rc.get("message", pd.Series(dtype=str)).astype(str):
        m = DELETED_RE.search(msg)
        if m:
            deleted.add((int(m.group(1)), int(m.group(2))))
    status = lap_status_from_race_control(rc, int(df["lap_number"].max()))

    # 名次：同一圈依完成時間排序（OpenF1 的 position 是時間序列，這裡用圈完成時間推算，需查證）
    df["position"] = df.groupby("lap_number")["lap_end_time_s"].rank(method="first")

    rain = bool(weather["rainfall"].fillna(0).astype(float).gt(0).any()) if "rainfall" in weather else False
    out = pd.DataFrame({
        "season": season, "round": round_no, "event": sess.get("_event", ""),
        "driver": df["name_acronym"], "team": df["team_name"],
        "lap_number": df["lap_number"], "lap_time_s": df["lap_duration"],
        "lap_end_time_s": df["lap_end_time_s"], "stint": df["stint"],
        "compound": df["compound"].fillna("UNKNOWN").str.upper(), "tyre_life": df["tyre_life"],
        "fresh_tyre": df["fresh_tyre"], "track_status": df["lap_number"].map(status).fillna("1"),
        "is_accurate": df["lap_duration"].notna(),
        "deleted": [(int(d), int(l)) in deleted for d, l in zip(df["driver_number"], df["lap_number"])],
        "pit_in": df["pit_in"], "pit_out": df["is_pit_out_lap"].fillna(False).astype(bool),
        "pit_duration_s": df["pit_duration_s"],
        "position": df["position"], "rain_any": rain,
    })
    return out


def main(cfg: dict, quick: bool = False, offline: bool = False) -> pd.DataFrame:
    PATHS.interim.mkdir(parents=True, exist_ok=True)
    api = OpenF1(cfg, offline=offline)
    t_start = time.time()

    targets = []
    seasons = [cfg["quick"]["season"]] if quick else cfg["seasons"]
    for season in seasons:
        meetings = {m["meeting_key"]: m for m in api.get("meetings", year=season)}
        races = sorted(api.get("sessions", year=season, session_name="Race"), key=lambda s: s["date_start"])
        for round_no, s in enumerate(races, 1):   # 依日期排序推算分站序號（需和官方賽程核對）
            m = meetings.get(s["meeting_key"], {})
            s["_event"] = m.get("meeting_name") or s.get("location", "")
            targets.append((season, round_no, s))
    if quick:
        targets = [t for t in targets if t[1] == cfg["quick"]["round"]]
    elif cfg["rounds"] != "all":
        targets = [t for t in targets if t[1] in cfg["rounds"]]

    frames = []
    for i, (season, round_no, sess) in enumerate(targets, 1):
        df = race_frame(api, season, round_no, sess)
        log.info("[%d/%d] %s R%02d %s：%d 圈", i, len(targets), season, round_no, sess["_event"], len(df))
        frames.append(df)

    out = pd.concat(frames, ignore_index=True)
    check_columns(out, LAPS_RAW_COLUMNS, "laps_raw")
    out[LAPS_RAW_COLUMNS].to_csv(PATHS.laps_raw, index=False)
    log.info("完成：%d 站、%d 圈；本次實際發出 %d 個請求，耗時 %.0f 秒 → %s",
             len(targets), len(out), api.n_requests, time.time() - t_start, PATHS.laps_raw)
    return out
