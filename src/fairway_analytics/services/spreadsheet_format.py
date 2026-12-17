"""Column definitions shared by the template, importer and exporter."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Column:
    name: str
    required: bool
    description: str
    example: str
    width: int = 14


ROUNDS_SHEET = "Rounds"
HOLES_SHEET = "Holes"
INSTRUCTIONS_SHEET = "Instructions"
SAMPLE_MARKER_SHEET = "About Sample Data"

ROUND_COLUMNS: list[Column] = [
    Column("round_id", True, "Any label you choose (1, 2, 3 ...). Links this round to its rows on the Holes sheet. Must be unique within the file.", "1", 10),
    Column("date", True, "Date played. Excel dates or YYYY-MM-DD / MM/DD/YYYY.", "2026-05-14", 13),
    Column("course_name", True, "Name of the course. Use the same spelling every time.", "Willow Creek GC", 28),
    Column("tee_name", False, "Tees played, e.g. White, Blue.", "White", 12),
    Column("holes_played", True, "9 or 18. If left blank it is worked out from the Holes sheet.", "18", 13),
    Column("notes", False, "Anything you want to remember.", "Windy afternoon", 40),
]

HOLE_COLUMNS: list[Column] = [
    Column("round_id", True, "Must match a round_id on the Rounds sheet.", "1", 10),
    Column("hole_number", True, "1-18. Each hole may appear only once per round.", "1", 13),
    Column("par", True, "Par for the hole: 3, 4, 5 (or 6).", "4", 8),
    Column("strokes", True, "Your score on the hole, including penalty strokes.", "5", 10),
    Column("putts", False, "Number of putts. Leave blank if you did not track it.", "2", 8),
    Column("fairway_hit", False, "Yes / No. Par 4s and par 5s only - leave blank on par 3s.", "Yes", 13),
    Column("green_in_regulation", False, "Yes / No. On the green in (par - 2) strokes or fewer.", "No", 20),
    Column("penalty_strokes", False, "Penalty strokes on the hole. Enter 0 if none; blank means not tracked.", "0", 16),
    Column("notes", False, "Optional note for the hole.", "Three-putt", 30),
]

ROUND_COLUMN_NAMES = [c.name for c in ROUND_COLUMNS]
HOLE_COLUMN_NAMES = [c.name for c in HOLE_COLUMNS]

# Friendly header spellings people commonly type, mapped to canonical names.
HEADER_ALIASES: dict[str, str] = {
    "id": "round_id",
    "round": "round_id",
    "round_number": "round_id",
    "date_played": "date",
    "played_on": "date",
    "course": "course_name",
    "tee": "tee_name",
    "tees": "tee_name",
    "holes": "holes_played",
    "hole": "hole_number",
    "hole_no": "hole_number",
    "score": "strokes",
    "fairway": "fairway_hit",
    "fir": "fairway_hit",
    "fairways_hit": "fairway_hit",
    "gir": "green_in_regulation",
    "green": "green_in_regulation",
    "greens_in_regulation": "green_in_regulation",
    "penalties": "penalty_strokes",
    "penalty": "penalty_strokes",
    "note": "notes",
}


def canonical_header(value: object) -> str:
    text = re.sub(r"[^a-z0-9]+", "_", str(value or "").strip().lower()).strip("_")
    return HEADER_ALIASES.get(text, text)
