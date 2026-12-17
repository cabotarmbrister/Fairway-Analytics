"""Headline statistics.

Conventions
-----------
* 9-hole and 18-hole rounds are never averaged together on raw score. Raw
  averages are reported per round type; cross-type comparisons use the
  explicitly labelled *per-18-holes* normalisation
  (``to_par x 18 / holes played``).
* Percentages are pooled (total successes / total opportunities), not an
  average of per-round percentages, so long and short rounds are weighted by
  the number of holes they actually contain.
* ``None`` means "not enough data" - callers should show a placeholder rather
  than a number.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

MIN_ROUNDS_FOR_STDDEV = 3


@dataclass
class TypedAverage:
    """Mean of a per-round value for one round type, with its sample size."""

    value: float | None
    n: int


@dataclass
class BestRound:
    round_id: int
    date: pd.Timestamp
    course_name: str
    holes_played: int
    score: int
    to_par: int


@dataclass
class Overview:
    rounds_total: int = 0
    rounds_18: int = 0
    rounds_9: int = 0
    avg_score: dict[int, TypedAverage] = field(default_factory=dict)
    avg_to_par: dict[int, TypedAverage] = field(default_factory=dict)
    avg_to_par_per18: float | None = None
    best_round: BestRound | None = None
    worst_round: BestRound | None = None
    avg_putts: dict[int, TypedAverage] = field(default_factory=dict)
    putts_per_hole: float | None = None
    putts_per18: float | None = None
    putts_per_gir: float | None = None
    three_putt_pct: float | None = None
    one_putt_pct: float | None = None
    fir_pct: float | None = None
    fir_opportunities: int = 0
    gir_pct: float | None = None
    gir_opportunities: int = 0
    scrambling_pct: float | None = None
    scrambling_opportunities: int = 0
    avg_penalties: dict[int, TypedAverage] = field(default_factory=dict)
    penalties_per18: float | None = None
    birdie_or_better_pct: float | None = None
    birdie_pct: float | None = None
    par_pct: float | None = None
    bogey_pct: float | None = None
    double_or_worse_pct: float | None = None
    std_score_18: float | None = None
    std_to_par_per18: float | None = None
    holes_total: int = 0


def _mean(series: pd.Series) -> float | None:
    s = series.dropna()
    return float(s.mean()) if len(s) else None


def _pct(numerator: float, denominator: float) -> float | None:
    return float(numerator) / float(denominator) * 100 if denominator else None


def typed_average(summary: pd.DataFrame, column: str) -> dict[int, TypedAverage]:
    """Mean of ``column`` separately for 18-hole and 9-hole rounds (NA ignored)."""
    out: dict[int, TypedAverage] = {}
    for holes in (18, 9):
        values = summary.loc[summary["holes_played"] == holes, column].dropna()
        out[holes] = TypedAverage(float(values.mean()) if len(values) else None, int(len(values)))
    return out


def _round_record(row: pd.Series) -> BestRound:
    return BestRound(
        round_id=int(row["round_id"]),
        date=row["date"],
        course_name=str(row["course_name"]),
        holes_played=int(row["holes_played"]),
        score=int(row["score"]),
        to_par=int(row["to_par"]),
    )


def best_and_worst(summary: pd.DataFrame) -> tuple[BestRound | None, BestRound | None]:
    """Lowest/highest raw score among 18-hole rounds (9-hole rounds if no 18s).

    Ties on score are broken by score relative to par, then the earlier date.
    """
    if summary.empty:
        return None, None
    pool = summary[summary["holes_played"] == 18]
    if pool.empty:
        pool = summary[summary["holes_played"] == 9]
    ordered = pool.sort_values(["score", "to_par", "date"])
    return _round_record(ordered.iloc[0]), _round_record(ordered.iloc[-1])


def hole_outcome(to_par: pd.Series) -> pd.Series:
    bins = pd.Series("Triple+", index=to_par.index, dtype="object")
    bins[to_par <= 2] = "Double bogey"
    bins[to_par == 1] = "Bogey"
    bins[to_par == 0] = "Par"
    bins[to_par == -1] = "Birdie"
    bins[to_par <= -2] = "Eagle or better"
    return bins


OUTCOME_ORDER = ["Eagle or better", "Birdie", "Par", "Bogey", "Double bogey", "Triple+"]


def overview(summary: pd.DataFrame, holes: pd.DataFrame) -> Overview:
    """Compute headline stats for the rounds in ``summary``.

    ``holes`` may contain extra rounds; it is restricted to ``summary``.
    """
    ov = Overview()
    if summary.empty:
        return ov
    h = holes[holes["round_id"].isin(summary["round_id"])]
    ov.rounds_total = len(summary)
    ov.rounds_18 = int((summary["holes_played"] == 18).sum())
    ov.rounds_9 = int((summary["holes_played"] == 9).sum())
    ov.holes_total = len(h)

    ov.avg_score = typed_average(summary, "score")
    ov.avg_to_par = typed_average(summary, "to_par")
    # Pooled per-hole average scaled to 18 holes.
    ov.avg_to_par_per18 = float(summary["to_par"].sum()) / float(summary["holes_recorded"].sum()) * 18
    ov.best_round, ov.worst_round = best_and_worst(summary)

    # Putting (holes with putts recorded only).
    putts = h["putts"].dropna().astype("float64")
    if len(putts):
        ov.putts_per_hole = float(putts.mean())
        ov.putts_per18 = ov.putts_per_hole * 18
        ov.three_putt_pct = _pct((putts >= 3).sum(), len(putts))
        ov.one_putt_pct = _pct((putts <= 1).sum(), len(putts))
    ov.avg_putts = typed_average(summary, "putts")
    gir_with_putts = h[(h["green_in_regulation"] == True) & h["putts"].notna()]  # noqa: E712
    if len(gir_with_putts):
        ov.putts_per_gir = float(gir_with_putts["putts"].astype("float64").mean())

    # Driving accuracy: par 4/5 holes with a recorded fairway result.
    fir = h[(h["par"] >= 4) & h["fairway_hit"].notna()]
    ov.fir_opportunities = len(fir)
    ov.fir_pct = _pct(fir["fairway_hit"].astype(bool).sum(), len(fir))

    gir = h[h["green_in_regulation"].notna()]
    ov.gir_opportunities = len(gir)
    ov.gir_pct = _pct(gir["green_in_regulation"].astype(bool).sum(), len(gir))

    # Scrambling: par or better on holes where the green was missed.
    missed = gir[~gir["green_in_regulation"].astype(bool)]
    ov.scrambling_opportunities = len(missed)
    ov.scrambling_pct = _pct((missed["strokes"] <= missed["par"]).sum(), len(missed))

    pens = h["penalty_strokes"].dropna().astype("float64")
    if len(pens):
        ov.penalties_per18 = float(pens.mean()) * 18
    ov.avg_penalties = typed_average(summary, "penalties")

    to_par = h["strokes"] - h["par"]
    n = len(to_par)
    if n:
        ov.birdie_or_better_pct = _pct((to_par <= -1).sum(), n)
        ov.birdie_pct = _pct((to_par == -1).sum(), n)
        ov.par_pct = _pct((to_par == 0).sum(), n)
        ov.bogey_pct = _pct((to_par == 1).sum(), n)
        ov.double_or_worse_pct = _pct((to_par >= 2).sum(), n)

    scores_18 = summary.loc[summary["holes_played"] == 18, "score"]
    if len(scores_18) >= MIN_ROUNDS_FOR_STDDEV:
        ov.std_score_18 = float(scores_18.std(ddof=1))
    if len(summary) >= MIN_ROUNDS_FOR_STDDEV:
        ov.std_to_par_per18 = float(summary["to_par_per18"].std(ddof=1))
    return ov
