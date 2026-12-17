"""Export stored rounds to Excel or CSV.

The Excel export uses the same ``Rounds``/``Holes`` layout as the template, so
an exported file can be edited and re-imported (unchanged rounds are skipped
as duplicates). A ``Round Summary`` sheet with per-round totals is added for
convenience; it is ignored by the importer.
"""

from __future__ import annotations

import csv
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from fairway_analytics.analytics.round_summary import summarize_rounds
from fairway_analytics.services.spreadsheet_format import (
    HOLE_COLUMN_NAMES,
    HOLE_COLUMNS,
    HOLES_SHEET,
    ROUND_COLUMN_NAMES,
    ROUND_COLUMNS,
    ROUNDS_SHEET,
    SAMPLE_MARKER_SHEET,
)
from fairway_analytics.services.template_service import (
    HEADER_FONT,
    REQUIRED_FILL,
    add_validations,
    style_header,
)

COMBINED_CSV_COLUMNS = [
    "round_id",
    "date",
    "course_name",
    "tee_name",
    "holes_played",
    "round_notes",
    "hole_number",
    "par",
    "strokes",
    "putts",
    "fairway_hit",
    "green_in_regulation",
    "penalty_strokes",
    "notes",
]


def _cell(value: object) -> object:
    """Convert pandas values to plain Python values (NA -> blank)."""
    if value is None or value is pd.NA:
        return None
    try:
        if pd.isna(value):  # type: ignore[arg-type]
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, pd.Timestamp):
        return value.date()
    if hasattr(value, "item"):
        value = value.item()  # numpy scalar -> python
    if isinstance(value, bool):
        return "Yes" if value else "No"
    return value


def export_excel(path: Path | str, rounds: pd.DataFrame, holes: pd.DataFrame) -> Path:
    path = Path(path)
    wb = Workbook()
    ws_r = wb.active
    ws_r.title = ROUNDS_SHEET
    style_header(ws_r, ROUND_COLUMNS, comments=False)
    for _, row in rounds.iterrows():
        ws_r.append([_cell(row[c]) for c in ROUND_COLUMN_NAMES])
    for r in range(2, ws_r.max_row + 1):
        ws_r.cell(row=r, column=2).number_format = "yyyy-mm-dd"

    ws_h = wb.create_sheet(HOLES_SHEET)
    style_header(ws_h, HOLE_COLUMNS, comments=False)
    for _, row in holes.iterrows():
        ws_h.append([_cell(row[c]) for c in HOLE_COLUMN_NAMES])
    add_validations(ws_r, ws_h, last_row=max(ws_h.max_row, ws_r.max_row) + 500)

    summary = summarize_rounds(rounds, holes)
    if not summary.empty:
        ws_s = wb.create_sheet("Round Summary")
        cols = [
            ("date", "Date"),
            ("course_name", "Course"),
            ("tee_name", "Tee"),
            ("holes_played", "Holes"),
            ("par", "Par"),
            ("score", "Score"),
            ("to_par", "To Par"),
            ("putts", "Putts"),
            ("fairways_hit", "Fairways Hit"),
            ("fairways_possible", "Fairways Tracked"),
            ("gir_hit", "GIR"),
            ("gir_tracked", "GIR Tracked"),
            ("penalties", "Penalties"),
        ]
        ws_s.append([label for _, label in cols])
        for idx in range(1, len(cols) + 1):
            c = ws_s.cell(row=1, column=idx)
            c.font = HEADER_FONT
            c.fill = REQUIRED_FILL
            ws_s.column_dimensions[get_column_letter(idx)].width = 14
        ws_s.column_dimensions["B"].width = 28
        for _, row in summary.sort_values("date").iterrows():
            ws_s.append([_cell(row[c]) for c, _ in cols])
        for r in range(2, ws_s.max_row + 1):
            ws_s.cell(row=r, column=1).number_format = "yyyy-mm-dd"
        ws_s.freeze_panes = "A2"
        ws_s["A1"].font = Font(bold=True, color="FFFFFF")

    if not rounds.empty and bool(rounds["is_sample"].all()):
        ws_m = wb.create_sheet(SAMPLE_MARKER_SHEET)
        ws_m["A1"] = "These rounds are SYNTHETIC sample data, not real results."

    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path


def export_csv(path: Path | str, rounds: pd.DataFrame, holes: pd.DataFrame) -> Path:
    """Write one row per hole, with the round's details repeated on each row."""
    path = Path(path)
    round_info = rounds.set_index("round_id")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh)
        writer.writerow(COMBINED_CSV_COLUMNS)
        for _, h in holes.sort_values(["round_id", "hole_number"]).iterrows():
            r = round_info.loc[h["round_id"]]
            values = [
                h["round_id"],
                r["date"],
                r["course_name"],
                r["tee_name"],
                r["holes_played"],
                r["notes"],
                h["hole_number"],
                h["par"],
                h["strokes"],
                h["putts"],
                h["fairway_hit"],
                h["green_in_regulation"],
                h["penalty_strokes"],
                h["notes"],
            ]
            row = []
            for v in values:
                v = _cell(v)
                if hasattr(v, "isoformat"):
                    v = v.isoformat()
                row.append("" if v is None else v)
            writer.writerow(row)
    return path
