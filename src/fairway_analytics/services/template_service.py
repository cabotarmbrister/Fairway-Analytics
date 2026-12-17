"""Generate the blank Excel template (and shared workbook styling)."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.worksheet import Worksheet

from fairway_analytics.services.spreadsheet_format import (
    HOLE_COLUMNS,
    HOLES_SHEET,
    INSTRUCTIONS_SHEET,
    ROUND_COLUMNS,
    ROUNDS_SHEET,
    Column,
)

GREEN = "1F5C3F"
LIGHT_GREEN = "E7F1EA"
OPTIONAL = "5F7A6A"
TEMPLATE_ROWS = 2000

HEADER_FONT = Font(bold=True, color="FFFFFF", name="Calibri", size=11)
REQUIRED_FILL = PatternFill("solid", fgColor=GREEN)
OPTIONAL_FILL = PatternFill("solid", fgColor=OPTIONAL)
THIN = Side(style="thin", color="C9D6CD")


def style_header(ws: Worksheet, columns: Sequence[Column], comments: bool = True) -> None:
    for idx, col in enumerate(columns, start=1):
        cell = ws.cell(row=1, column=idx, value=col.name)
        cell.font = HEADER_FONT
        cell.fill = REQUIRED_FILL if col.required else OPTIONAL_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = Border(bottom=THIN)
        if comments:
            cell.comment = Comment(
                f"{'REQUIRED' if col.required else 'Optional'}: {col.description}",
                "Fairway Analytics",
                width=260,
                height=90,
            )
        ws.column_dimensions[get_column_letter(idx)].width = col.width
    ws.row_dimensions[1].height = 22
    ws.freeze_panes = "A2"


def _col_letter(columns: Sequence[Column], name: str) -> str:
    return get_column_letter([c.name for c in columns].index(name) + 1)


def add_validations(rounds_ws: Worksheet, holes_ws: Worksheet, last_row: int = TEMPLATE_ROWS) -> None:
    """Dropdowns and numeric limits that catch typos as they are entered."""

    def rng(ws_cols: Sequence[Column], name: str) -> str:
        letter = _col_letter(ws_cols, name)
        return f"{letter}2:{letter}{last_row}"

    def add(ws: Worksheet, dv: DataValidation, cell_range: str) -> None:
        dv.showErrorMessage = True
        dv.errorStyle = "warning"
        ws.add_data_validation(dv)
        dv.add(cell_range)

    add(rounds_ws, DataValidation(type="list", formula1='"9,18"', allow_blank=True,
                                  errorTitle="Holes played", error="Enter 9 or 18."),
        rng(ROUND_COLUMNS, "holes_played"))
    add(rounds_ws, DataValidation(type="date", operator="greaterThan", formula1="1",
                                  allow_blank=True, errorTitle="Date",
                                  error="Enter a date, e.g. 2026-05-14."),
        rng(ROUND_COLUMNS, "date"))
    add(holes_ws, DataValidation(type="whole", operator="between", formula1="1", formula2="18",
                                 allow_blank=True, errorTitle="Hole number", error="Hole numbers run from 1 to 18."),
        rng(HOLE_COLUMNS, "hole_number"))
    add(holes_ws, DataValidation(type="list", formula1='"3,4,5,6"', allow_blank=True,
                                 errorTitle="Par", error="Par is usually 3, 4 or 5."),
        rng(HOLE_COLUMNS, "par"))
    add(holes_ws, DataValidation(type="whole", operator="between", formula1="1", formula2="30",
                                 allow_blank=True, errorTitle="Strokes", error="Strokes must be at least 1."),
        rng(HOLE_COLUMNS, "strokes"))
    for name in ("putts", "penalty_strokes"):
        add(holes_ws, DataValidation(type="whole", operator="between", formula1="0", formula2="20",
                                     allow_blank=True, errorTitle=name,
                                     error="Enter 0 or a positive whole number (blank = not tracked)."),
            rng(HOLE_COLUMNS, name))
    for name in ("fairway_hit", "green_in_regulation"):
        add(holes_ws, DataValidation(type="list", formula1='"Yes,No"', allow_blank=True,
                                     errorTitle=name, error="Choose Yes or No, or leave blank."),
            rng(HOLE_COLUMNS, name))


def format_data_columns(rounds_ws: Worksheet, last_row: int) -> None:
    letter = _col_letter(ROUND_COLUMNS, "date")
    for row in range(2, last_row + 1):
        rounds_ws[f"{letter}{row}"].number_format = "yyyy-mm-dd"


INSTRUCTION_LINES: list[tuple[str, str]] = [
    ("title", "Fairway Analytics - Round Entry Template"),
    ("text", "Record each round on two sheets, then import this file in the app (Data > Import spreadsheet)."),
    ("text", "Your data stays on your computer. Nothing is uploaded anywhere."),
    ("blank", ""),
    ("heading", "Step 1 - Rounds sheet: one row per round"),
    ("text", "Give each round a round_id (1, 2, 3 ...). Fill in the date, course and number of holes."),
    ("heading", "Step 2 - Holes sheet: one row per hole"),
    ("text", "Use the same round_id so each hole is linked to its round. An 18-hole round has 18 rows."),
    ("text", "For 9-hole rounds enter 9 rows (holes 1-9, or 10-18 for a back nine)."),
    ("heading", "Step 3 - Import"),
    ("text", "Open Fairway Analytics > Data > Import spreadsheet. You will see a preview before anything is saved."),
    ("text", "You can keep adding rounds to the same file and import it again: rounds already imported are skipped automatically."),
    ("blank", ""),
    ("heading", "Required vs optional columns"),
    ("text", "Dark green headers are required. Grey-green headers are optional."),
    ("text", "Leave an optional cell BLANK if you did not track it. Blank is treated as 'not recorded', never as zero."),
    ("text", "For penalty strokes, enter 0 when you had none and leave blank only if you were not tracking penalties."),
    ("text", "fairway_hit only applies to par 4s and par 5s - leave it blank on par 3s."),
    ("text", "green_in_regulation = Yes when you were on the green in (par - 2) strokes or fewer."),
    ("text", "Yes/No columns also accept Y/N, True/False, 1/0, Hit/Miss."),
    ("text", "Hover over any column header for a short explanation."),
    ("blank", ""),
    ("heading", "Example (first 3 holes of round 1)"),
]

EXAMPLE_ROWS = [
    ["round_id", "hole_number", "par", "strokes", "putts", "fairway_hit", "green_in_regulation", "penalty_strokes"],
    [1, 1, 4, 5, 2, "Yes", "No", 0],
    [1, 2, 3, 3, 2, "", "Yes", 0],
    [1, 3, 5, 7, 3, "No", "No", 1],
]


def build_instructions(ws: Worksheet, lines: Sequence[tuple[str, str]] = INSTRUCTION_LINES) -> int:
    ws.column_dimensions["A"].width = 3
    ws.sheet_view.showGridLines = False
    row = 2
    for kind, text in lines:
        cell = ws.cell(row=row, column=2, value=text or None)
        if kind == "title":
            cell.font = Font(bold=True, size=18, color=GREEN)
            ws.row_dimensions[row].height = 30
        elif kind == "heading":
            cell.font = Font(bold=True, size=12, color=GREEN)
            ws.row_dimensions[row].height = 22
        else:
            cell.font = Font(size=11, color="2E3B33")
        row += 1
    return row


def build_template(path: Path | str) -> Path:
    """Write a blank, formatted template workbook to ``path``."""
    path = Path(path)
    wb = Workbook()
    ws_info = wb.active
    ws_info.title = INSTRUCTIONS_SHEET
    row = build_instructions(ws_info)
    for r_offset, values in enumerate(EXAMPLE_ROWS):
        for c_offset, value in enumerate(values):
            cell = ws_info.cell(row=row + r_offset, column=2 + c_offset, value=value)
            cell.border = Border(top=THIN, bottom=THIN, left=THIN, right=THIN)
            if r_offset == 0:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = REQUIRED_FILL
            else:
                cell.fill = PatternFill("solid", fgColor=LIGHT_GREEN)
    for col in range(2, 10):
        ws_info.column_dimensions[get_column_letter(col)].width = 18
    ws_info.column_dimensions["B"].width = 18

    ws_rounds = wb.create_sheet(ROUNDS_SHEET)
    style_header(ws_rounds, ROUND_COLUMNS)
    ws_holes = wb.create_sheet(HOLES_SHEET)
    style_header(ws_holes, HOLE_COLUMNS)
    add_validations(ws_rounds, ws_holes)
    format_data_columns(ws_rounds, 500)

    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path
