"""一鍵重跑整個流程。

    python run_all.py               # 完整流程（第一次會下載，很久）
    python run_all.py --quick       # 只跑一站（開發、示範用）
    python run_all.py --from-cache  # 只用 data/cache 已下載的資料，不連網（現場重跑用）
    python run_all.py --only clean degradation   # 只跑部分步驟
"""
from __future__ import annotations

import argparse
import time

from src import s01_fetch, s01_fetch_openf1, s02_clean, s03_degradation, s04_undercut, s05_figures, s06_check_outputs, s07_sensitivity, s08_undercut_baseline
from src.common import get_logger, load_config, set_seed

STEPS = ["fetch", "clean", "degradation", "undercut", "baseline", "sensitivity", "figures", "check"]


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--quick", action="store_true", help="只跑 config.yaml 中 quick 指定的一站")
    p.add_argument("--from-cache", action="store_true", help="FastF1 離線模式，只讀快取")
    p.add_argument("--only", nargs="+", choices=STEPS, help="只跑指定步驟")
    args = p.parse_args()

    cfg = load_config()
    set_seed(cfg["seed"])
    log = get_logger("run_all")
    steps = args.only or STEPS
    t0 = time.time()
    log.info("開始：步驟 %s（quick=%s, from_cache=%s）", steps, args.quick, args.from_cache)

    if "fetch" in steps:
        fetch = s01_fetch_openf1 if cfg.get("source", "openf1") == "openf1" else s01_fetch
        fetch.main(cfg, quick=args.quick, offline=args.from_cache)
    if "clean" in steps:
        s02_clean.main(cfg)
    if "degradation" in steps:
        s03_degradation.main(cfg)
    if "undercut" in steps:
        s04_undercut.main(cfg)
    if "baseline" in steps:
        s08_undercut_baseline.main(cfg)
    if "sensitivity" in steps:
        s07_sensitivity.main(cfg)
    if "figures" in steps:
        s05_figures.main(cfg)
    if "check" in steps:
        s06_check_outputs.main(cfg)
    log.info("全部完成，耗時 %.0f 秒", time.time() - t0)


if __name__ == "__main__":
    main()
