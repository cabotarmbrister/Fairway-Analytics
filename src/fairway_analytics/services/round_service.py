"""Business operations on rounds: create, read, update, delete.

Every public method runs in its own transaction via ``Database.session``.
"""

from __future__ import annotations

import pandas as pd

from fairway_analytics.database import Database
from fairway_analytics.models import HoleStat, Round
from fairway_analytics.repositories import CourseRepository, RoundRepository
from fairway_analytics.services.round_input import HoleInput, RoundInput, round_fingerprint
from fairway_analytics.services.validation import RoundCheck, ensure_valid

HOLE_COLUMNS = [
    "round_id",
    "hole_number",
    "par",
    "strokes",
    "putts",
    "fairway_hit",
    "green_in_regulation",
    "penalty_strokes",
    "notes",
]
ROUND_COLUMNS = [
    "round_id",
    "date",
    "course_name",
    "tee_name",
    "holes_played",
    "notes",
    "is_sample",
]


class RoundNotFoundError(LookupError):
    pass


def apply_input_to_round(round_: Round, r: RoundInput, courses: CourseRepository) -> None:
    """Copy validated ``RoundInput`` values onto an ORM ``Round``."""
    round_.course = courses.get_or_create(r.course_name)
    round_.played_on = r.played_on
    round_.tee_name = r.tee_name or None
    round_.holes_played = r.holes_played
    round_.notes = (r.notes or "").strip() or None
    round_.fingerprint = round_fingerprint(r)
    round_.is_sample = r.is_sample
    round_.holes = [
        HoleStat(
            hole_number=h.hole_number,
            par=h.par,
            strokes=h.strokes,
            putts=h.putts,
            fairway_hit=h.fairway_hit,
            green_in_regulation=h.green_in_regulation,
            penalty_strokes=h.penalty_strokes,
            notes=(h.notes or "").strip() or None,
        )
        for h in sorted(r.holes, key=lambda h: h.hole_number)
    ]


def round_to_input(round_: Round) -> RoundInput:
    return RoundInput(
        played_on=round_.played_on,
        course_name=round_.course.name,
        tee_name=round_.tee_name,
        holes_played=round_.holes_played,
        notes=round_.notes,
        is_sample=round_.is_sample,
        holes=[
            HoleInput(
                hole_number=h.hole_number,
                par=h.par,
                strokes=h.strokes,
                putts=h.putts,
                fairway_hit=h.fairway_hit,
                green_in_regulation=h.green_in_regulation,
                penalty_strokes=h.penalty_strokes,
                notes=h.notes,
            )
            for h in round_.holes
        ],
    )


class RoundService:
    def __init__(self, db: Database) -> None:
        self.db = db

    # ----------------------------------------------------------------- writes
    def create_round(self, r: RoundInput) -> tuple[int, RoundCheck]:
        check = ensure_valid(r)
        with self.db.session() as s:
            round_ = Round()
            apply_input_to_round(round_, r, CourseRepository(s))
            RoundRepository(s).add(round_)
            return round_.id, check

    def update_round(self, round_id: int, r: RoundInput) -> RoundCheck:
        check = ensure_valid(r)
        with self.db.session() as s:
            repo = RoundRepository(s)
            round_ = repo.get(round_id)
            if round_ is None:
                raise RoundNotFoundError(round_id)
            # Replace hole rows: delete the old ones first so the
            # (round_id, hole_number) unique constraint is never violated.
            round_.holes.clear()
            s.flush()
            r.is_sample = round_.is_sample  # editing never changes sample status
            apply_input_to_round(round_, r, CourseRepository(s))
            s.flush()
            CourseRepository(s).delete_unused()
        return check

    def delete_round(self, round_id: int) -> None:
        with self.db.session() as s:
            repo = RoundRepository(s)
            round_ = repo.get(round_id)
            if round_ is None:
                raise RoundNotFoundError(round_id)
            repo.delete(round_)
            CourseRepository(s).delete_unused()

    def delete_sample_rounds(self) -> int:
        with self.db.session() as s:
            repo = RoundRepository(s)
            rounds = repo.sample_rounds()
            for round_ in rounds:
                s.delete(round_)
            s.flush()
            CourseRepository(s).delete_unused()
            return len(rounds)

    # ------------------------------------------------------------------ reads
    def get_round_input(self, round_id: int) -> RoundInput:
        with self.db.session() as s:
            round_ = RoundRepository(s).get(round_id)
            if round_ is None:
                raise RoundNotFoundError(round_id)
            return round_to_input(round_)

    def count_rounds(self) -> int:
        with self.db.session() as s:
            return RoundRepository(s).count()

    def count_sample_rounds(self) -> int:
        with self.db.session() as s:
            return RoundRepository(s).count_sample()

    def course_names(self) -> list[str]:
        with self.db.session() as s:
            return CourseRepository(s).list_names()

    def tee_names(self, course_name: str | None = None) -> list[str]:
        with self.db.session() as s:
            return RoundRepository(s).tees_for_course(course_name)

    def default_pars(self, course_name: str) -> dict[int, int]:
        """Pars from the most recent round at this course, keyed by hole number."""
        with self.db.session() as s:
            return {h.hole_number: h.par for h in RoundRepository(s).latest_holes_for_course(course_name)}

    def similar_rounds(self, r: RoundInput, exclude_id: int | None = None) -> list[int]:
        """IDs of stored rounds on the same day/course/hole count as ``r``."""
        with self.db.session() as s:
            matches = RoundRepository(s).find_same_day_same_course(
                r.played_on, r.course_name, r.holes_played
            )
            return [m.id for m in matches if m.id != exclude_id]

    def load_frames(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Return ``(rounds, holes)`` DataFrames for the analytics engine.

        Missing optional statistics remain ``NA`` (never zero).
        """
        with self.db.session() as s:
            rounds = RoundRepository(s).list_all()
            round_rows = [
                {
                    "round_id": r.id,
                    "date": pd.Timestamp(r.played_on),
                    "course_name": r.course.name,
                    "tee_name": r.tee_name or "",
                    "holes_played": r.holes_played,
                    "notes": r.notes or "",
                    "is_sample": bool(r.is_sample),
                }
                for r in rounds
            ]
            hole_rows = [
                {
                    "round_id": r.id,
                    "hole_number": h.hole_number,
                    "par": h.par,
                    "strokes": h.strokes,
                    "putts": h.putts,
                    "fairway_hit": h.fairway_hit,
                    "green_in_regulation": h.green_in_regulation,
                    "penalty_strokes": h.penalty_strokes,
                    "notes": h.notes or "",
                }
                for r in rounds
                for h in r.holes
            ]
        rounds_df = pd.DataFrame(round_rows, columns=ROUND_COLUMNS)
        holes_df = pd.DataFrame(hole_rows, columns=HOLE_COLUMNS)
        for col in ("putts", "penalty_strokes"):
            holes_df[col] = holes_df[col].astype("Int64")
        for col in ("fairway_hit", "green_in_regulation"):
            holes_df[col] = holes_df[col].astype("boolean")
        for col in ("round_id", "hole_number", "par", "strokes"):
            holes_df[col] = holes_df[col].astype("int64")
        rounds_df["round_id"] = rounds_df["round_id"].astype("int64")
        rounds_df["holes_played"] = rounds_df["holes_played"].astype("int64")
        return rounds_df, holes_df
