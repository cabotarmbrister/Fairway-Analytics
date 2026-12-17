from __future__ import annotations

import csv
from datetime import date, datetime
from pathlib import Path

import pytest

from fairway_analytics.database import Database
from fairway_analytics.services.import_service import ImportFileError, ImportService, parse_bool, parse_date
from fairway_analytics.services.round_service import RoundService
from fairway_analytics.services.template_service import build_template
from tests.conftest import PARS_9, PARS_18, hole_rows, write_workbook


def _two_round_workbook(path: Path) -> Path:
    rounds = [
        [1, datetime(2026, 4, 10), "Willow Creek", "White", 18, "first"],
        [2, "2026-04-17", "Cedar Ridge", "Blue", 9, None],
    ]
    holes = hole_rows(1, PARS_18, extra=1) + hole_rows(2, PARS_9, extra=0, putts=None, fir=None, gir=None, pen=None)
    return write_workbook(path, rounds, holes)


def test_excel_import_end_to_end(db: Database, tmp_path: Path) -> None:
    importer = ImportService(db)
    preview = importer.preview([_two_round_workbook(tmp_path / "rounds.xlsx")])
    assert len(preview.new) == 2 and not preview.invalid
    result = importer.commit(preview)
    assert result.created == 2

    rounds, holes = RoundService(db).load_frames()
    assert sorted(rounds["course_name"]) == ["Cedar Ridge", "Willow Creek"]
    assert len(holes) == 27
    nine = holes[holes["round_id"] == rounds.loc[rounds["holes_played"] == 9, "round_id"].iloc[0]]
    # Blank optional cells are stored as missing, not zero.
    assert nine["putts"].isna().all() and nine["penalty_strokes"].isna().all()
    assert nine["green_in_regulation"].isna().all()


def test_reimport_detects_duplicates(db: Database, tmp_path: Path) -> None:
    importer = ImportService(db)
    path = _two_round_workbook(tmp_path / "rounds.xlsx")
    importer.commit(importer.preview([path]))
    again = importer.preview([path])
    assert len(again.duplicates) == 2 and not again.new
    result = importer.commit(again)
    assert result.created == 0 and result.skipped_duplicates == 2
    assert RoundService(db).count_rounds() == 2


def test_changed_round_is_flagged_as_conflict(db: Database, tmp_path: Path) -> None:
    importer = ImportService(db)
    importer.commit(importer.preview([_two_round_workbook(tmp_path / "a.xlsx")]))
    # Same date + course, but a corrected score on one hole.
    rounds = [[1, datetime(2026, 4, 10), "Willow Creek", "White", 18, None]]
    holes = hole_rows(1, PARS_18, extra=1)
    holes[0][3] = 3
    path = write_workbook(tmp_path / "b.xlsx", rounds, holes)

    preview = importer.preview([path])
    assert len(preview.conflicts) == 1 and not preview.new
    assert importer.commit(preview).skipped_conflicts == 1  # default: leave existing alone

    preview = importer.preview([path])
    result = importer.commit(preview, replace_conflicts=True)
    assert result.updated == 1
    assert RoundService(db).count_rounds() == 2
    r = RoundService(db).get_round_input(preview.conflicts[0].existing_id)  # type: ignore[arg-type]
    assert r.holes[0].strokes == 3


def test_duplicate_hole_rows_are_rejected(db: Database, tmp_path: Path) -> None:
    holes = hole_rows(1, PARS_18)
    holes[5][1] = 5  # hole 6 typed as hole 5 again
    path = write_workbook(tmp_path / "dup.xlsx", [[1, "2026-04-10", "X", "White", 18, None]], holes)
    preview = ImportService(db).preview([path])
    assert len(preview.invalid) == 1
    assert any("more than once: 5" in e for e in preview.invalid[0].errors)


@pytest.mark.parametrize(
    ("round_row", "mutate", "message"),
    [
        ([1, "not a date", "X", "W", 18, None], None, "not a valid date"),
        ([1, "2026-04-10", None, "W", 18, None], None, "course_name is required"),
        ([1, "2026-04-10", "X", "W", 12, None], None, "must be 9 or 18"),
        ([1, "2026-04-10", "X", "W", 18, None], (3, "five"), "strokes must be a whole number"),
        ([1, "2026-04-10", "X", "W", 18, None], (2, 0), "par must be between"),
        ([1, "2026-04-10", "X", "W", 18, None], (4, -1), "putts cannot be negative"),
        ([1, "2026-04-10", "X", "W", 18, None], (5, "maybe"), "must be Yes or No"),
        ([1, "2026-04-10", "X", "W", 18, None], (7, -2), "penalty strokes cannot be negative"),
    ],
)
def test_invalid_inputs(db: Database, tmp_path: Path, round_row: list, mutate: tuple | None, message: str) -> None:
    holes = hole_rows(1, PARS_18)
    if mutate:
        col, value = mutate
        holes[0][col] = value
    path = write_workbook(tmp_path / "bad.xlsx", [round_row], holes)
    preview = ImportService(db).preview([path])
    assert len(preview.invalid) == 1, preview.plans
    assert any(message in e for e in preview.invalid[0].errors), preview.invalid[0].errors


def test_orphan_hole_rows_and_missing_round_ids(db: Database, tmp_path: Path) -> None:
    rounds = [[1, "2026-04-10", "X", "W", 18, None], [None, "2026-04-11", "X", "W", 18, None]]
    holes = hole_rows(1, PARS_18) + hole_rows(7, PARS_9)
    preview = ImportService(db).preview([write_workbook(tmp_path / "o.xlsx", rounds, holes)])
    assert len(preview.new) == 1
    messages = " ".join(e for p in preview.invalid for e in p.errors)
    assert "round_id is required" in messages
    assert "round_id 7, which is not on the Rounds sheet" in messages


def test_valid_rounds_import_even_when_others_fail(db: Database, tmp_path: Path) -> None:
    rounds = [[1, "2026-04-10", "Good", "W", 18, None], [2, "2026-04-11", "Bad", "W", 18, None]]
    bad_holes = hole_rows(2, PARS_18)[:10]  # incomplete round
    preview = ImportService(db).preview([write_workbook(tmp_path / "m.xlsx", rounds, hole_rows(1) + bad_holes)])
    result = ImportService(db).commit(preview)
    assert result.created == 1 and result.skipped_invalid == 1


def test_missing_sheets_and_wrong_file_types(db: Database, tmp_path: Path) -> None:
    from openpyxl import Workbook

    wb = Workbook()
    wb.active.title = "Sheet1"
    wb.save(tmp_path / "plain.xlsx")
    importer = ImportService(db)
    with pytest.raises(ImportFileError, match="missing the Rounds and Holes sheets"):
        importer.preview([tmp_path / "plain.xlsx"])
    (tmp_path / "old.xls").write_bytes(b"x")
    with pytest.raises(ImportFileError, match=".xls files are not supported"):
        importer.preview([tmp_path / "old.xls"])
    (tmp_path / "junk.xlsx").write_text("not really excel")
    with pytest.raises(ImportFileError, match="Could not open"):
        importer.preview([tmp_path / "junk.xlsx"])


def test_blank_template_imports_nothing(db: Database, tmp_path: Path) -> None:
    path = build_template(tmp_path / "template.xlsx")
    preview = ImportService(db).preview([path])
    assert preview.plans == []


def test_combined_csv_import(db: Database, tmp_path: Path) -> None:
    path = tmp_path / "rounds.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["round_id", "date", "course_name", "tee_name", "holes_played", "hole_number", "par",
                    "strokes", "putts", "fairway_hit", "green_in_regulation", "penalty_strokes"])
        for i, p in enumerate(PARS_9):
            w.writerow(["A", "04/20/2026", "CSV Course", "", 9, i + 1, p, p, 2, "Y" if p > 3 else "", "N", 0])
    preview = ImportService(db).preview([path])
    assert len(preview.new) == 1
    r = preview.new[0].round
    assert r is not None and r.played_on == date(2026, 4, 20) and r.total_strokes == 36


def test_two_file_csv_import(db: Database, tmp_path: Path) -> None:
    rp, hp = tmp_path / "r.csv", tmp_path / "h.csv"
    with rp.open("w", newline="") as fh:
        csv.writer(fh).writerows([["round_id", "date", "course_name", "holes_played"], [1, "2026-03-01", "Two Files", ""]])
    with hp.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["round_id", "hole_number", "par", "strokes"])
        w.writerows([[1, i + 1, p, p + 2] for i, p in enumerate(PARS_9)])
    preview = ImportService(db).preview([rp, hp])
    assert len(preview.new) == 1
    assert preview.new[0].round.holes_played == 9  # type: ignore[union-attr]  # inferred from holes


def test_sample_workbook_is_marked_sample(db: Database, tmp_path: Path) -> None:
    from openpyxl import load_workbook

    path = _two_round_workbook(tmp_path / "s.xlsx")
    wb = load_workbook(path)
    wb.create_sheet("About Sample Data")
    wb.save(path)
    importer = ImportService(db)
    importer.commit(importer.preview([path]))
    assert RoundService(db).count_sample_rounds() == 2


def test_cell_parsers() -> None:
    assert parse_bool("yes", "x") is True and parse_bool("N", "x") is False
    assert parse_bool("", "x") is None and parse_bool(None, "x") is None
    assert parse_bool(1, "x") is True
    assert parse_date("2026-04-05") == date(2026, 4, 5)
    assert parse_date("4/5/2026") == date(2026, 4, 5)  # US month-first
    assert parse_date(46117) == date(2026, 4, 5)  # Excel serial
