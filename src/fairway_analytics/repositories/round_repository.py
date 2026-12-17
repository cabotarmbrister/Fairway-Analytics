"""Data access for :class:`Round` and :class:`HoleStat` rows."""

from __future__ import annotations

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from fairway_analytics.models import Course, HoleStat, Round


class RoundRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, round_: Round) -> Round:
        self.session.add(round_)
        self.session.flush()
        return round_

    def get(self, round_id: int) -> Round | None:
        stmt = (
            select(Round)
            .options(selectinload(Round.holes), selectinload(Round.course))
            .where(Round.id == round_id)
        )
        return self.session.scalar(stmt)

    def delete(self, round_: Round) -> None:
        self.session.delete(round_)
        self.session.flush()

    def list_all(self) -> list[Round]:
        stmt = (
            select(Round)
            .options(selectinload(Round.holes), selectinload(Round.course))
            .order_by(Round.played_on, Round.id)
        )
        return list(self.session.scalars(stmt))

    def count(self) -> int:
        return int(self.session.scalar(select(func.count(Round.id))) or 0)

    def count_sample(self) -> int:
        return int(
            self.session.scalar(select(func.count(Round.id)).where(Round.is_sample.is_(True))) or 0
        )

    def sample_rounds(self) -> list[Round]:
        return list(self.session.scalars(select(Round).where(Round.is_sample.is_(True))))

    def find_by_fingerprint(self, fingerprint: str) -> list[Round]:
        return list(self.session.scalars(select(Round).where(Round.fingerprint == fingerprint)))

    def find_same_day_same_course(
        self, played_on: date, course_name: str, holes_played: int
    ) -> list[Round]:
        stmt = (
            select(Round)
            .join(Round.course)
            .where(
                Round.played_on == played_on,
                Course.name_key == Course.make_key(course_name),
                Round.holes_played == holes_played,
            )
        )
        return list(self.session.scalars(stmt))

    def tees_for_course(self, course_name: str | None) -> list[str]:
        stmt = select(Round.tee_name).where(Round.tee_name.is_not(None)).distinct()
        if course_name:
            stmt = stmt.join(Round.course).where(Course.name_key == Course.make_key(course_name))
        return sorted({t for t in self.session.scalars(stmt) if t})

    def latest_holes_for_course(self, course_name: str) -> list[HoleStat]:
        """Hole rows from the most recent round played at ``course_name``."""
        stmt = (
            select(Round)
            .join(Round.course)
            .options(selectinload(Round.holes))
            .where(Course.name_key == Course.make_key(course_name))
            .order_by(Round.holes_played.desc(), Round.played_on.desc(), Round.id.desc())
        )
        latest = self.session.scalars(stmt).first()
        return list(latest.holes) if latest else []
