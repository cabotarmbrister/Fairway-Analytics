from __future__ import annotations

from datetime import date

import pytest

from fairway_analytics.database import Database
from fairway_analytics.services.round_service import RoundNotFoundError, RoundService
from fairway_analytics.services.validation import RoundValidationError
from tests.conftest import PARS_9, make_round


def test_create_and_read_round(db: Database) -> None:
    svc = RoundService(db)
    rid, check = svc.create_round(make_round(putts=[2] * 18))
    assert check.ok
    r = svc.get_round_input(rid)
    assert r.course_name == "Test Course"
    assert r.holes_played == 18
    assert r.total_strokes == 90 and r.total_par == 72
    assert all(h.putts == 2 for h in r.holes)


def test_edit_round(db: Database) -> None:
    svc = RoundService(db)
    rid, _ = svc.create_round(make_round())
    edited = svc.get_round_input(rid)
    edited.course_name = "New Course"
    edited.holes[0].strokes = 3  # birdie on hole 1
    edited.notes = "Updated"
    svc.update_round(rid, edited)

    again = svc.get_round_input(rid)
    assert again.course_name == "New Course"
    assert again.holes[0].strokes == 3
    assert again.total_strokes == 88
    assert again.notes == "Updated"
    # The now-unused original course is removed.
    assert svc.course_names() == ["New Course"]


def test_edit_can_change_hole_layout(db: Database) -> None:
    svc = RoundService(db)
    rid, _ = svc.create_round(make_round())
    nine = make_round(pars=PARS_9)
    svc.update_round(rid, nine)
    assert svc.get_round_input(rid).holes_played == 9
    _, holes = svc.load_frames()
    assert len(holes) == 9


def test_delete_round_cascades(db: Database) -> None:
    svc = RoundService(db)
    rid, _ = svc.create_round(make_round())
    keep, _ = svc.create_round(make_round(played_on=date(2026, 5, 2), course="Other"))
    svc.delete_round(rid)
    rounds, holes = svc.load_frames()
    assert list(rounds["round_id"]) == [keep]
    assert set(holes["round_id"]) == {keep}
    assert svc.course_names() == ["Other"]
    with pytest.raises(RoundNotFoundError):
        svc.delete_round(rid)


def test_invalid_round_is_not_saved(db: Database) -> None:
    svc = RoundService(db)
    bad = make_round()
    bad.holes[3].par = 9
    with pytest.raises(RoundValidationError) as info:
        svc.create_round(bad)
    assert any("par must be between" in e for e in info.value.errors)
    assert svc.count_rounds() == 0


def test_similar_rounds_and_default_pars(db: Database) -> None:
    svc = RoundService(db)
    rid, _ = svc.create_round(make_round())
    assert svc.similar_rounds(make_round()) == [rid]
    assert svc.similar_rounds(make_round(), exclude_id=rid) == []
    assert svc.similar_rounds(make_round(played_on=date(2026, 6, 1))) == []
    pars = svc.default_pars("test course")
    assert pars[3] == 3 and len(pars) == 18


def test_sample_rounds_can_be_removed(db: Database) -> None:
    svc = RoundService(db)
    sample = make_round(course="Fictional")
    sample.is_sample = True
    svc.create_round(sample)
    svc.create_round(make_round(played_on=date(2026, 5, 9)))
    assert svc.count_sample_rounds() == 1
    assert svc.delete_sample_rounds() == 1
    assert svc.count_rounds() == 1
    assert svc.course_names() == ["Test Course"]


def test_missing_stats_stay_missing(db: Database) -> None:
    svc = RoundService(db)
    putts: list[int | None] = [2] * 18
    putts[5] = None
    svc.create_round(make_round(putts=putts))
    _, holes = svc.load_frames()
    assert holes["putts"].isna().sum() == 1
    assert holes["penalty_strokes"].isna().all()
    assert holes["fairway_hit"].isna().all()
