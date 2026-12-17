"""Plain-language observations drawn only from the golfer's own data.

These are descriptive, not prescriptive: no external benchmarks, handicap
calculations or strokes-gained figures are used (those need course rating,
slope and shot-level data that we do not collect).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import pandas as pd

from fairway_analytics.analytics.breakdowns import course_performance, par_type_performance, trouble_holes
from fairway_analytics.analytics.metrics import Overview
from fairway_analytics.analytics.round_summary import holes_with_context
from fairway_analytics.analytics.trends import linear_trend, recent_vs_older

Tone = Literal["good", "bad", "neutral"]


@dataclass
class Insight:
    title: str
    detail: str
    tone: Tone = "neutral"


def generate_insights(summary: pd.DataFrame, holes: pd.DataFrame, ov: Overview) -> list[Insight]:
    out: list[Insight] = []
    if summary.empty:
        return out
    h = holes[holes["round_id"].isin(summary["round_id"])]

    trend = linear_trend(summary)
    if trend is not None:
        per_month = trend.slope_per_30_days
        if per_month <= -0.3:
            out.append(Insight(
                "You're trending lower",
                f"Across {trend.rounds} rounds your score vs par is falling by about "
                f"{abs(per_month):.1f} strokes per 18 holes each month.", "good"))
        elif per_month >= 0.3:
            out.append(Insight(
                "Scores have crept up",
                f"Across {trend.rounds} rounds your score vs par is rising by about "
                f"{per_month:.1f} strokes per 18 holes each month.", "bad"))
        else:
            out.append(Insight(
                "Holding steady",
                f"Your scoring has been stable across {trend.rounds} rounds "
                f"(trend {per_month:+.1f} strokes per 18 holes per month).", "neutral"))

    table, k, _ = recent_vs_older(summary, holes)
    if not table.empty:
        table = table.sort_values("strength", ascending=False)
        best = table[table["improved"] == True]  # noqa: E712
        worst = table[table["improved"] == False]  # noqa: E712
        if not best.empty:
            row = best.iloc[0]
            out.append(Insight(
                f"Recent improvement: {row['metric'].lower()}",
                f"Last {k} rounds: {row['fmt'].format(row['recent'])} vs "
                f"{row['fmt'].format(row['older'])} before.", "good"))
        if not worst.empty:
            row = worst.iloc[0]
            out.append(Insight(
                f"Slipping lately: {row['metric'].lower()}",
                f"Last {k} rounds: {row['fmt'].format(row['recent'])} vs "
                f"{row['fmt'].format(row['older'])} before.", "bad"))

    pt = par_type_performance(h)
    if len(pt) >= 2 and pt["holes"].min() >= 9:
        worst_par = pt.sort_values("avg_to_par", ascending=False).iloc[0]
        out.append(Insight(
            f"Par {int(worst_par['par'])}s cost the most",
            f"You average {worst_par['avg_to_par']:+.2f} strokes over par on par "
            f"{int(worst_par['par'])}s ({int(worst_par['holes'])} holes).", "neutral"))

    if ov.three_putt_pct is not None and ov.holes_total >= 18:
        tone: Tone = "bad" if ov.three_putt_pct >= 10 else "good" if ov.three_putt_pct <= 5 else "neutral"
        detail = f"You three-putt on {ov.three_putt_pct:.0f}% of holes"
        if ov.putts_per_gir is not None:
            detail += f" and average {ov.putts_per_gir:.2f} putts when you hit the green in regulation"
        out.append(Insight("Putting", detail + ".", tone))

    if ov.penalties_per18 is not None and ov.penalties_per18 >= 1.5:
        out.append(Insight(
            "Penalty strokes add up",
            f"You average {ov.penalties_per18:.1f} penalty strokes per 18 holes - "
            "often the easiest strokes to save with safer targets.", "bad"))

    if ov.fir_pct is not None and ov.gir_pct is not None and ov.fir_opportunities >= 14:
        fir = h[(h["par"] >= 4) & h["fairway_hit"].notna() & h["green_in_regulation"].notna()]
        hit = fir[fir["fairway_hit"].astype(bool)]
        miss = fir[~fir["fairway_hit"].astype(bool)]
        if len(hit) >= 5 and len(miss) >= 5:
            g_hit = hit["green_in_regulation"].astype(bool).mean() * 100
            g_miss = miss["green_in_regulation"].astype(bool).mean() * 100
            if g_hit - g_miss >= 10:
                out.append(Insight(
                    "Fairways lead to greens",
                    f"You hit {g_hit:.0f}% of greens after finding the fairway vs "
                    f"{g_miss:.0f}% after missing it.", "neutral"))

    th = trouble_holes(holes_with_context(summary, h), min_plays=3, top=1)
    if not th.empty:
        row = th.iloc[0]
        out.append(Insight(
            "Toughest hole",
            f"Hole {int(row['hole_number'])} (par {int(row['par'])}) at {row['course_name']}: "
            f"{row['avg_to_par']:+.1f} vs par on average over {int(row['plays'])} plays.", "bad"))

    cp = course_performance(summary)
    cp = cp[cp["rounds"] >= 2]
    if len(cp) >= 2:
        row = cp.iloc[0]
        out.append(Insight(
            "Best course",
            f"You play {row['course_name']} best: {row['avg_to_par_per18']:+.1f} vs par per 18 holes "
            f"over {int(row['rounds'])} rounds.", "good"))
    return out
