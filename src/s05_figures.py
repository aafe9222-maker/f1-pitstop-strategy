"""步驟 5：產生圖表 → outputs/figures/

擁有者：B（A 審查：標題／單位／樣本數／期間是否完整；不用圓餅圖、雙 Y 軸、截斷長條圖）
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from src.common import DRY_COMPOUNDS, PATHS, get_logger  # noqa: E402

log = get_logger("figures")
# 中文字型：依序嘗試 Windows / macOS / Linux 常見字型；找不到只會出現警告，不影響數字
plt.rcParams["font.sans-serif"] = ["Microsoft JhengHei", "PingFang TC", "Noto Sans CJK TC", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
COLORS = {"SOFT": "#d62728", "MEDIUM": "#e6b800", "HARD": "#555555"}  # 對應 Pirelli 胎壁顏色慣例


def fig_degradation(deg: pd.DataFrame) -> None:
    seasons = sorted(deg["season"].unique())
    fig, axes = plt.subplots(1, len(seasons), figsize=(5 * len(seasons), 4), sharey=True, squeeze=False)
    for ax, season in zip(axes[0], seasons):
        d = deg[deg["season"] == season]
        labels = []
        for i, comp in enumerate(DRY_COMPOUNDS):
            s = d[d["compound"] == comp]["slope_s_per_lap"].dropna()
            ax.scatter([i] * len(s), s, alpha=0.5, color=COLORS[comp])
            if len(s):
                ax.hlines(s.median(), i - 0.3, i + 0.3, color="black")
            labels.append(f"{comp}\n(n={len(s)} 站)")
        ax.axhline(0, color="grey", lw=0.5)
        ax.set_xticks(range(3), labels)
        ax.set_title(f"{season} 賽季")
    axes[0][0].set_ylabel("衰退斜率（秒／圈胎齡）")
    method = deg["method"].iloc[0] if len(deg) else ""
    fig.suptitle(f"各分站輪胎衰退斜率（點 = 一站，橫線 = 中位數）\n方法：{method}", fontsize=10)
    fig.tight_layout()
    fig.savefig(PATHS.figures / "degradation_by_compound.png", dpi=150)
    plt.close(fig)


def fig_curve(cur: pd.DataFrame) -> None:
    seasons = sorted(cur["season"].unique())
    fig, axes = plt.subplots(1, len(seasons), figsize=(5 * len(seasons), 4), sharey=True, squeeze=False)
    for ax, season in zip(axes[0], seasons):
        for comp in DRY_COMPOUNDS:
            c = cur[(cur["season"] == season) & (cur["compound"] == comp)]
            if c.empty:
                continue
            ax.fill_between(c["laps_on_tyre"], c["ci_low"], c["ci_high"], color=COLORS[comp], alpha=0.15)
            ax.plot(c["laps_on_tyre"], c["delta_s"], color=COLORS[comp], lw=2,
                    label=f"{comp}（第 1 圈 {c['n_stints'].iloc[1]} 段 stint）")
        ax.axhline(0, color="grey", lw=0.5)
        ax.set_title(f"{season} 賽季")
        ax.set_xlabel("這套胎跑了幾圈（從 stint 第一個有效圈算起）")
        ax.legend(fontsize=8)
    axes[0][0].set_ylabel("比剛換胎時慢幾秒（秒，往下＝變慢）")
    axes[0][0].invert_yaxis()  # 往下＝變慢，和網頁一致（兩張子圖共用 y 軸，翻一次就好）
    axes[0][0].yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: "一樣" if abs(v) < 1e-9 else f"{'慢' if v > 0 else '快'} {abs(v):g}"))
    fig.suptitle("各輪胎配方衰退曲線（往下＝變慢；線 = 平均，色帶 = 95% 可能範圍；沒扣燃油；某圈數少於 30 段 stint 就不畫）", fontsize=10)
    fig.tight_layout()
    fig.savefig(PATHS.figures / "degradation_curve.png", dpi=150)
    plt.close(fig)


def fig_exclusions(summary: pd.DataFrame) -> None:
    s = summary.sort_values("n_laps")
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.barh(s["reason"], s["n_laps"], color="#4c72b0")   # 長條圖從 0 開始，不截斷
    ax.set_xlim(left=0)
    ax.set_xlabel("圈數")
    ax.set_title(f"清洗結果：各排除規則命中的圈數（總計 {s['n_laps'].sum():,} 圈）")
    fig.tight_layout()
    fig.savefig(PATHS.figures / "exclusion_summary.png", dpi=150)
    plt.close(fig)


def fig_undercut(summary: pd.DataFrame) -> None:
    s = summary[(summary["event"] != "全部") & (summary["n_attempts"] > 0)].copy()
    if s.empty:
        return
    s["label"] = s["season"].astype(str) + " " + s["event"].str.replace(" Grand Prix", " GP")
    s = s.sort_values("success_rate")
    fig, ax = plt.subplots(figsize=(7, max(3, 0.28 * len(s))))
    y = range(len(s))
    big = ~s["small_sample"].astype(bool)
    for mask, color, lab in ((big, "#4c72b0", "5 次以上"), (~big, "#bbbbbb", "< 5 次（樣本太少，不下結論）")):
        ax.errorbar(s["success_rate"][mask], [i for i, m in zip(y, mask) if m],
                    xerr=[(s["success_rate"] - s["ci_low"])[mask], (s["ci_high"] - s["success_rate"])[mask]],
                    fmt="o", color=color, label=lab, capsize=2)
    ax.set_yticks(list(y), [f"{l}（n={n}）" for l, n in zip(s["label"], s["n_attempts"])], fontsize=7)
    ax.set_xlim(0, 1)
    ax.set_xlabel("undercut 成功率（主判準），橫線 = Wilson 95% 信賴區間")
    allrow = summary[summary["event"] == "全部"].iloc[0]
    ax.axvline(allrow["success_rate"], color="black", lw=0.8, ls="--")
    ax.set_title(f"各分站 undercut 成功率（全部 {int(allrow['n_attempts'])} 次，虛線 = 整體）", fontsize=10)
    ax.legend(fontsize=7, loc="lower right")
    fig.tight_layout()
    fig.savefig(PATHS.figures / "undercut_by_event.png", dpi=150)
    plt.close(fig)


def main(cfg: dict) -> None:
    PATHS.figures.mkdir(parents=True, exist_ok=True)
    fig_degradation(pd.read_csv(PATHS.degradation))
    fig_curve(pd.read_csv(PATHS.tables / "degradation_curve.csv"))
    fig_exclusions(pd.read_csv(PATHS.exclusion_summary))
    fig_undercut(pd.read_csv(PATHS.tables / "undercut_by_event.csv"))
    log.info("圖表輸出到 %s", PATHS.figures)
