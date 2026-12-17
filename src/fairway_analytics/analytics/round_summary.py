"""Per-round totals derived from hole-level data.

Missing-data rules
------------------
* ``score`` / ``par`` are always complete (strokes and par are required).
* Totals of optional stats (``putts``, ``penalties``) are only reported when
  *every* hole in the round recorded that stat; otherwise the total is NA,
  because a partial sum would understate it.
* Rate-style stats (``putts_per18``, ``fir_pct``, ``gir_pct`` ...) use only
  the holes where the stat was recorded as their denominator.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

HOLES_PER_ROUND_NORMALIZATION = 18

SUMMARY_COLUMNS = [
    "round_id", "date", "course_name", "tee_name", "holes_played", "is_sample", "notes",
    "par", "score", "to_par", "to_par_per18", "holes_recorded",
    "putts", "putts_recorded", "putts_per18",
    "fairways_hit", "fairways_possible", "fir_pct",
    "gir_hit", "gir_tracked", "gir_pct",
    "penalties", "penalties_recorded", "penalties_per18",
    "round_type",
]


def _safe_ratio(num: pd.Series, den: pd.Series) -> pd.Series:
    num = num.astype("float64")
    den = den.astype("float64")
    return (num / den.where(den > 0)).astype("float64")


def summarize_rounds(rounds: pd.DataFrame, holes: pd.DataFrame) -> pd.DataFrame:
    """One row per round with totals, normalised values and rates."""
    if rounds.empty:
        return pd.DataFrame(columns=SUMMARY_COLUMNS)

    h = holes.copy()
    h["putts_known"] = h["putts"].notna()
    h["pen_known"] = h["penalty_strokes"].notna()
    h["fir_eligible"] = (h["par"] >= 4) & h["fairway_hit"].notna()
    h["fir_hit"] = h["fir_eligible"] & h["fairway_hit"].fillna(False).astype(bool)
    h["gir_known"] = h["green_in_regulation"].notna()
    h["gir_hit"] = h["green_in_regulation"].fillna(False).astype(bool)
    h["putts_f"] = h["putts"].astype("float64")
    h["pen_f"] = h["penalty_strokes"].astype("float64")

    g = h.groupby("round_id")
    agg = pd.DataFrame(
        {
            "par": g["par"].sum(),
            "score": g["strokes"].sum(),
            "holes_recorded": g["hole_number"].count(),
            "putts_sum": g["putts_f"].sum(min_count=1),
            "putts_recorded": g["putts_known"].sum(),
            "fairways_hit": g["fir_hit"].sum(),
            "fairways_possible": g["fir_eligible"].sum(),
            "gir_hit": g["gir_hit"].sum(),
            "gir_tracked": g["gir_known"].sum(),
            "pen_sum": g["pen_f"].sum(min_count=1),
            "penalties_recorded": g["pen_known"].sum(),
        }
    ).reset_index()

    out = rounds.merge(agg, on="round_id", how="inner")
    out["to_par"] = out["score"] - out["par"]
    out["to_par_per18"] = out["to_par"] * HOLES_PER_ROUND_NORMALIZATION / out["holes_recorded"]

    complete_putts = out["putts_recorded"] == out["holes_recorded"]
    out["putts"] = out["putts_sum"].where(complete_putts)
    out["putts_per18"] = _safe_ratio(out["putts_sum"], out["putts_recorded"]) * 18

    complete_pen = out["penalties_recorded"] == out["holes_recorded"]
    out["penalties"] = out["pen_sum"].where(complete_pen)
    out["penalties_per18"] = _safe_ratio(out["pen_sum"], out["penalties_recorded"]) * 18

    out["fir_pct"] = _safe_ratio(out["fairways_hit"], out["fairways_possible"]) * 100
    out["gir_pct"] = _safe_ratio(out["gir_hit"], out["gir_tracked"]) * 100
    out["round_type"] = np.where(out["holes_played"] == 9, "9-hole", "18-hole")
    out = out.sort_values(["date", "round_id"]).reset_index(drop=True)
    for col in ("fairways_hit", "fairways_possible", "gir_hit", "gir_tracked",
                "putts_recorded", "penalties_recorded", "holes_recorded", "par", "score", "to_par"):
        out[col] = out[col].astype("int64")
    return out[SUMMARY_COLUMNS]


def holes_with_context(summary: pd.DataFrame, holes: pd.DataFrame) -> pd.DataFrame:
    """Hole rows restricted to the rounds in ``summary``, plus round context."""
    cols = ["round_id", "date", "course_name", "holes_played"]
    h = holes.merge(summary[cols], on="round_id", how="inner")
    h["to_par"] = h["strokes"] - h["par"]
    return h
