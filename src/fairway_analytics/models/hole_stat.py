from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from fairway_analytics.models.base import Base

if TYPE_CHECKING:
    from fairway_analytics.models.round import Round


class HoleStat(Base):
    """Statistics for a single hole within a round.

    Optional statistics are stored as NULL when they were not recorded - they
    are never silently converted to zero.
    """

    __tablename__ = "hole_stats"
    __table_args__ = (
        UniqueConstraint("round_id", "hole_number", name="uq_hole_stats_round_hole"),
        CheckConstraint("hole_number BETWEEN 1 AND 18", name="hole_number_range"),
        CheckConstraint("par BETWEEN 3 AND 6", name="par_range"),
        CheckConstraint("strokes >= 1", name="strokes_positive"),
        CheckConstraint("putts IS NULL OR putts >= 0", name="putts_non_negative"),
        CheckConstraint(
            "penalty_strokes IS NULL OR penalty_strokes >= 0", name="penalties_non_negative"
        ),
        CheckConstraint("fairway_hit IS NULL OR par >= 4", name="fairway_only_par4_plus"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    round_id: Mapped[int] = mapped_column(
        ForeignKey("rounds.id", ondelete="CASCADE"), nullable=False, index=True
    )
    hole_number: Mapped[int] = mapped_column(Integer, nullable=False)
    par: Mapped[int] = mapped_column(Integer, nullable=False)
    strokes: Mapped[int] = mapped_column(Integer, nullable=False)
    putts: Mapped[int | None] = mapped_column(Integer)
    fairway_hit: Mapped[bool | None] = mapped_column(Boolean)
    green_in_regulation: Mapped[bool | None] = mapped_column(Boolean)
    penalty_strokes: Mapped[int | None] = mapped_column(Integer)
    notes: Mapped[str | None] = mapped_column(Text)

    round: Mapped[Round] = relationship(back_populates="holes")
