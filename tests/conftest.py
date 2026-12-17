"""Shared fixtures: an isolated database per test and small round builders."""

from __future__ import annotations

import os
import sys
from collections.abc import Sequence
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_API", "pyside6")

from openpyxl import Workbook  # noqa: E402

from fairway_analytics.database import Database  # noqa: E402
from fairway_analytics.services.round_input import HoleInput, RoundInput  # noqa: E402
from fairway_analytics.services.spreadsheet_format import HOLE_COLUMN_NAMES, ROUND_COLUMN_NAMES  # noqa: E402

PARS_18 = [4, 4, 3, 5, 4, 4, 3, 4, 5, 4, 3, 4, 5, 4, 4, 3, 4, 5]  # par 72
PARS_9 = PARS_18[:9]  # par 36


@pytest.fixture(autouse=True)
def isolated_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Never touch the real user data directory during tests."""
    d = tmp_path / "appdata"
    monkeypatch.setenv("FAIRWAY_DATA_DIR", str(d))
    return d


@pytest.fixture
def db(tmp_path: Path) -> Database:
    database = Database(tmp_path / "test.db")
    yield database
    database.dispose()


def make_round(
    played_on: date = date(2026, 5, 1),
    course: str = "Test Course",
    pars: Sequence[int] = PARS_18,
    strokes: Sequence[int] | None = None,
    putts: Sequence[int | None] | None = None,
    fir: Sequence[bool | None] | None = None,
    gir: Sequence[bool | None] | None = None,
    pen: Sequence[int | None] | None = None,
    start_hole: int = 1,
    tee: str | None = "White",
) -> RoundInput:
    """Build a round. Defaults: every hole scored at par + 1 (bogey)."""
    n = len(pars)
    strokes = list(strokes) if strokes is not None else [p + 1 for p in pars]
    holes = [
        HoleInput(
            hole_number=start_hole + i,
            par=pars[i],
            strokes=strokes[i],
            putts=None if putts is None else putts[i],
            fairway_hit=None if fir is None else fir[i],
            green_in_regulation=None if gir is None else gir[i],
            penalty_strokes=None if pen is None else pen[i],
        )
        for i in range(n)
    ]
    return RoundInput(played_on=played_on, course_name=course, tee_name=tee, holes_played=n, holes=holes)


def write_workbook(path: Path, rounds: list[list[object]], holes: list[list[object]],
                   round_headers: list[str] | None = None, hole_headers: list[str] | None = None) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "Rounds"
    ws.append(round_headers or ROUND_COLUMN_NAMES)
    for r in rounds:
        ws.append(r)
    wh = wb.create_sheet("Holes")
    wh.append(hole_headers or HOLE_COLUMN_NAMES)
    for h in holes:
        wh.append(h)
    wb.save(path)
    return path


def hole_rows(round_id: object, pars: Sequence[int] = PARS_18, extra: int = 1,
              putts: int | None = 2, fir: str | None = "Yes", gir: str | None = "No",
              pen: int | None = 0) -> list[list[object]]:
    """Holes-sheet rows for one round (par + ``extra`` on every hole)."""
    return [
        [round_id, i + 1, p, p + extra, putts, fir if p >= 4 else None, gir, pen, None]
        for i, p in enumerate(pars)
    ]
