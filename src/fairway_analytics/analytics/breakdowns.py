"""Group-level breakdowns: by course, by par type, by hole, by outcome."""

from __future__ import annotations

import pandas as pd

from fairway_analytics.analytics.metrics import OUTCOME_ORDER, hole_outcome


def scoring_distribution(holes: pd.DataFrame) -> pd.DataFrame:
    """Share of holes in each outcome bucket (eagle ... triple bogey+).

    Columns: ``outcome``, ``holes``, ``pct``.
    """
    if holes.empty:
        return pd.DataFrame({"outcome": OUTCOME_ORDER, "holes": 0, "pct": 0.0})
    outcome = hole_outcome(holes["strokes"] - holes["par"])
    counts = outcome.value_counts().reindex(OUTCOME_ORDER, fill_value=0)
    total = int(counts.sum())
    return pd.DataFrame(
        {
            "outcome": OUTCOME_ORDER,
            "holes": counts.values.astype(int),
            "pct": counts.values / total * 100,
        }
    )


def par_type_performance(holes: pd.DataFrame) -> pd.DataFrame:
    """Average performance on par 3s, 4s and 5s.

    Columns: ``par``, ``holes``, ``avg_strokes``, ``avg_to_par``,
    ``birdie_or_better_pct``, ``par_pct``, ``bogey_pct``, ``double_plus_pct``,
    ``putts_per_hole`` (holes with putts recorded), ``gir_pct``.
    """
    rows = []
    for par, grp in holes.groupby("par"):
        tp = grp["strokes"] - grp["par"]
        putts = grp["putts"].dropna().astype("float64")
        gir = grp["green_in_regulation"].dropna().astype(bool)
        rows.append(
            {
                "par": int(par),
                "holes": len(grp),
                "avg_strokes": float(grp["strokes"].mean()),
                "avg_to_par": float(tp.mean()),
                "birdie_or_better_pct": float((tp <= -1).mean() * 100),
                "par_pct": float((tp == 0).mean() * 100),
                "bogey_pct": float((tp == 1).mean() * 100),
                "double_plus_pct": float((tp >= 2).mean() * 100),
                "putts_per_hole": float(putts.mean()) if len(putts) else None,
                "gir_pct": float(gir.mean() * 100) if len(gir) else None,
            }
        )
    return pd.DataFrame(
        rows,
        columns=["par", "holes", "avg_strokes", "avg_to_par", "birdie_or_better_pct", "par_pct",
                 "bogey_pct", "double_plus_pct", "putts_per_hole", "gir_pct"],
    )


def course_performance(summary: pd.DataFrame) -> pd.DataFrame:
    """Per-course results.

    ``avg_to_par_per18`` is pooled: total strokes over par / total holes x 18.
    ``avg_score_18`` uses 18-hole rounds only (NA when none).
    Percentages are pooled over the holes where the stat was recorded.
    """
    cols = ["course_name", "rounds", "rounds_18", "avg_score_18", "best_score_18",
            "avg_to_par_per18", "best_to_par_per18", "fir_pct", "gir_pct", "putts_per18",
            "last_played"]
    if summary.empty:
        return pd.DataFrame(columns=cols)
    rows = []
    for course, grp in summary.groupby("course_name"):
        g18 = grp[grp["holes_played"] == 18]
        putts_holes = grp["putts_recorded"].sum()
        rows.append(
            {
                "course_name": course,
                "rounds": len(grp),
                "rounds_18": len(g18),
                "avg_score_18": float(g18["score"].mean()) if len(g18) else None,
                "best_score_18": int(g18["score"].min()) if len(g18) else None,
                "avg_to_par_per18": float(grp["to_par"].sum() / grp["holes_recorded"].sum() * 18),
                "best_to_par_per18": float(grp["to_par_per18"].min()),
                "fir_pct": float(grp["fairways_hit"].sum() / grp["fairways_possible"].sum() * 100)
                if grp["fairways_possible"].sum() else None,
                "gir_pct": float(grp["gir_hit"].sum() / grp["gir_tracked"].sum() * 100)
                if grp["gir_tracked"].sum() else None,
                "putts_per18": float((grp["putts_per18"] * grp["putts_recorded"]).sum() / putts_holes)
                if putts_holes else None,
                "last_played": grp["date"].max(),
            }
        )
    return pd.DataFrame(rows, columns=cols).sort_values("avg_to_par_per18").reset_index(drop=True)


def trouble_holes(holes_ctx: pd.DataFrame, min_plays: int = 2, top: int = 8) -> pd.DataFrame:
    """Holes (course + hole number) with the highest average score to par.

    Only holes played at least ``min_plays`` times are considered.
    Expects the output of :func:`round_summary.holes_with_context`.
    """
    cols = ["course_name", "hole_number", "par", "plays", "avg_strokes", "avg_to_par", "double_plus_pct"]
    if holes_ctx.empty:
        return pd.DataFrame(columns=cols)
    g = holes_ctx.groupby(["course_name", "hole_number"])
    df = pd.DataFrame(
        {
            "par": g["par"].agg(lambda s: int(s.mode().iloc[0])),
            "plays": g["strokes"].count(),
            "avg_strokes": g["strokes"].mean(),
            "avg_to_par": g["to_par"].mean(),
            "double_plus_pct": g["to_par"].agg(lambda s: float((s >= 2).mean() * 100)),
        }
    ).reset_index()
    df = df[df["plays"] >= min_plays]
    return df.sort_values(["avg_to_par", "plays"], ascending=[False, False]).head(top).reset_index(drop=True)[cols]


def best_worst_rounds(summary: pd.DataFrame, n: int = 5) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Best and worst rounds ranked by score to par per 18 holes (comparable across types)."""
    if summary.empty:
        return summary, summary
    ordered = summary.sort_values(["to_par_per18", "date"])
    return ordered.head(n).reset_index(drop=True), ordered.iloc[::-1].head(n).reset_index(drop=True)
