"""Import rounds from Excel (.xlsx) or CSV files.

Importing is a two-step process so the user can review before anything is
written:

1. :meth:`ImportService.preview` reads and validates the file(s) and classifies
   every round as ``new``, ``duplicate`` (already stored, identical),
   ``conflict`` (same day/course already stored but with different numbers) or
   ``invalid``.
2. :meth:`ImportService.commit` writes the accepted rounds in a single
   transaction - either all of them are saved or none are.

Supported layouts
-----------------
* Excel workbook with ``Rounds`` and ``Holes`` sheets (the template format).
* A single CSV where each row is one hole and also carries the round columns
  (the format produced by *Export to CSV*).
* Two CSV files: one with round columns, one with hole columns.
"""

from __future__ import annotations

import csv
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal

from openpyxl import load_workbook

from fairway_analytics.database import Database
from fairway_analytics.models import Round
from fairway_analytics.repositories import CourseRepository, RoundRepository
from fairway_analytics.services.round_input import HoleInput, RoundInput, round_fingerprint
from fairway_analytics.services.round_service import apply_input_to_round
from fairway_analytics.services.spreadsheet_format import (
    HOLES_SHEET,
    ROUNDS_SHEET,
    SAMPLE_MARKER_SHEET,
    canonical_header,
)
from fairway_analytics.services.validation import validate_round

Status = Literal["new", "duplicate", "conflict", "invalid"]

TRUE_WORDS = {"y", "yes", "true", "t", "1", "hit", "x", "✓", "✔"}
FALSE_WORDS = {"n", "no", "false", "f", "0", "miss", "missed"}
NA_WORDS = {"", "-", "—", "na", "n/a", "none", "null", "nan"}
DATE_FORMATS = (
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%m/%d/%Y",
    "%m/%d/%y",
    "%m-%d-%Y",
    "%d %b %Y",
    "%d %B %Y",
    "%b %d %Y",
    "%b %d, %Y",
    "%B %d %Y",
    "%B %d, %Y",
    "%Y-%m-%d %H:%M:%S",
)


class ImportFileError(ValueError):
    """The file cannot be read at all (wrong format, missing sheets, ...)."""


@dataclass
class RoundPlan:
    label: str
    round: RoundInput | None
    status: Status
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    existing_id: int | None = None


@dataclass
class ImportPreview:
    source: str
    plans: list[RoundPlan]

    def _with(self, status: Status) -> list[RoundPlan]:
        return [p for p in self.plans if p.status == status]

    @property
    def new(self) -> list[RoundPlan]:
        return self._with("new")

    @property
    def duplicates(self) -> list[RoundPlan]:
        return self._with("duplicate")

    @property
    def conflicts(self) -> list[RoundPlan]:
        return self._with("conflict")

    @property
    def invalid(self) -> list[RoundPlan]:
        return self._with("invalid")


@dataclass
class ImportResult:
    created: int = 0
    updated: int = 0
    skipped_duplicates: int = 0
    skipped_conflicts: int = 0
    skipped_invalid: int = 0

    def summary(self) -> str:
        parts = [f"{self.created} new round{'s' if self.created != 1 else ''} imported"]
        if self.updated:
            parts.append(f"{self.updated} updated")
        if self.skipped_duplicates:
            parts.append(f"{self.skipped_duplicates} already in your history (skipped)")
        if self.skipped_conflicts:
            parts.append(f"{self.skipped_conflicts} changed rounds left unchanged")
        if self.skipped_invalid:
            parts.append(f"{self.skipped_invalid} with errors (skipped)")
        return ", ".join(parts) + "."


# --------------------------------------------------------------------------
# Cell parsing helpers
# --------------------------------------------------------------------------
class CellError(ValueError):
    pass


def _is_blank(value: object) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and value != value:  # NaN
        return True
    return isinstance(value, str) and value.strip().lower() in NA_WORDS


def parse_int(value: object, column: str, *, required: bool) -> int | None:
    if _is_blank(value):
        if required:
            raise CellError(f"{column} is required")
        return None
    if isinstance(value, bool):
        raise CellError(f"{column} must be a whole number (got {value!r})")
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if value.is_integer():
            return int(value)
        raise CellError(f"{column} must be a whole number (got {value:g})")
    text = str(value).strip()
    try:
        number = float(text)
    except ValueError:
        raise CellError(f"{column} must be a whole number (got {text!r})") from None
    if not number.is_integer():
        raise CellError(f"{column} must be a whole number (got {text!r})")
    return int(number)


def parse_bool(value: object, column: str) -> bool | None:
    if _is_blank(value):
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    text = str(value).strip().lower()
    if text in TRUE_WORDS:
        return True
    if text in FALSE_WORDS:
        return False
    raise CellError(f"{column} must be Yes or No (got {value!r})")


def parse_date(value: object) -> date:
    if _is_blank(value):
        raise CellError("date is required")
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        # Excel serial number (cell not formatted as a date).
        if 20000 < value < 80000:
            return (datetime(1899, 12, 30) + timedelta(days=float(value))).date()
        raise CellError(f"date {value!r} is not a valid date")
    text = str(value).strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise CellError(f"date {text!r} is not a valid date (use YYYY-MM-DD or MM/DD/YYYY)")


def parse_text(value: object) -> str | None:
    if _is_blank(value):
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value).strip() or None


def parse_key(value: object) -> str | None:
    """Normalise a round_id cell: 1, 1.0 and '1' all become '1'."""
    return parse_text(value)


# --------------------------------------------------------------------------
# Reading raw rows
# --------------------------------------------------------------------------
Row = dict[str, object]


@dataclass
class RawData:
    rounds: list[tuple[str, Row]]  # (location label, row)
    holes: list[tuple[str, Row]]
    is_sample: bool = False


def _rows_from_table(table: Iterable[Sequence[object]], where: str) -> list[tuple[str, Row]]:
    rows = list(table)
    header_idx = None
    for idx, row in enumerate(rows[:15]):
        names = [canonical_header(v) for v in row]
        if "round_id" in names or "hole_number" in names or "date" in names:
            header_idx = idx
            break
    if header_idx is None:
        raise ImportFileError(f"Could not find a header row (with 'round_id') in {where}.")
    headers = [canonical_header(v) for v in rows[header_idx]]
    out: list[tuple[str, Row]] = []
    for offset, row in enumerate(rows[header_idx + 1 :], start=header_idx + 2):
        values = list(row) + [None] * (len(headers) - len(row))
        record = {h: v for h, v in zip(headers, values, strict=False) if h}
        if all(_is_blank(v) for v in record.values()):
            continue
        out.append((f"{where} row {offset}", record))
    return out


def read_excel(path: Path) -> RawData:
    try:
        wb = load_workbook(path, data_only=True, read_only=True)
    except Exception as exc:  # openpyxl raises a variety of exception types
        raise ImportFileError(f"Could not open {path.name} as an Excel workbook ({exc}).") from exc
    try:
        sheets = {name.strip().lower(): name for name in wb.sheetnames}
        missing = [s for s in (ROUNDS_SHEET, HOLES_SHEET) if s.lower() not in sheets]
        if missing:
            raise ImportFileError(
                f"{path.name} is missing the {' and '.join(missing)} sheet"
                f"{'s' if len(missing) > 1 else ''}. Start from the blank template "
                "(Data > Get blank template) so the sheets are named correctly."
            )
        rounds = _rows_from_table(
            wb[sheets[ROUNDS_SHEET.lower()]].iter_rows(values_only=True), f"{ROUNDS_SHEET} sheet"
        )
        holes = _rows_from_table(
            wb[sheets[HOLES_SHEET.lower()]].iter_rows(values_only=True), f"{HOLES_SHEET} sheet"
        )
        is_sample = SAMPLE_MARKER_SHEET.lower() in sheets
    finally:
        wb.close()
    return RawData(rounds, holes, is_sample)


def _read_csv_table(path: Path) -> list[list[str]]:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            with path.open(newline="", encoding=encoding) as fh:
                return list(csv.reader(fh))
        except UnicodeDecodeError:
            continue
    raise ImportFileError(f"Could not read {path.name}: unknown text encoding.")


def read_csv_files(paths: Sequence[Path]) -> RawData:
    rounds: list[tuple[str, Row]] = []
    holes: list[tuple[str, Row]] = []
    for path in paths:
        table = _read_csv_table(path)
        rows = _rows_from_table(table, path.name)
        headers = {canonical_header(h) for h in next((r for r in table if r), [])}
        has_round = "date" in headers or "course_name" in headers
        has_hole = "hole_number" in headers
        if has_round and has_hole:
            # Combined layout: derive one Rounds row per round_id.
            seen: dict[str, tuple[str, Row]] = {}
            for where, row in rows:
                key = parse_key(row.get("round_id")) or "|".join(
                    str(row.get(c) or "") for c in ("date", "course_name", "tee_name")
                )
                row["round_id"] = key
                if key not in seen:
                    seen[key] = (where, {**row, "notes": row.get("round_notes")})
                holes.append((where, row))
            rounds.extend(seen.values())
        elif has_hole:
            holes.extend(rows)
        elif has_round:
            rounds.extend(rows)
        else:
            raise ImportFileError(
                f"{path.name} does not look like a Fairway Analytics CSV "
                "(expected columns such as round_id, date, hole_number, par, strokes)."
            )
    if not rounds:
        raise ImportFileError("No round information found (date / course_name columns).")
    if not holes:
        raise ImportFileError("No hole information found (hole_number / par / strokes columns).")
    return RawData(rounds, holes)


# --------------------------------------------------------------------------
# Building RoundInputs
# --------------------------------------------------------------------------
def build_round_plans(raw: RawData, today: date | None = None) -> list[RoundPlan]:
    plans: list[RoundPlan] = []
    holes_by_key: dict[str, list[tuple[str, Row]]] = defaultdict(list)
    for where, row in raw.holes:
        key = parse_key(row.get("round_id"))
        holes_by_key[key or ""].append((where, row))

    seen_keys: set[str] = set()
    for where, row in raw.rounds:
        key = parse_key(row.get("round_id"))
        label = f"round_id {key} ({where})" if key else where
        errors: list[str] = []
        if not key:
            plans.append(RoundPlan(label, None, "invalid", [f"{where}: round_id is required."]))
            continue
        if key in seen_keys:
            plans.append(
                RoundPlan(label, None, "invalid", [f"round_id {key} appears more than once on the Rounds sheet."])
            )
            continue
        seen_keys.add(key)

        try:
            played_on = parse_date(row.get("date"))
        except CellError as exc:
            errors.append(f"{where}: {exc}.")
            played_on = None
        course = parse_text(row.get("course_name"))
        if not course:
            errors.append(f"{where}: course_name is required.")
        hole_rows = holes_by_key.get(key, [])
        try:
            holes_played = parse_int(row.get("holes_played"), "holes_played", required=False)
        except CellError as exc:
            errors.append(f"{where}: {exc}.")
            holes_played = None
        if holes_played is None and len(hole_rows) in (9, 18):
            holes_played = len(hole_rows)
        if not hole_rows:
            errors.append(f"No rows on the Holes sheet have round_id {key}.")

        holes: list[HoleInput] = []
        for hwhere, hrow in hole_rows:
            try:
                holes.append(
                    HoleInput(
                        hole_number=parse_int(hrow.get("hole_number"), "hole_number", required=True),  # type: ignore[arg-type]
                        par=parse_int(hrow.get("par"), "par", required=True),  # type: ignore[arg-type]
                        strokes=parse_int(hrow.get("strokes"), "strokes", required=True),  # type: ignore[arg-type]
                        putts=parse_int(hrow.get("putts"), "putts", required=False),
                        fairway_hit=parse_bool(hrow.get("fairway_hit"), "fairway_hit"),
                        green_in_regulation=parse_bool(
                            hrow.get("green_in_regulation"), "green_in_regulation"
                        ),
                        penalty_strokes=parse_int(
                            hrow.get("penalty_strokes"), "penalty_strokes", required=False
                        ),
                        notes=parse_text(hrow.get("notes")),
                    )
                )
            except CellError as exc:
                errors.append(f"{hwhere}: {exc}.")

        if errors or played_on is None or not course:
            plans.append(RoundPlan(label, None, "invalid", errors))
            continue

        r = RoundInput(
            played_on=played_on,
            course_name=course,
            tee_name=parse_text(row.get("tee_name")),
            holes_played=holes_played or 0,
            notes=parse_text(row.get("notes")),
            holes=holes,
            is_sample=raw.is_sample,
            source_ref=label,
        )
        check = validate_round(r, today=today)
        status: Status = "new" if check.ok else "invalid"
        plans.append(RoundPlan(label, r, status, check.errors, check.warnings))

    orphan_keys = sorted(k for k in holes_by_key if k not in seen_keys)
    for key in orphan_keys:
        first_where = holes_by_key[key][0][0]
        msg = (
            f"{len(holes_by_key[key])} Holes row(s) starting at {first_where} have "
            + (f"round_id {key}, which is not on the Rounds sheet." if key else "no round_id.")
        )
        plans.append(RoundPlan(f"round_id {key or '(blank)'}", None, "invalid", [msg]))
    return plans


# --------------------------------------------------------------------------
# Service
# --------------------------------------------------------------------------
class ImportService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def read(self, paths: Sequence[Path | str]) -> RawData:
        files = [Path(p) for p in paths]
        if not files:
            raise ImportFileError("No file selected.")
        for f in files:
            if not f.exists():
                raise ImportFileError(f"File not found: {f}")
        suffixes = {f.suffix.lower() for f in files}
        if suffixes <= {".xlsx", ".xlsm"}:
            if len(files) != 1:
                raise ImportFileError("Please import one Excel workbook at a time.")
            return read_excel(files[0])
        if suffixes == {".csv"}:
            return read_csv_files(files)
        if ".xls" in suffixes:
            raise ImportFileError(
                "Old-style .xls files are not supported. In Excel choose File > Save As > "
                "Excel Workbook (.xlsx) and import that file."
            )
        raise ImportFileError("Please choose an Excel (.xlsx) file or CSV file(s).")

    def preview(self, paths: Sequence[Path | str], today: date | None = None) -> ImportPreview:
        raw = self.read(paths)
        plans = build_round_plans(raw, today=today)
        self._classify_against_database(plans)
        source = ", ".join(Path(p).name for p in paths)
        return ImportPreview(source, plans)

    def preview_inputs(self, rounds: Sequence[RoundInput], source: str) -> ImportPreview:
        """Preview already-built rounds (used for the bundled sample data)."""
        plans: list[RoundPlan] = []
        for r in rounds:
            check = validate_round(r)
            plans.append(
                RoundPlan(r.source_ref or source, r, "new" if check.ok else "invalid", check.errors, check.warnings)
            )
        self._classify_against_database(plans)
        return ImportPreview(source, plans)

    def _classify_against_database(self, plans: list[RoundPlan]) -> None:
        claimed: set[int] = set()
        seen_in_file: set[str] = set()
        with self.db.session() as s:
            repo = RoundRepository(s)
            for plan in plans:
                if plan.status != "new" or plan.round is None:
                    continue
                fp = round_fingerprint(plan.round)
                if fp in seen_in_file:
                    plan.status = "duplicate"
                    plan.warnings.append("Identical to another round earlier in this file.")
                    continue
                seen_in_file.add(fp)
                exact = [m for m in repo.find_by_fingerprint(fp) if m.id not in claimed]
                if exact:
                    plan.status = "duplicate"
                    plan.existing_id = exact[0].id
                    claimed.add(exact[0].id)
                    continue
                similar = [
                    m
                    for m in repo.find_same_day_same_course(
                        plan.round.played_on, plan.round.course_name, plan.round.holes_played
                    )
                    if m.id not in claimed
                ]
                if similar:
                    plan.status = "conflict"
                    plan.existing_id = similar[0].id
                    claimed.add(similar[0].id)

    def commit(self, preview: ImportPreview, replace_conflicts: bool = False) -> ImportResult:
        """Write the preview's new (and optionally conflicting) rounds atomically."""
        result = ImportResult(
            skipped_duplicates=len(preview.duplicates),
            skipped_invalid=len(preview.invalid),
        )
        with self.db.session() as s:
            courses = CourseRepository(s)
            rounds = RoundRepository(s)
            for plan in preview.new:
                assert plan.round is not None
                round_ = Round()
                apply_input_to_round(round_, plan.round, courses)
                rounds.add(round_)
                result.created += 1
            for plan in preview.conflicts:
                if not replace_conflicts or plan.existing_id is None or plan.round is None:
                    result.skipped_conflicts += 1
                    continue
                existing = rounds.get(plan.existing_id)
                if existing is None:
                    result.skipped_conflicts += 1
                    continue
                existing.holes.clear()
                s.flush()
                plan.round.is_sample = existing.is_sample
                apply_input_to_round(existing, plan.round, courses)
                result.updated += 1
            s.flush()
            courses.delete_unused()
        return result
