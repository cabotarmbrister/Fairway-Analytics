from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from fairway_analytics.models.base import Base

if TYPE_CHECKING:
    from fairway_analytics.models.course import Course
    from fairway_analytics.models.hole_stat import HoleStat


class Round(Base):
    """One round of golf (9 or 18 holes) played on a given date."""

    __tablename__ = "rounds"
    __table_args__ = (
        CheckConstraint("holes_played IN (9, 18)", name="holes_played_9_or_18"),
        Index("ix_rounds_played_on", "played_on"),
        Index("ix_rounds_fingerprint", "fingerprint"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(
        ForeignKey("courses.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    played_on: Mapped[date] = mapped_column(Date, nullable=False)
    tee_name: Mapped[str | None] = mapped_column(String(100))
    holes_played: Mapped[int] = mapped_column(Integer, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    # Content hash used to detect duplicate imports (see services.fingerprint).
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    # True for rounds loaded from the bundled synthetic demo data set.
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    course: Mapped[Course] = relationship(back_populates="rounds")
    holes: Mapped[list[HoleStat]] = relationship(
        back_populates="round",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="HoleStat.hole_number",
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Round(id={self.id!r}, played_on={self.played_on!r}, holes={self.holes_played!r})"
