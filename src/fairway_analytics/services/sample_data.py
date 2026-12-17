"""Deterministic SYNTHETIC golf data for demos and testing.

None of these rounds are real. Courses are fictional. Rounds created from this
module are flagged ``is_sample=True`` and the UI labels them as sample data.
"""

from __future__ import annotations

import random
from datetime import date, timedelta

from fairway_analytics.services.round_input import HoleInput, RoundInput

# Fictional courses: par for holes 1..18.
SAMPLE_COURSES: dict[str, list[int]] = {
    "Willow Creek Golf Club": [4, 4, 3, 5, 4, 4, 3, 4, 5, 4, 3, 4, 5, 4, 4, 3, 4, 5],
    "Cedar Ridge Municipal": [4, 5, 3, 4, 4, 3, 4, 5, 4, 4, 4, 3, 5, 4, 4, 3, 5, 4],
    "Harbor Point Links": [5, 4, 4, 3, 4, 5, 3, 4, 4, 4, 5, 3, 4, 4, 3, 5, 4, 4],
    "Maple Hollow Nine": [4, 3, 5, 4, 4, 3, 4, 5, 4, 4, 3, 5, 4, 4, 3, 4, 5, 4],
}
# Per-course difficulty in strokes per hole relative to a baseline.
DIFFICULTY = {
    "Willow Creek Golf Club": 0.0,
    "Cedar Ridge Municipal": -0.12,
    "Harbor Point Links": 0.22,
    "Maple Hollow Nine": -0.05,
}
TEES = {"Willow Creek Golf Club": "White", "Cedar Ridge Municipal": "White",
        "Harbor Point Links": "Blue", "Maple Hollow Nine": "Red"}


def _hole(rng: random.Random, number: int, par: int, skill: float, track_fir: bool) -> HoleInput:
    """Simulate one hole for a mid-handicap golfer. ``skill`` ~ expected strokes over par."""
    fairway = None
    if par >= 4:
        fairway = rng.random() < 0.52 + 0.1 * (0.9 - skill)
    penalties = 1 if rng.random() < (0.06 + 0.04 * skill + (0.04 if fairway is False else 0)) else 0
    par_adj = {3: -0.06, 4: 0.0, 5: 0.07}.get(par, 0.0)
    gir_prob = max(0.05, 0.42 - 0.22 * skill + (0.08 if fairway else 0) + par_adj)
    gir = penalties == 0 and rng.random() < gir_prob
    if gir:
        putts = rng.choices([1, 2, 3], weights=[18, 68, 14 + 6 * skill])[0]
        to_green = par - 2 - (1 if par == 5 and rng.random() < 0.12 else 0)
    else:
        putts = rng.choices([1, 2, 3], weights=[34, 56, 10 + 6 * skill])[0]
        # Missed greens on par 5s are usually short-game recoveries (one extra shot).
        easy = 85 if par == 5 else 70
        extra = rng.choices([1, 2, 3], weights=[easy, 24 + 8 * skill, 6 + 4 * skill])[0]
        to_green = par - 2 + extra
    strokes = max(1, to_green + putts + penalties)
    return HoleInput(
        hole_number=number,
        par=par,
        strokes=strokes,
        putts=putts,
        fairway_hit=fairway if track_fir else None,
        green_in_regulation=gir,
        penalty_strokes=penalties,
    )


def generate_sample_rounds(seed: int = 7, end: date | None = None, count: int = 42) -> list[RoundInput]:
    """Roughly 10 months of synthetic rounds showing gradual improvement."""
    rng = random.Random(seed)
    end = end or date(2026, 10, 25)
    start = end - timedelta(days=300)
    days = sorted(rng.sample(range(0, 300), count))
    courses = list(SAMPLE_COURSES)
    rounds: list[RoundInput] = []
    for i, offset in enumerate(days):
        played_on = start + timedelta(days=offset)
        course = rng.choices(courses, weights=[40, 25, 15, 20])[0]
        nine = course == "Maple Hollow Nine" or rng.random() < 0.1
        progress = i / max(1, count - 1)
        skill = 1.2 - 0.7 * progress + DIFFICULTY[course] + rng.gauss(0, 0.15)
        if rng.random() < 0.08:  # the occasional bad day
            skill += 0.4
        pars = SAMPLE_COURSES[course]
        if nine:
            start_hole = 10 if (course != "Maple Hollow Nine" and rng.random() < 0.4) else 1
            numbers = range(start_hole, start_hole + 9)
        else:
            numbers = range(1, 19)
        track_fir = rng.random() > 0.12  # some rounds without fairway tracking
        holes = [_hole(rng, n, pars[n - 1], skill, track_fir) for n in numbers]
        if rng.random() < 0.08:  # a few rounds where putts were not recorded
            for h in holes:
                h.putts = None
        notes = rng.choice(["", "", "", "Windy", "Played with friends", "Greens were fast", "Early tee time"])
        rounds.append(
            RoundInput(
                played_on=played_on,
                course_name=course,
                tee_name=TEES[course],
                holes_played=len(holes),
                holes=holes,
                notes=notes or None,
                is_sample=True,
                source_ref=f"Sample round {i + 1}",
            )
        )
    return rounds
