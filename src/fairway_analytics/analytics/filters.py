"""Filtering rounds by date range, course and round type."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd

ROUND_TYPES = ("All rounds", "18-hole", "9-hole")


@dataclass(frozen=True)
class RoundFilter:
    start: date | None = None
    end: date | None = None
    course: str | None = None  # None = all courses
    round_type: str = "All rounds"
    include_sample: bool = True

    def apply(self, summary: pd.DataFrame) -> pd.DataFrame:
        if summary.empty:
            return summary
        mask = pd.Series(True, index=summary.index)
        if self.start:
            mask &= summary["date"] >= pd.Timestamp(self.start)
        if self.end:
            mask &= summary["date"] <= pd.Timestamp(self.end)
        if self.course:
            mask &= summary["course_name"] == self.course
        if self.round_type == "18-hole":
            mask &= summary["holes_played"] == 18
        elif self.round_type == "9-hole":
            mask &= summary["holes_played"] == 9
        if not self.include_sample:
            mask &= ~summary["is_sample"].astype(bool)
        return summary[mask].reset_index(drop=True)
