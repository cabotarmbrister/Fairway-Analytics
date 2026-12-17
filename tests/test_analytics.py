"""Analytics with small hand-computed datasets."""

from __future__ import annotations

from datetime import date

import pandas as pd
import pytest

from fairway_analytics.analytics.breakdowns import (
    best_worst_rounds,
    course_performance,
    par_type_performance,
    scoring_distribution,
    trouble_holes,
)
from fairway_analytics.analytics.filters import RoundFilter
from fairway_analytics.analytics.insights import generate_insights
from fairway_analytics.analytics.metrics import overview
from fairway_analytics.analytics.round_summary import holes_with_context, summarize_rounds
from fairway_analytics.analytics.trends import (
    linear_trend,
    monthly_average,
    recent_vs_older,
    rolling_mean,
    rolling_pooled_pct,
    score_series_for,
)
from fairway_analytics.database import Database
from fairway_analytics.services.round_service import RoundService
from tests.conftest import PARS_9, PARS_18, make_round

# Round A: 18 holes, par 72, every hole bogey -> 90 (+18).
#   putts 2 on every hole (36), fairways: hit on 7 of 14 eligible, GIR on 6 of 18, penalties 1 on 2 holes.
# Round B: 9 holes, par 36, all pars -> 36 (E). Putts recorded on only 8 holes. No fairway/GIR data.


@pytest.fixture
def frames(db: Database) -> tuple[pd.DataFrame, pd.DataFrame]:
    svc = RoundService(db)
    eligible = [p >= 4 for p in PARS_18]
    fir: list[bool | None] = []
    hits = 0
    for e in eligible:
        if e:
            fir.append(hits < 7)
            hits += 1
        else:
            fir.append(None)
    gir = [i < 6 for i in range(18)]
    pen = [1, 1] + [0] * 16
    svc.create_round(make_round(date(2026, 3, 1), "Alpha", PARS_18, putts=[2] * 18, fir=fir, gir=gir, pen=pen))
    putts9: list[int | None] = [2] * 8 + [None]
    svc.create_round(make_round(date(2026, 3, 8), "Beta", PARS_9, strokes=PARS_9, putts=putts9))
    return svc.load_frames()


def test_round_summary(frames: tuple[pd.DataFrame, pd.DataFrame]) -> None:
    rounds, holes = frames
    s = summarize_rounds(rounds, holes).set_index("course_name")
    a, b = s.loc["Alpha"], s.loc["Beta"]
    assert (a["score"], a["par"], a["to_par"]) == (90, 72, 18)
    assert a["putts"] == 36 and a["putts_per18"] == 36
    assert (a["fairways_hit"], a["fairways_possible"]) == (7, 14)
    assert a["fir_pct"] == pytest.approx(50.0)
    assert (a["gir_hit"], a["gir_tracked"]) == (6, 18)
    assert a["penalties"] == 2
    # Round B: partial putts -> no round total, per-18 rate uses recorded holes only.
    assert (b["score"], b["to_par"]) == (36, 0)
    assert pd.isna(b["putts"])
    assert b["putts_per18"] == pytest.approx(36.0)  # 16 putts / 8 holes * 18
    assert b["fairways_possible"] == 0 and pd.isna(b["fir_pct"])
    assert b["gir_tracked"] == 0 and pd.isna(b["gir_pct"])
    assert pd.isna(b["penalties"]) and pd.isna(b["penalties_per18"])
    assert b["to_par_per18"] == 0


def test_overview_separates_9_and_18(frames: tuple[pd.DataFrame, pd.DataFrame]) -> None:
    rounds, holes = frames
    ov = overview(summarize_rounds(rounds, holes), holes)
    assert ov.rounds_total == 2 and ov.rounds_18 == 1 and ov.rounds_9 == 1
    assert ov.avg_score[18].value == 90 and ov.avg_score[9].value == 36  # never averaged together
    # Pooled: 18 over par across 27 holes -> 12 per 18 holes.
    assert ov.avg_to_par_per18 == pytest.approx(12.0)
    assert ov.best_round is not None and ov.best_round.score == 90  # best 18-hole round
    # Fairways / GIR denominators are only holes where the stat was recorded.
    assert ov.fir_pct == pytest.approx(50.0) and ov.fir_opportunities == 14
    assert ov.gir_pct == pytest.approx(100 * 6 / 18) and ov.gir_opportunities == 18
    # Putts: 52 putts over 26 recorded holes.
    assert ov.putts_per_hole == pytest.approx(2.0)
    assert ov.avg_putts[18].value == 36 and ov.avg_putts[9].value is None
    assert ov.putts_per_gir == pytest.approx(2.0)
    assert ov.three_putt_pct == 0
    # Penalties: only round A recorded them (2 over 18 holes).
    assert ov.penalties_per18 == pytest.approx(2.0)
    # Hole outcomes: 18 bogeys + 9 pars out of 27 holes.
    assert ov.bogey_pct == pytest.approx(100 * 18 / 27)
    assert ov.par_pct == pytest.approx(100 * 9 / 27)
    assert ov.birdie_pct == 0 and ov.double_or_worse_pct == 0
    # Scrambling: 12 missed greens in round A, all bogeys -> 0%.
    assert ov.scrambling_opportunities == 12 and ov.scrambling_pct == 0
    assert ov.std_score_18 is None  # needs 3+ rounds


def test_empty_data_returns_placeholders(db: Database) -> None:
    rounds, holes = RoundService(db).load_frames()
    s = summarize_rounds(rounds, holes)
    ov = overview(s, holes)
    assert ov.rounds_total == 0 and ov.fir_pct is None and ov.best_round is None
    assert generate_insights(s, holes, ov) == []


def test_distribution_and_par_types(frames: tuple[pd.DataFrame, pd.DataFrame]) -> None:
    rounds, holes = frames
    dist = scoring_distribution(holes).set_index("outcome")
    assert dist.loc["Bogey", "holes"] == 18 and dist.loc["Par", "holes"] == 9
    assert dist["pct"].sum() == pytest.approx(100)
    pt = par_type_performance(holes).set_index("par")
    # Par 3s: 4 in round A (bogey) + 2 in round B (par) -> avg +4/6.
    assert pt.loc[3, "holes"] == 6
    assert pt.loc[3, "avg_to_par"] == pytest.approx(4 / 6)


def test_course_performance_and_trouble_holes(db: Database) -> None:
    svc = RoundService(db)
    strokes = [p for p in PARS_18]
    strokes[6] = 7  # hole 7 (par 3) is a disaster every time
    for day in (1, 2, 3):
        svc.create_round(make_round(date(2026, 4, day), "Gamma", PARS_18, strokes=strokes))
    rounds, holes = svc.load_frames()
    s = summarize_rounds(rounds, holes)
    cp = course_performance(s).iloc[0]
    assert cp["rounds"] == 3 and cp["avg_score_18"] == 76 and cp["avg_to_par_per18"] == 4
    th = trouble_holes(holes_with_context(s, holes), min_plays=2)
    assert th.iloc[0]["hole_number"] == 7 and th.iloc[0]["avg_to_par"] == 4


def test_std_dev_rolling_and_trend(db: Database) -> None:
    svc = RoundService(db)
    # Scores 80, 84, 88, 92, 96 on days 0, 7, ... -> improving backwards; check maths.
    for i, extra in enumerate([8, 12, 16, 20, 24]):
        strokes = [p for p in PARS_18]
        for k in range(extra):
            strokes[k % 18] += 1
        svc.create_round(make_round(date(2026, 1, 1 + 7 * i), "Delta", PARS_18, strokes=strokes))
    rounds, holes = svc.load_frames()
    s = summarize_rounds(rounds, holes)
    ov = overview(s, holes)
    assert ov.std_score_18 == pytest.approx(pd.Series([80, 84, 88, 92, 96]).std(ddof=1))
    r5 = rolling_mean(s, "score", 5)
    assert r5.isna().sum() == 4 and r5.iloc[-1] == 88
    r3 = rolling_mean(s, "score", 3)
    assert list(r3.dropna()) == [84, 88, 92]
    trend = linear_trend(s)
    assert trend is not None
    assert trend.slope_per_30_days == pytest.approx(4 / 7 * 30)  # +4 strokes per week, getting worse
    best, worst = best_worst_rounds(s, 2)
    assert list(best["score"]) == [80, 84] and list(worst["score"]) == [96, 92]
    table, k, n_old = recent_vs_older(s, holes)
    assert (k, n_old) == (2, 3)
    row = table.set_index("metric").loc["Score vs par (per 18)"]
    assert row["recent"] == pytest.approx(22) and row["older"] == pytest.approx(12)
    assert not row["improved"]  # scores went up = worse
    monthly = monthly_average(s, "score")
    assert monthly["rounds"].sum() == 5


def test_rolling_pooled_pct_skips_untracked_rounds() -> None:
    s = pd.DataFrame({
        "date": pd.to_datetime(["2026-01-01", "2026-01-02", "2026-01-03"]),
        "round_id": [1, 2, 3],
        "hit": [5, 0, 9],
        "opp": [10, 0, 10],
    })
    roll = rolling_pooled_pct(s, "hit", "opp", 2)
    assert pd.isna(roll.iloc[0]) and pd.isna(roll.iloc[1])
    assert roll.iloc[2] == pytest.approx(70.0)  # (5 + 9) / (10 + 10)


def test_score_series_normalises_only_when_mixed(frames: tuple[pd.DataFrame, pd.DataFrame]) -> None:
    rounds, holes = frames
    s = summarize_rounds(rounds, holes)
    assert score_series_for(s).column == "to_par_per18"
    assert score_series_for(s[s["holes_played"] == 18]).column == "score"


def test_filters(frames: tuple[pd.DataFrame, pd.DataFrame]) -> None:
    rounds, holes = frames
    s = summarize_rounds(rounds, holes)
    assert len(RoundFilter(round_type="9-hole").apply(s)) == 1
    assert len(RoundFilter(course="Alpha").apply(s)) == 1
    assert len(RoundFilter(start=date(2026, 3, 5)).apply(s)) == 1
    assert len(RoundFilter(end=date(2026, 2, 1)).apply(s)) == 0
