"""步驟 1：用 FastF1 下載正賽逐圈資料 → data/interim/laps_raw.csv

擁有者：A
四件必做事：節流（每站間 sleep）、重試（max_retries）、快取（FastF1 Cache）、紀錄（outputs/logs/run.log）
狀態：AI 初稿（Claude Code 產生），A 需逐欄核對 FastF1 文件後改成「已查證」。
"""
from __future__ import annotations

import time

import pandas as pd

from src.common import LAPS_RAW_COLUMNS, PATHS, check_columns, get_logger

log = get_logger("fetch")


def _td_seconds(s: pd.Series) -> pd.Series:
    return s.dt.total_seconds()


def laps_to_frame(session, season: int, round_no: int, event: str) -> pd.DataFrame:
    laps = session.laps
    rain_any = False
    if session.weather_data is not None and "Rainfall" in session.weather_data:
        rain_any = bool(session.weather_data["Rainfall"].fillna(False).astype(bool).any())
    df = pd.DataFrame({
        "season": season,
        "round": round_no,
        "event": event,
        "driver": laps["Driver"],
        "team": laps["Team"],
        "lap_number": laps["LapNumber"],
        "lap_time_s": _td_seconds(laps["LapTime"]),
        "lap_end_time_s": _td_seconds(laps["Time"]),
        "stint": laps["Stint"],
        "compound": laps["Compound"].fillna("UNKNOWN"),
        "tyre_life": laps["TyreLife"],
        "fresh_tyre": laps["FreshTyre"],
        "track_status": laps["TrackStatus"].astype(str),
        "is_accurate": laps["IsAccurate"],
        "deleted": laps["Deleted"].fillna(False),
        "pit_in": laps["PitInTime"].notna(),
        "pit_out": laps["PitOutTime"].notna(),
        "pit_duration_s": float("nan"),  # shortcut: FastF1 版未算進站秒數，改用 FastF1 時再補
        "position": laps["Position"],
        "rain_any": rain_any,
    })
    return df


def load_with_retry(fastf1, season, round_no, cfg):
    tries = cfg["fetch"]["max_retries"]
    for attempt in range(1, tries + 1):
        try:
            session = fastf1.get_session(season, round_no, cfg["session"])
            session.load(laps=True, telemetry=False, weather=True, messages=False)
            return session
        except Exception as e:  # noqa: BLE001 — 下載錯誤種類很多，全部記錄後重試
            log.warning("%s R%s 第 %d/%d 次失敗：%s", season, round_no, attempt, tries, e)
            if attempt == tries:
                raise
            time.sleep(cfg["fetch"]["retry_wait_seconds"])


def main(cfg: dict, quick: bool = False, offline: bool = False) -> pd.DataFrame:
    import os

    import fastf1  # 放在函式內，讓其他步驟在沒裝 fastf1 時也能單獨測試

    # 2026-11-28 實測：livetiming.formula1.com 未登入回 401；FastF1 3.9.2 需要有效 F1TV 訂閱才能下載逐圈資料。
    # 沒有帳號時 FastF1 會反覆跳出 email 輸入提示，所以這裡先擋下並說明。見 team/TASKS.md「待決定」。
    if not offline and not os.environ.get("F1_USERNAME"):
        raise RuntimeError(
            "FastF1 需要 F1TV 訂閱帳號才能下載（環境變數 F1_USERNAME / F1_PASSWORD 未設定）。"
            "資料來源尚待兩人決定，見 team/TASKS.md「待決定」第 1 項。"
        )

    PATHS.cache.mkdir(parents=True, exist_ok=True)
    PATHS.interim.mkdir(parents=True, exist_ok=True)
    fastf1.Cache.enable_cache(str(PATHS.cache))
    if offline:
        fastf1.Cache.offline_mode(True)  # 只讀快取，不連網（現場重跑用）
        log.info("離線模式：只使用 data/cache 內的資料")

    if quick:
        targets = [(cfg["quick"]["season"], cfg["quick"]["round"])]
    else:
        targets = []
        for season in cfg["seasons"]:
            sched = fastf1.get_event_schedule(season, include_testing=False)
            rounds = sched["RoundNumber"].tolist() if cfg["rounds"] == "all" else cfg["rounds"]
            targets += [(season, int(r)) for r in rounds]

    frames = []
    t0 = time.time()
    for i, (season, round_no) in enumerate(targets, 1):
        session = load_with_retry(fastf1, season, round_no, cfg)
        event = session.event["EventName"]
        df = laps_to_frame(session, season, round_no, event)
        log.info("[%d/%d] %s R%02d %s：%d 圈", i, len(targets), season, round_no, event, len(df))
        frames.append(df)
        if i < len(targets) and not offline:
            time.sleep(cfg["fetch"]["throttle_seconds"])

    out = pd.concat(frames, ignore_index=True)
    check_columns(out, LAPS_RAW_COLUMNS, "laps_raw")
    out[LAPS_RAW_COLUMNS].to_csv(PATHS.laps_raw, index=False)
    log.info("完成：%d 站、%d 圈，耗時 %.0f 秒 → %s", len(targets), len(out), time.time() - t0, PATHS.laps_raw)
    return out
