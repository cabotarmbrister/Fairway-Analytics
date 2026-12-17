"""Shared application state passed to every page."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
from PySide6.QtCore import QObject, Signal

from fairway_analytics.analytics.round_summary import summarize_rounds
from fairway_analytics.database import Database
from fairway_analytics.services.import_service import ImportService
from fairway_analytics.services.round_service import RoundService


@dataclass
class DataBundle:
    rounds: pd.DataFrame
    holes: pd.DataFrame
    summary: pd.DataFrame

    @property
    def empty(self) -> bool:
        return self.summary.empty

    @property
    def sample_count(self) -> int:
        return int(self.summary["is_sample"].astype(bool).sum()) if not self.empty else 0


class AppContext(QObject):
    """Owns services and a cached snapshot of the data.

    Any code that changes data must call :meth:`notify_changed`; pages listen
    to :attr:`data_changed` and refresh themselves, which keeps every screen
    consistent after imports, edits, deletes and restores.
    """

    data_changed = Signal()

    def __init__(self, db: Database) -> None:
        super().__init__()
        self.db = db
        self.rounds = RoundService(db)
        self.importer = ImportService(db)
        self._bundle: DataBundle | None = None

    def data(self) -> DataBundle:
        if self._bundle is None:
            rounds, holes = self.rounds.load_frames()
            self._bundle = DataBundle(rounds, holes, summarize_rounds(rounds, holes))
        return self._bundle

    def notify_changed(self) -> None:
        self._bundle = None
        self.data_changed.emit()
