from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from fairway_analytics.models.base import Base

if TYPE_CHECKING:
    from fairway_analytics.models.round import Round


class Course(Base):
    """A golf course the golfer has played."""

    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    # Case/whitespace-insensitive key so "Pine Valley " and "pine valley" match.
    name_key: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    rounds: Mapped[list[Round]] = relationship(back_populates="course")

    @staticmethod
    def make_key(name: str) -> str:
        return " ".join(name.split()).casefold()

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Course(id={self.id!r}, name={self.name!r})"
