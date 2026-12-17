from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from openpyxl import load_workbook

from fairway_analytics.database import Database
from fairway_analytics.services.backup_service import (
    BackupError,
    auto_backup,
    backup_database,
    inspect_backup,
    restore_database,
)
from fairway_analytics.services.export_service import export_csv, export_excel
from fairway_analytics.services.import_service import ImportService
from fairway_analytics.services.round_service import RoundService
from fairway_analytics.services.sample_data import generate_sample_rounds
from fairway_analytics.services.template_service import build_template
from tests.conftest import PARS_9, make_round


def test_backup_and_restore(db: Database, tmp_path: Path) -> None:
    svc = RoundService(db)
    svc.create_round(make_round())
    backup = backup_database(db, tmp_path / "backup.db")
    assert inspect_backup(backup) == 1

    svc.create_round(make_round(date(2026, 6, 1), "Later"))
    assert svc.count_rounds() == 2
    safety = restore_database(db, backup)
    assert svc.count_rounds() == 1  # same Database object keeps working after restore
    assert inspect_backup(safety) == 2  # previous data was preserved


def test_restore_rejects_bad_files(db: Database, tmp_path: Path) -> None:
    junk = tmp_path / "junk.db"
    junk.write_text("hello")
    with pytest.raises(BackupError, match="not a SQLite"):
        inspect_backup(junk)
    import sqlite3

    other = tmp_path / "other.db"
    sqlite3.connect(other).execute("CREATE TABLE x (y)").connection.commit()
    with pytest.raises(BackupError, match="does not contain"):
        restore_database(db, other)


def test_auto_backup_keeps_one_per_day(db: Database) -> None:
    first = auto_backup(db)
    second = auto_backup(db)
    assert first == second and first is not None and first.exists()


def test_excel_export_round_trips(db: Database, tmp_path: Path) -> None:
    svc = RoundService(db)
    svc.create_round(make_round(putts=[2] * 18, pen=[0] * 18))
    svc.create_round(make_round(date(2026, 5, 3), "Nine", PARS_9, putts=[1] * 9))
    rounds, holes = svc.load_frames()
    path = export_excel(tmp_path / "export.xlsx", rounds, holes)
    wb = load_workbook(path)
    assert {"Rounds", "Holes", "Round Summary"} <= set(wb.sheetnames)
    assert wb["Holes"].max_row == 1 + 27

    # Importing your own export into a fresh database recreates the same data...
    fresh = Database(tmp_path / "fresh.db")
    importer = ImportService(fresh)
    assert importer.commit(importer.preview([path])).created == 2
    r2, h2 = RoundService(fresh).load_frames()
    assert sorted(h2["strokes"]) == sorted(holes["strokes"])
    assert h2["putts"].sum() == holes["putts"].sum()
    fresh.dispose()
    # ...and re-importing it into the original database creates no duplicates.
    preview = ImportService(db).preview([path])
    assert len(preview.duplicates) == 2 and not preview.new


def test_csv_export_round_trips(db: Database, tmp_path: Path) -> None:
    svc = RoundService(db)
    svc.create_round(make_round(fir=[True] * 18))
    rounds, holes = svc.load_frames()
    path = export_csv(tmp_path / "export.csv", rounds, holes)
    assert len(path.read_text(encoding="utf-8-sig").strip().splitlines()) == 19
    preview = ImportService(db).preview([path])
    assert len(preview.duplicates) == 1


def test_template_and_sample_data_are_valid(db: Database, tmp_path: Path) -> None:
    wb = load_workbook(build_template(tmp_path / "t.xlsx"))
    assert wb.sheetnames == ["Instructions", "Rounds", "Holes"]
    assert [c.value for c in wb["Holes"][1]][:4] == ["round_id", "hole_number", "par", "strokes"]

    rounds = generate_sample_rounds()
    assert rounds == generate_sample_rounds()  # deterministic
    preview = ImportService(db).preview_inputs(rounds, "sample")
    assert not preview.invalid and len(preview.new) == len(rounds)
    assert all(r.is_sample for r in rounds)
