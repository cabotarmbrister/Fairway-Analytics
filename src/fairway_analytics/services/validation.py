"""Validation rules shared by the importer and the manual round editor.

Errors block a round from being saved. Warnings are informational: the round
is saved, possibly with a value cleared (e.g. a fairway result on a par 3).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from fairway_analytics.services.round_input import RoundInput

VALID_HOLE_COUNTS = (9, 18)
MIN_PAR, MAX_PAR = 3, 6
MAX_STROKES = 30
EARLIEST_DATE = date(1900, 1, 1)


@dataclass
class RoundCheck:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


class RoundValidationError(ValueError):
    def __init__(self, errors: list[str]) -> None:
        super().__init__("\n".join(errors))
        self.errors = errors


def validate_round(r: RoundInput, today: date | None = None) -> RoundCheck:
    """Validate ``r`` in place.

    Safe clean-ups (such as dropping a fairway value on a par 3) modify ``r``
    and are reported as warnings.
    """
    check = RoundCheck()
    err, warn = check.errors.append, check.warnings.append
    today = today or date.today()

    if not (r.course_name or "").strip():
        err("Course name is required.")
    else:
        r.course_name = " ".join(r.course_name.split())
    if r.tee_name is not None:
        r.tee_name = " ".join(r.tee_name.split()) or None

    if not isinstance(r.played_on, date):
        err("Date is missing or not a valid date.")
    elif r.played_on > today + timedelta(days=1):
        err(f"Date {r.played_on:%Y-%m-%d} is in the future.")
    elif r.played_on < EARLIEST_DATE:
        err(f"Date {r.played_on:%Y-%m-%d} is not a realistic date.")

    if r.holes_played not in VALID_HOLE_COUNTS:
        err(f"Holes played must be 9 or 18 (got {r.holes_played!r}).")
        return check

    numbers = [h.hole_number for h in r.holes]
    if len(r.holes) != r.holes_played:
        err(
            f"This is a {r.holes_played}-hole round but {len(r.holes)} hole"
            f"{'' if len(r.holes) == 1 else 's'} were entered."
        )
    duplicates = sorted({n for n in numbers if numbers.count(n) > 1})
    if duplicates:
        err(f"Hole number(s) entered more than once: {', '.join(map(str, duplicates))}.")
    out_of_range = sorted({n for n in numbers if not 1 <= n <= 18})
    if out_of_range:
        err(f"Hole numbers must be between 1 and 18 (found {', '.join(map(str, out_of_range))}).")
    if r.holes_played == 18 and not duplicates and not out_of_range and len(r.holes) == 18:
        if sorted(numbers) != list(range(1, 19)):
            err("An 18-hole round must include holes 1 through 18.")

    for h in sorted(r.holes, key=lambda h: h.hole_number):
        label = f"Hole {h.hole_number}"
        if not MIN_PAR <= h.par <= MAX_PAR:
            err(f"{label}: par must be between {MIN_PAR} and {MAX_PAR} (got {h.par}).")
        if h.strokes < 1:
            err(f"{label}: strokes must be at least 1 (got {h.strokes}).")
        elif h.strokes > MAX_STROKES:
            err(f"{label}: {h.strokes} strokes looks like a typo (max {MAX_STROKES}).")
        if h.putts is not None:
            if h.putts < 0:
                err(f"{label}: putts cannot be negative.")
            elif h.putts > h.strokes:
                err(f"{label}: putts ({h.putts}) cannot exceed strokes ({h.strokes}).")
        if h.penalty_strokes is not None and h.penalty_strokes < 0:
            err(f"{label}: penalty strokes cannot be negative.")
        if (
            h.putts is not None
            and h.penalty_strokes is not None
            and h.putts >= 0
            and h.penalty_strokes >= 0
            and h.putts + h.penalty_strokes > h.strokes
        ):
            err(f"{label}: putts plus penalty strokes exceed the score ({h.strokes}).")
        if h.fairway_hit is not None and h.par < 4:
            warn(f"{label}: fairway result ignored - fairways are only tracked on par 4s and 5s.")
            h.fairway_hit = None
        if (
            h.green_in_regulation is True
            and h.putts is not None
            and MIN_PAR <= h.par <= MAX_PAR
            and h.strokes - h.putts > h.par - 2
        ):
            warn(
                f"{label}: marked as a green in regulation, but {h.strokes} strokes with "
                f"{h.putts} putts suggests the green was reached in {h.strokes - h.putts}."
            )
    return check


def ensure_valid(r: RoundInput) -> RoundCheck:
    check = validate_round(r)
    if not check.ok:
        raise RoundValidationError(check.errors)
    return check
