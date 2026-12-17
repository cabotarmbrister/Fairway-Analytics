"""Plain data objects describing a round, independent of the database.

Both the spreadsheet importer and the manual-entry form produce these, and
both go through the same validation in :mod:`services.validation`.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import date


@dataclass
class HoleInput:
    hole_number: int
    par: int
    strokes: int
    putts: int | None = None
    fairway_hit: bool | None = None
    green_in_regulation: bool | None = None
    penalty_strokes: int | None = None
    notes: str | None = None


@dataclass
class RoundInput:
    played_on: date
    course_name: str
    holes_played: int
    holes: list[HoleInput] = field(default_factory=list)
    tee_name: str | None = None
    notes: str | None = None
    is_sample: bool = False
    # Human-readable origin, e.g. "round_id 12 (Rounds row 14)". Not persisted.
    source_ref: str | None = None

    @property
    def total_strokes(self) -> int:
        return sum(h.strokes for h in self.holes)

    @property
    def total_par(self) -> int:
        return sum(h.par for h in self.holes)


def normalize_text(value: str | None) -> str:
    return " ".join((value or "").split()).casefold()


def _fmt(value: object) -> str:
    return "" if value is None else str(int(value) if isinstance(value, bool) else value)


def round_fingerprint(r: RoundInput) -> str:
    """Stable hash of everything that defines a round's results.

    Two rounds with the same date, course, tee, hole count and identical
    hole-by-hole data produce the same fingerprint. Notes are excluded so that
    annotating a round does not make it look new.
    """
    parts = [
        r.played_on.isoformat(),
        normalize_text(r.course_name),
        normalize_text(r.tee_name),
        str(r.holes_played),
    ]
    for h in sorted(r.holes, key=lambda h: h.hole_number):
        parts.append(
            ":".join(
                _fmt(v)
                for v in (
                    h.hole_number,
                    h.par,
                    h.strokes,
                    h.putts,
                    h.fairway_hit,
                    h.green_in_regulation,
                    h.penalty_strokes,
                )
            )
        )
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()
