"""Data access for :class:`Course` rows."""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from fairway_analytics.models import Course, Round


class CourseRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_name(self, name: str) -> Course | None:
        return self.session.scalar(select(Course).where(Course.name_key == Course.make_key(name)))

    def get_or_create(self, name: str) -> Course:
        clean = " ".join(name.split())
        course = self.get_by_name(clean)
        if course is None:
            course = Course(name=clean, name_key=Course.make_key(clean))
            self.session.add(course)
            self.session.flush()
        return course

    def list_names(self) -> list[str]:
        return list(self.session.scalars(select(Course.name).order_by(Course.name)))

    def delete_unused(self) -> int:
        """Remove courses that no longer have any rounds."""
        used = select(Round.course_id).distinct()
        result = self.session.execute(delete(Course).where(Course.id.not_in(used)))
        return int(result.rowcount or 0)
