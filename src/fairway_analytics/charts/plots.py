"""Chart builders. Each function draws onto a :class:`ChartCanvas`.

Inputs are DataFrames produced by :mod:`fairway_analytics.analytics`; no
statistics are calculated here beyond what is needed for display.
"""

from __future__ import annotations

from collections.abc import Callable

import matplotlib.dates as mdates
import numpy as np
import pandas as pd
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter, MaxNLocator

from fairway_analytics.analytics.metrics import OUTCOME_ORDER
from fairway_analytics.analytics.trends import rolling_mean, rolling_std, score_series_for
from fairway_analytics.charts.canvas import ChartCanvas
from fairway_analytics.charts.style import (
    INK_SECONDARY,
    OUTCOME_COLORS,
    POINT_FILL,
    SERIES_1,
    SERIES_2,
    SERIES_3,
    outcome_for,
)

ROLLING_COLORS = {5: SERIES_2, 10: SERIES_3}
ROLLING_STYLES = {5: "-", 10: (0, (5, 2))}
signed = FuncFormatter(lambda v, _p: f"{v:+.0f}" if v else "E")
percent = FuncFormatter(lambda v, _p: f"{v:.0f}%")


def _fmt_date(ts: pd.Timestamp) -> str:
    return f"{ts:%b} {ts.day}, {ts:%Y}"


def _round_label(row: pd.Series, extra: str = "") -> str:
    head = f"{_fmt_date(row['date'])}\n{row['course_name']} ({int(row['holes_played'])} holes)"
    return head + (f"\n{extra}" if extra else "")


def _date_axis(ax) -> None:  # type: ignore[no-untyped-def]
    locator = mdates.AutoDateLocator(minticks=3, maxticks=7)
    ax.xaxis.set_major_locator(locator)
    ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(locator, show_offset=False))


def _too_few(canvas: ChartCanvas, title: str, n: int, need: int, what: str = "rounds") -> bool:
    if n < need:
        canvas.show_message(title, f"Not enough data yet - this chart needs at least {need} {what}.")
        return True
    return False


def plot_score_trend(canvas: ChartCanvas, summary: pd.DataFrame, windows: tuple[int, ...] = (5,),
                     title: str | None = None) -> None:
    """Every round as a dot plus rolling averages.

    Uses raw score when all rounds share a hole count; otherwise score vs par
    per 18 holes (9-hole rounds drawn hollow) - the axis label says which.
    """
    series = score_series_for(summary)
    title = title or ("Score trend" if not series.mixed else "Score trend (vs par, per 18 holes)")
    if _too_few(canvas, title, len(summary), 2):
        return
    ax = canvas.reset()
    s = summary.sort_values(["date", "round_id"])
    x = mdates.date2num(s["date"].dt.to_pydatetime())
    y = s[series.column].astype(float).to_numpy()
    nine = (s["holes_played"] == 9).to_numpy()
    ax.scatter(x[~nine], y[~nine], s=34, color=POINT_FILL, edgecolor=SERIES_1, linewidth=1, zorder=3,
               label="18-hole round" if series.mixed else "Round")
    if nine.any():
        ax.scatter(x[nine], y[nine], s=34, facecolor="white", edgecolor=SERIES_1, linewidth=1.3, zorder=3,
                   label="9-hole round (scaled to 18)" if series.mixed else "Round")
    for w in windows:
        roll = rolling_mean(s, series.column, w)
        if roll.notna().sum() >= 1:
            ax.plot(x, roll.to_numpy(), color=ROLLING_COLORS.get(w, SERIES_2),
                    linestyle=ROLLING_STYLES.get(w, "-"), zorder=4, label=f"{w}-round average")
    labels = [
        _round_label(r, f"Score {int(r['score'])} ({int(r['to_par']):+d})"
                     + (f"  |  {r['to_par_per18']:+.1f} per 18" if series.mixed and r["holes_played"] == 9 else ""))
        for _, r in s.iterrows()
    ]
    canvas.add_point_hover(ax, x, y, labels)
    ax.set_title(title)
    ax.set_ylabel(("Strokes vs par per 18" if series.mixed else "Score") + " (lower = better)")
    if series.column == "to_par_per18":
        ax.yaxis.set_major_formatter(signed)
    ax.yaxis.set_major_locator(MaxNLocator(integer=True, nbins=6))
    _date_axis(ax)
    ax.legend(loc="lower right", bbox_to_anchor=(1.0, 1.0), ncols=4, borderaxespad=0.3)
    canvas.draw_idle()


def plot_metric_trend(
    canvas: ChartCanvas,
    summary: pd.DataFrame,
    *,
    title: str,
    column: str,
    ylabel: str,
    rolling: pd.Series,
    value_fmt: Callable[[float], str],
    is_percent: bool = False,
    window: int = 5,
    min_rounds: int = 2,
) -> None:
    """Per-round values as dots with a rolling line (computed by the caller)."""
    s = summary.sort_values(["date", "round_id"])
    valid = s[column].notna()
    if _too_few(canvas, title, int(valid.sum()), min_rounds, "rounds with this stat recorded"):
        return
    ax = canvas.reset()
    x = mdates.date2num(s["date"].dt.to_pydatetime())
    y = s[column].astype(float).to_numpy()
    ax.scatter(x[valid.to_numpy()], y[valid.to_numpy()], s=30, color=POINT_FILL, edgecolor=SERIES_1,
               linewidth=1, zorder=3, label="Round")
    roll = rolling.reindex(s.index).astype(float).to_numpy()
    if not np.isnan(roll).all():
        mask = ~np.isnan(roll)
        ax.plot(x[mask], roll[mask], color=SERIES_2, zorder=4, label=f"{window}-round average")
    labels = [_round_label(r, f"{ylabel}: {value_fmt(r[column])}" if pd.notna(r[column]) else "")
              for _, r in s.iterrows()]
    canvas.add_point_hover(ax, x, y, labels)
    ax.set_title(title)
    ax.set_ylabel(ylabel)
    if is_percent:
        ax.set_ylim(-3, 103)
        ax.yaxis.set_major_formatter(percent)
    _date_axis(ax)
    ax.legend(loc="lower right", bbox_to_anchor=(1.0, 1.0), ncols=2, borderaxespad=0.3)
    canvas.draw_idle()


def plot_monthly_average(canvas: ChartCanvas, monthly: pd.DataFrame, *, title: str, ylabel: str,
                         signed_axis: bool) -> None:
    if _too_few(canvas, title, len(monthly), 2, "months of rounds"):
        return
    ax = canvas.reset()
    x = mdates.date2num(monthly["month"].dt.to_pydatetime())
    y = monthly["value"].astype(float).to_numpy()
    ax.plot(x, y, color=SERIES_1, marker="o", markersize=7, markerfacecolor="white",
            markeredgewidth=2, zorder=3)
    fmt = (lambda v: f"{v:+.1f}") if signed_axis else (lambda v: f"{v:.1f}")
    labels = [f"{m:%B %Y}\nAverage {fmt(v)}\n{int(n)} round{'s' if n != 1 else ''}"
              for m, v, n in zip(monthly["month"], y, monthly["rounds"], strict=False)]
    canvas.add_point_hover(ax, x, y, labels)
    ax.set_title(title)
    ax.set_ylabel(ylabel)
    if signed_axis:
        ax.yaxis.set_major_formatter(signed)
    locator = mdates.MonthLocator()
    ax.xaxis.set_major_locator(locator if len(monthly) <= 14 else mdates.AutoDateLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b\n%Y") if len(monthly) <= 14
                                 else mdates.ConciseDateFormatter(mdates.AutoDateLocator()))
    canvas.draw_idle()


def plot_outcome_distribution(canvas: ChartCanvas, dist: pd.DataFrame) -> None:
    title = "How your holes turn out"
    if _too_few(canvas, title, int(dist["holes"].sum()), 9, "holes"):
        return
    ax = canvas.reset()
    colors = [OUTCOME_COLORS[o] for o in dist["outcome"]]
    bars = ax.bar(range(len(dist)), dist["pct"], color=colors, edgecolor="white", linewidth=2, width=0.72)
    for bar, pct in zip(bars, dist["pct"], strict=False):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.8, f"{pct:.0f}%",
                ha="center", va="bottom", fontsize=9, color=INK_SECONDARY)
    ax.set_xticks(range(len(dist)), [o.replace(" or better", "+") for o in dist["outcome"]])
    ax.yaxis.set_major_formatter(percent)
    ax.set_ylim(0, max(10, float(dist["pct"].max()) * 1.18))
    canvas.add_bar_hover(ax, bars, [f"{o}\n{int(n)} holes ({p:.1f}%)"
                                    for o, n, p in zip(dist["outcome"], dist["holes"], dist["pct"], strict=False)])
    ax.set_title(title)
    ax.set_ylabel("Share of holes played")
    canvas.draw_idle()


def plot_score_histogram(canvas: ChartCanvas, summary: pd.DataFrame) -> None:
    pool = summary[summary["holes_played"] == 18]
    kind = "18-hole"
    if pool.empty:
        pool, kind = summary[summary["holes_played"] == 9], "9-hole"
    title = f"Score distribution ({kind} rounds)"
    if _too_few(canvas, title, len(pool), 3):
        return
    ax = canvas.reset()
    scores = pool["score"].astype(int)
    lo, hi = int(scores.min()), int(scores.max())
    width = 1 if hi - lo <= 16 else 2 if hi - lo <= 32 else 4
    edges = np.arange(lo - (lo % width), hi + width + 1, width)
    counts, edges, bars = ax.hist(scores, bins=edges, color=SERIES_1, edgecolor="white", linewidth=2)
    labels = [
        f"Score {int(a)}" + (f"-{int(b) - 1}" if width > 1 else "") + f"\n{int(c)} round{'s' if c != 1 else ''}"
        for a, b, c in zip(edges[:-1], edges[1:], counts, strict=False)
    ]
    canvas.add_bar_hover(ax, list(bars), labels)
    mean = float(scores.mean())
    mean_x = mean + 0.5 * width if width == 1 else mean
    ax.axvline(mean_x, color=SERIES_2, linewidth=2, linestyle=(0, (4, 2)))
    top = float(max(counts)) * 1.22
    ax.set_ylim(0, top)
    ax.text(mean_x, top * 0.98, f"average {mean:.1f}", color=INK_SECONDARY, va="top", ha="center",
            fontsize=9, bbox={"boxstyle": "round,pad=0.3", "fc": "white", "ec": "none"})
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax.set_title(title)
    ax.set_xlabel("Score")
    ax.set_ylabel("Rounds")
    canvas.draw_idle()


def plot_course_performance(canvas: ChartCanvas, cp: pd.DataFrame) -> None:
    title = "Score vs par by course (per 18 holes)"
    if _too_few(canvas, title, len(cp), 1, "course"):
        return
    ax = canvas.reset()
    cp = cp.sort_values("avg_to_par_per18", ascending=False)
    y = np.arange(len(cp))
    bars = ax.barh(y, cp["avg_to_par_per18"], color=SERIES_1, height=0.6, edgecolor="white", linewidth=2)
    for bar, n, v in zip(bars, cp["rounds"], cp["avg_to_par_per18"], strict=False):
        ax.text(bar.get_width(), bar.get_y() + bar.get_height() / 2, f"  {v:+.1f}  ({int(n)} rd{'s' if n != 1 else ''})",
                va="center", ha="left" if v >= 0 else "right", fontsize=9, color=INK_SECONDARY)
    ax.set_yticks(y, cp["course_name"])
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    ax.xaxis.set_major_formatter(signed)
    lo, hi = min(0, float(cp["avg_to_par_per18"].min())), max(0, float(cp["avg_to_par_per18"].max()))
    ax.set_xlim(lo - abs(lo) * 0.3 - 0.5, hi * 1.35 + 0.5)
    ax.axvline(0, color="#C4CCC6", linewidth=1)
    labels = [
        f"{r['course_name']}\n{r['avg_to_par_per18']:+.1f} vs par per 18 holes\n{int(r['rounds'])} rounds"
        + (f"\nAvg 18-hole score {r['avg_score_18']:.1f}" if pd.notna(r["avg_score_18"]) else "")
        for _, r in cp.iterrows()
    ]
    canvas.add_bar_hover(ax, list(bars), labels)
    ax.set_title(title)
    ax.set_xlabel("Strokes over par per 18 holes - lower is better")
    canvas.draw_idle()


def plot_par_type(canvas: ChartCanvas, pt: pd.DataFrame) -> None:
    title = "Average score vs par by hole type"
    if _too_few(canvas, title, int(pt["holes"].sum()) if len(pt) else 0, 9, "holes"):
        return
    ax = canvas.reset()
    labels_x = [f"Par {int(p)}s" for p in pt["par"]]
    bars = ax.bar(labels_x, pt["avg_to_par"], color=SERIES_1, width=0.55, edgecolor="white", linewidth=2)
    for bar, v in zip(bars, pt["avg_to_par"], strict=False):
        ax.text(bar.get_x() + bar.get_width() / 2, max(v, 0) + 0.03, f"{v:+.2f}",
                ha="center", va="bottom", fontsize=10, color=INK_SECONDARY)
    ax.axhline(0, color="#C4CCC6", linewidth=1)
    ax.set_ylim(min(0, float(pt["avg_to_par"].min()) * 1.2), max(0.5, float(pt["avg_to_par"].max()) * 1.25))
    canvas.add_bar_hover(ax, list(bars), [
        f"Par {int(r['par'])}s ({int(r['holes'])} holes)\nAvg score {r['avg_strokes']:.2f} ({r['avg_to_par']:+.2f})\n"
        f"Birdie or better {r['birdie_or_better_pct']:.0f}%  |  Par {r['par_pct']:.0f}%\n"
        f"Bogey {r['bogey_pct']:.0f}%  |  Double+ {r['double_plus_pct']:.0f}%"
        for _, r in pt.iterrows()
    ])
    ax.set_title(title)
    ax.set_ylabel("Strokes over par per hole")
    canvas.draw_idle()


def plot_consistency(canvas: ChartCanvas, summary: pd.DataFrame, window: int = 10) -> None:
    title = f"Consistency: spread of your last {window} rounds"
    s = summary.sort_values(["date", "round_id"])
    if _too_few(canvas, title, len(s), 5):
        return
    ax = canvas.reset()
    x = mdates.date2num(s["date"].dt.to_pydatetime())
    sd = rolling_std(s, "to_par_per18", window=window, min_periods=5).to_numpy()
    mask = ~np.isnan(sd)
    ax.plot(x[mask], sd[mask], color=SERIES_1, marker="o", markersize=4)
    canvas.add_point_hover(ax, x[mask], sd[mask], [
        f"{_fmt_date(d)}\nStandard deviation {v:.1f} strokes\n(previous {window} rounds, per 18 holes)"
        for d, v in zip(s["date"][mask], sd[mask], strict=False)
    ])
    ax.set_ylim(bottom=0)
    ax.set_title(title)
    ax.set_ylabel("Std. deviation (strokes per 18)\nlower = more consistent")
    _date_axis(ax)
    canvas.draw_idle()


def plot_penalties(canvas: ChartCanvas, summary: pd.DataFrame, window: int = 5) -> None:
    title = "Penalty strokes per round (per 18 holes)"
    s = summary.sort_values(["date", "round_id"])
    valid = s["penalties_per18"].notna()
    if _too_few(canvas, title, int(valid.sum()), 2, "rounds with penalties recorded"):
        return
    ax = canvas.reset()
    s = s[valid]
    x = mdates.date2num(s["date"].dt.to_pydatetime())
    y = s["penalties_per18"].astype(float).to_numpy()
    width = max(1.5, (x.max() - x.min()) / max(len(x), 1) * 0.6) if len(x) > 1 else 2
    bars = ax.bar(x, y, width=width, color=POINT_FILL, edgecolor="white", linewidth=1, label="Round")
    roll = rolling_mean(s, "penalties_per18", window).to_numpy()
    if not np.isnan(roll).all():
        ax.plot(x, roll, color=SERIES_2, label=f"{window}-round average", zorder=4)
    canvas.add_bar_hover(ax, list(bars), [
        _round_label(r, f"Penalties: {r['penalties_per18']:.1f} per 18"
                     + (f" ({int(r['penalties'])} total)" if pd.notna(r["penalties"]) else ""))
        for _, r in s.iterrows()
    ])
    ax.set_ylim(bottom=0)
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax.set_title(title)
    ax.set_ylabel("Penalty strokes")
    _date_axis(ax)
    ax.legend(loc="lower right", bbox_to_anchor=(1.0, 1.0), ncols=2, borderaxespad=0.3)
    canvas.draw_idle()


def plot_hole_by_hole(canvas: ChartCanvas, holes: pd.DataFrame) -> None:
    """Score relative to par on every hole of one round."""
    ax = canvas.reset()
    h = holes.sort_values("hole_number")
    to_par = (h["strokes"] - h["par"]).astype(int).to_numpy()
    outcomes = [outcome_for(int(v)) for v in to_par]
    colors = [OUTCOME_COLORS[o] for o in outcomes]
    xs = np.arange(len(h))
    heights = np.where(to_par == 0, 0.08, to_par)  # tiny stub so pars are visible
    bars = ax.bar(xs, heights, color=colors, edgecolor="white", linewidth=2, width=0.75)
    ax.axhline(0, color="#9AA59E", linewidth=1)
    ax.set_xticks(xs, [str(n) for n in h["hole_number"]])
    ax.set_xlabel("Hole")
    ax.set_ylabel("Strokes vs par")
    ax.yaxis.set_major_formatter(signed)
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    lo, hi = min(-1, int(to_par.min())), max(1, int(to_par.max()))
    ax.set_ylim(lo - 0.5, hi + 0.5)
    canvas.add_bar_hover(ax, list(bars), [
        f"Hole {int(r['hole_number'])} - par {int(r['par'])}\nScore {int(r['strokes'])} ({o})"
        + (f"\nPutts {int(r['putts'])}" if pd.notna(r["putts"]) else "")
        for (_, r), o in zip(h.iterrows(), outcomes, strict=False)
    ])
    present = [o for o in OUTCOME_ORDER if o in outcomes]
    ax.legend(handles=[Patch(color=OUTCOME_COLORS[o], label=o) for o in present],
              loc="upper left", ncols=len(present), bbox_to_anchor=(0, 1.02))
    ax.set_title("Hole by hole", pad=24)
    canvas.draw_idle()


__all__ = [
    "plot_score_trend", "plot_metric_trend", "plot_monthly_average", "plot_outcome_distribution",
    "plot_score_histogram", "plot_course_performance", "plot_par_type", "plot_consistency",
    "plot_penalties", "plot_hole_by_hole",
]
