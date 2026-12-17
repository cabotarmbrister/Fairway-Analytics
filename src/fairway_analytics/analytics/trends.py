"""Time-based analysis: rolling averages, trend slopes, recent vs older."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

MIN_ROUNDS_FOR_TREND = 5
MIN_DAYS_FOR_TREND = 14


@dataclass
class ScoreSeries:
    """The scoring metric to plot for a set of rounds.

    If every round has the same hole count the raw score is used. If 9- and
    18-hole rounds are mixed, score-to-par per 18 holes is used instead and
    the label says so.
    """

    column: str
    label: str
    mixed: bool


def score_series_for(summary: pd.DataFrame) -> ScoreSeries:
    types = set(summary["holes_played"].unique()) if not summary.empty else set()
    if len(types) == 1:
        n = int(next(iter(types)))
        return ScoreSeries("score", f"Score ({n}-hole rounds)", False)
    return ScoreSeries("to_par_per18", "Score vs par (per 18 holes)", True)


def rolling_mean(summary: pd.DataFrame, column: str, window: int) -> pd.Series:
    """Mean of the last ``window`` rounds with a recorded value (date order).

    NA until ``window`` recorded values are available.
    """
    s = summary.sort_values(["date", "round_id"])[column].astype("float64")
    valid = s.dropna()
    rolled = valid.rolling(window, min_periods=window).mean()
    return rolled.reindex(s.index)


def rolling_pooled_pct(summary: pd.DataFrame, hit_col: str, opp_col: str, window: int) -> pd.Series:
    """Pooled success rate over the last ``window`` rounds that tracked the stat.

    ``100 * sum(hits) / sum(opportunities)`` - rounds where the stat was not
    tracked (0 opportunities) are skipped rather than counted as 0%.
    """
    df = summary.sort_values(["date", "round_id"])
    tracked = df[df[opp_col] > 0]
    hits = tracked[hit_col].astype("float64").rolling(window, min_periods=window).sum()
    opps = tracked[opp_col].astype("float64").rolling(window, min_periods=window).sum()
    return (hits / opps * 100).reindex(df.index)


def rolling_std(summary: pd.DataFrame, column: str, window: int = 10, min_periods: int = 5) -> pd.Series:
    s = summary.sort_values(["date", "round_id"])[column].astype("float64")
    valid = s.dropna()
    return valid.rolling(window, min_periods=min_periods).std(ddof=1).reindex(s.index)


@dataclass
class Trend:
    slope_per_30_days: float  # change in the metric per 30 days (negative = lower)
    rounds: int
    days: int


def linear_trend(summary: pd.DataFrame, column: str = "to_par_per18") -> Trend | None:
    """Least-squares slope of ``column`` against date, per 30 days.

    Requires at least 5 rounds spanning at least 14 days.
    """
    df = summary[["date", column]].dropna()
    if len(df) < MIN_ROUNDS_FOR_TREND:
        return None
    days = (df["date"] - df["date"].min()).dt.days.astype("float64")
    span = int(days.max())
    if span < MIN_DAYS_FOR_TREND:
        return None
    slope, _ = np.polyfit(days.to_numpy(), df[column].astype("float64").to_numpy(), 1)
    return Trend(float(slope) * 30, len(df), span)


def monthly_average(summary: pd.DataFrame, column: str) -> pd.DataFrame:
    """Mean of ``column`` per calendar month. Columns: ``month``, ``value``, ``rounds``."""
    df = summary[["date", column]].dropna()
    if df.empty:
        return pd.DataFrame(columns=["month", "value", "rounds"])
    month = df["date"].dt.to_period("M").dt.to_timestamp()
    g = df.groupby(month)[column]
    out = pd.DataFrame({"value": g.mean(), "rounds": g.count()}).reset_index()
    return out.rename(columns={"date": "month"})


@dataclass(frozen=True)
class ComparisonMetric:
    key: str
    label: str
    lower_is_better: bool
    fmt: str
    # Changes smaller than this are reported as "about the same".
    threshold: float


COMPARISON_METRICS = [
    ComparisonMetric("to_par_per18", "Score vs par (per 18)", True, "{:+.1f}", 0.5),
    ComparisonMetric("putts_per18", "Putts (per 18)", True, "{:.1f}", 0.5),
    ComparisonMetric("fir_pct", "Fairways hit", False, "{:.0f}%", 3.0),
    ComparisonMetric("gir_pct", "Greens in regulation", False, "{:.0f}%", 3.0),
    ComparisonMetric("penalties_per18", "Penalties (per 18)", True, "{:.1f}", 0.3),
    ComparisonMetric("double_plus_pct", "Double bogey or worse", True, "{:.0f}%", 3.0),
]


def _pooled(summary: pd.DataFrame, holes: pd.DataFrame) -> dict[str, float | None]:
    h = holes[holes["round_id"].isin(summary["round_id"])]

    def ratio(num: float, den: float, scale: float) -> float | None:
        return float(num) / float(den) * scale if den else None

    putts = h["putts"].dropna().astype("float64")
    pens = h["penalty_strokes"].dropna().astype("float64")
    fir = h[(h["par"] >= 4) & h["fairway_hit"].notna()]
    gir = h[h["green_in_regulation"].notna()]
    return {
        "to_par_per18": ratio(summary["to_par"].sum(), summary["holes_recorded"].sum(), 18),
        "putts_per18": ratio(putts.sum(), len(putts), 18),
        "fir_pct": ratio(fir["fairway_hit"].astype(bool).sum(), len(fir), 100),
        "gir_pct": ratio(gir["green_in_regulation"].astype(bool).sum(), len(gir), 100),
        "penalties_per18": ratio(pens.sum(), len(pens), 18),
        "double_plus_pct": ratio(((h["strokes"] - h["par"]) >= 2).sum(), len(h), 100),
    }


def recent_vs_older(
    summary: pd.DataFrame, holes: pd.DataFrame, recent_n: int | None = None
) -> tuple[pd.DataFrame, int, int]:
    """Compare the most recent rounds with all earlier rounds.

    By default the recent group is the last ``min(10, n // 2)`` rounds. Every
    metric is pooled within each group using the same definitions as the
    headline stats. ``improved`` is True/False, or None when the change is
    smaller than the metric's threshold. ``strength`` is ``|change| /
    threshold`` for ranking. Returns ``(table, n_recent, n_older)``; the table
    is empty when fewer than 4 rounds exist.
    """
    cols = ["metric", "older", "recent", "change", "improved", "strength", "fmt"]
    n = len(summary)
    if n < 4:
        return pd.DataFrame(columns=cols), 0, 0
    k = recent_n or min(10, n // 2)
    ordered = summary.sort_values(["date", "round_id"])
    recent, older = ordered.tail(k), ordered.head(n - k)
    r, o = _pooled(recent, holes), _pooled(older, holes)
    rows = []
    for m in COMPARISON_METRICS:
        if r[m.key] is None or o[m.key] is None:
            continue
        change = r[m.key] - o[m.key]
        improved = None if abs(change) < m.threshold else ((change < 0) == m.lower_is_better)
        rows.append({"metric": m.label, "older": o[m.key], "recent": r[m.key], "change": change,
                     "improved": improved, "strength": abs(change) / m.threshold, "fmt": m.fmt})
    return pd.DataFrame(rows, columns=cols), k, n - k
