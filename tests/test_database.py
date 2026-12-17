from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from fairway_analytics.database import LATEST_SCHEMA_VERSION, Database
from fairway_analytics.database.migrations import SchemaTooNewError
from fairway_analytics.models import Course, HoleStat, Round
from fairway_analytics.services.round_service import RoundService
from tests.conftest import make_round


def test_creates_schema_and_version(db: Database) -> None:
    tables = set(inspect(db.engine).get_table_names())
    assert {"courses", "rounds", "hole_stats"} <= tables
    with db.engine.connect() as conn:
        assert conn.execute(text("PRAGMA user_version")).scalar_one() == LATEST_SCHEMA_VERSION
        assert conn.execute(text("PRAGMA foreign_keys")).scalar_one() == 1


def test_data_persists_across_sessions(tmp_path: Path) -> None:
    path = tmp_path / "persist.db"
    first = Database(path)
    RoundService(first).create_round(make_round())
    first.dispose()

    second = Database(path)  # simulates closing and reopening the app
    assert RoundService(second).count_rounds() == 1
    rounds, holes = RoundService(second).load_frames()
    assert len(holes) == 18
    second.dispose()


def test_unique_hole_per_round_enforced(db: Database) -> None:
    rid, _ = RoundService(db).create_round(make_round())
    with pytest.raises(IntegrityError), db.session() as s:
        s.add(HoleStat(round_id=rid, hole_number=1, par=4, strokes=4))


def test_foreign_keys_enforced(db: Database) -> None:
    with pytest.raises(IntegrityError), db.session() as s:
        s.add(HoleStat(round_id=999, hole_number=1, par=4, strokes=4))


def test_check_constraints(db: Database) -> None:
    rid, _ = RoundService(db).create_round(make_round())
    with pytest.raises(IntegrityError), db.session() as s:
        s.get(Round, rid).holes[0].putts = -1  # type: ignore[union-attr]


def test_course_names_unique_case_insensitive(db: Database) -> None:
    svc = RoundService(db)
    svc.create_round(make_round(course="Pine Valley"))
    svc.create_round(make_round(course="  pine   valley ", played_on=make_round().played_on.replace(day=2)))
    with db.session() as s:
        assert s.query(Course).count() == 1


def test_failed_transaction_rolls_back(db: Database) -> None:
    with pytest.raises(RuntimeError), db.session() as s:
        s.add(Course(name="Ghost", name_key="ghost"))
        s.flush()
        raise RuntimeError("boom")
    with db.session() as s:
        assert s.query(Course).count() == 0


def test_refuses_database_from_newer_version(tmp_path: Path) -> None:
    path = tmp_path / "future.db"
    Database(path).dispose()
    conn = sqlite3.connect(path)
    conn.execute(f"PRAGMA user_version = {LATEST_SCHEMA_VERSION + 1}")
    conn.commit()
    conn.close()
    with pytest.raises(SchemaTooNewError):
        Database(path)
