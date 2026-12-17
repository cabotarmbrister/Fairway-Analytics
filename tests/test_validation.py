from __future__ import annotations

from datetime import date, timedelta

from fairway_analytics.services.round_input import round_fingerprint
from fairway_analytics.services.validation import validate_round
from tests.conftest import PARS_9, make_round


def test_valid_18_and_9_hole_rounds() -> None:
    assert validate_round(make_round()).ok
    assert validate_round(make_round(pars=PARS_9)).ok
    assert validate_round(make_round(pars=PARS_9, start_hole=10)).ok  # back nine


def test_wrong_number_of_holes() -> None:
    r = make_round()
    r.holes.pop()
    check = validate_round(r)
    assert not check.ok
    assert "17 holes were entered" in check.errors[0]


def test_duplicate_hole_entries_rejected() -> None:
    r = make_round()
    r.holes[1].hole_number = 1
    check = validate_round(r)
    assert any("more than once: 1" in e for e in check.errors)


def test_hole_numbers_out_of_range() -> None:
    r = make_round(pars=PARS_9, start_hole=12)  # would be holes 12..20
    assert any("between 1 and 18" in e for e in validate_round(r).errors)


def test_value_rules() -> None:
    r = make_round()
    r.holes[0].strokes = 0
    r.holes[1].putts = -1
    r.holes[2].penalty_strokes = -2
    r.holes[3].putts = 9  # more than strokes (6)
    errors = " ".join(validate_round(r).errors)
    assert "strokes must be at least 1" in errors
    assert "putts cannot be negative" in errors
    assert "penalty strokes cannot be negative" in errors
    assert "cannot exceed strokes" in errors


def test_dates() -> None:
    future = make_round(played_on=date.today() + timedelta(days=10))
    assert any("in the future" in e for e in validate_round(future).errors)
    ancient = make_round(played_on=date(1850, 1, 1))
    assert not validate_round(ancient).ok


def test_fairway_on_par_3_is_cleared_with_warning() -> None:
    fir = [True] * 18
    r = make_round(fir=fir)
    check = validate_round(r)
    assert check.ok
    par3 = [h for h in r.holes if h.par == 3]
    assert all(h.fairway_hit is None for h in par3)
    assert len(check.warnings) == len(par3)


def test_course_required_and_trimmed() -> None:
    assert not validate_round(make_round(course="   ")).ok
    r = make_round(course="  Pine   Valley ")
    validate_round(r)
    assert r.course_name == "Pine Valley"


def test_fingerprint_ignores_notes_but_not_scores() -> None:
    a, b = make_round(), make_round()
    b.notes = "different note"
    assert round_fingerprint(a) == round_fingerprint(b)
    b.holes[0].strokes += 1
    assert round_fingerprint(a) != round_fingerprint(b)
    c = make_round(course="TEST course")  # case-insensitive course match
    assert round_fingerprint(a) == round_fingerprint(c)
