"""Sortable / filterable table of rounds."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pandas as pd
from PySide6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QPersistentModelIndex,
    QSortFilterProxyModel,
    Qt,
)
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTableView

from fairway_analytics.ui.formatting import DASH, fmt_date, fmt_int, fmt_signed, is_missing

SORT_ROLE = Qt.ItemDataRole.UserRole + 1
ROUND_ID_ROLE = Qt.ItemDataRole.UserRole + 2

Index = QModelIndex | QPersistentModelIndex


@dataclass(frozen=True)
class ColumnSpec:
    header: str
    display: Callable[[pd.Series], str]
    sort_key: Callable[[pd.Series], Any]
    tooltip: str = ""


def _pair(hit: str, total: str) -> Callable[[pd.Series], str]:
    def fmt(r: pd.Series) -> str:
        return f"{int(r[hit])}/{int(r[total])}" if int(r[total]) else DASH
    return fmt


def _pair_sort(hit: str, total: str) -> Callable[[pd.Series], float]:
    return lambda r: (r[hit] / r[total]) if r[total] else -1.0


def _num_sort(col: str) -> Callable[[pd.Series], float]:
    return lambda r: -1e9 if is_missing(r[col]) else float(r[col])


COLUMNS: list[ColumnSpec] = [
    ColumnSpec("Date", lambda r: fmt_date(r["date"]), lambda r: (r["date"].value, r["round_id"])),
    ColumnSpec("Course", lambda r: r["course_name"] + ("  (sample)" if r["is_sample"] else ""),
               lambda r: r["course_name"].casefold()),
    ColumnSpec("Tee", lambda r: r["tee_name"] or DASH, lambda r: (r["tee_name"] or "").casefold()),
    ColumnSpec("Holes", lambda r: str(int(r["holes_played"])), lambda r: int(r["holes_played"])),
    ColumnSpec("Par", lambda r: str(int(r["par"])), lambda r: int(r["par"])),
    ColumnSpec("Score", lambda r: str(int(r["score"])), lambda r: int(r["score"])),
    ColumnSpec("To Par", lambda r: fmt_signed(r["to_par"]), lambda r: int(r["to_par"]),
               "Strokes relative to par for the holes played"),
    ColumnSpec("Putts", lambda r: fmt_int(r["putts"]), _num_sort("putts"),
               "Total putts (blank if not recorded on every hole)"),
    ColumnSpec("Fairways", _pair("fairways_hit", "fairways_possible"),
               _pair_sort("fairways_hit", "fairways_possible"), "Fairways hit / par 4-5 holes tracked"),
    ColumnSpec("GIR", _pair("gir_hit", "gir_tracked"), _pair_sort("gir_hit", "gir_tracked"),
               "Greens in regulation / holes tracked"),
    ColumnSpec("Penalties", lambda r: fmt_int(r["penalties"]), _num_sort("penalties")),
]


class RoundsTableModel(QAbstractTableModel):
    def __init__(self) -> None:
        super().__init__()
        self._df = pd.DataFrame()
        self._rows: list[pd.Series] = []

    def set_summary(self, summary: pd.DataFrame) -> None:
        self.beginResetModel()
        self._df = summary
        self._rows = [row for _, row in summary.iterrows()]
        self.endResetModel()

    def rowCount(self, parent: Index = QModelIndex()) -> int:  # noqa: B008
        return 0 if parent.isValid() else len(self._rows)

    def columnCount(self, parent: Index = QModelIndex()) -> int:  # noqa: B008
        return 0 if parent.isValid() else len(COLUMNS)

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if orientation == Qt.Orientation.Horizontal:
            if role == Qt.ItemDataRole.DisplayRole:
                return COLUMNS[section].header
            if role == Qt.ItemDataRole.ToolTipRole:
                return COLUMNS[section].tooltip or None
        return None

    def data(self, index: Index, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid():
            return None
        row = self._rows[index.row()]
        spec = COLUMNS[index.column()]
        if role == Qt.ItemDataRole.DisplayRole:
            return spec.display(row)
        if role == SORT_ROLE:
            return spec.sort_key(row)
        if role == ROUND_ID_ROLE:
            return int(row["round_id"])
        if role == Qt.ItemDataRole.TextAlignmentRole:
            if index.column() in (1, 2):
                return int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            return int(Qt.AlignmentFlag.AlignCenter)
        if role == Qt.ItemDataRole.ForegroundRole and spec.header == "To Par":
            tp = int(row["to_par"])
            return QColor("#1757AC") if tp < 0 else None
        if role == Qt.ItemDataRole.ForegroundRole and spec.header == "Course" and row["is_sample"]:
            return QColor("#8A6D12")
        if role == Qt.ItemDataRole.ToolTipRole and row["notes"]:
            return str(row["notes"])
        return None


class RoundsFilterProxy(QSortFilterProxyModel):
    def __init__(self) -> None:
        super().__init__()
        self.setSortRole(SORT_ROLE)
        self.text = ""
        self.holes: int | None = None

    def set_text(self, text: str) -> None:
        self.text = text.strip().casefold()
        self.invalidate()

    def set_holes(self, holes: int | None) -> None:
        self.holes = holes
        self.invalidate()

    def filterAcceptsRow(self, source_row: int, source_parent: Index) -> bool:
        model = self.sourceModel()
        assert isinstance(model, RoundsTableModel)
        row = model._rows[source_row]
        if self.holes and int(row["holes_played"]) != self.holes:
            return False
        if self.text:
            hay = " ".join([row["course_name"], row["tee_name"] or "", row["notes"] or "",
                            fmt_date(row["date"]), str(row["date"].date())]).casefold()
            return self.text in hay
        return True

    def lessThan(self, left: Index, right: Index) -> bool:
        a, b = left.data(SORT_ROLE), right.data(SORT_ROLE)
        try:
            return a < b
        except TypeError:
            return str(a) < str(b)


class RoundsTableView(QTableView):
    def __init__(self) -> None:
        super().__init__()
        self.source = RoundsTableModel()
        self.proxy = RoundsFilterProxy()
        self.proxy.setSourceModel(self.source)
        self.setModel(self.proxy)
        self.setSortingEnabled(True)
        self.sortByColumn(0, Qt.SortOrder.DescendingOrder)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(34)
        header = self.horizontalHeader()
        header.setHighlightSections(False)
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setMinimumSectionSize(64)

    def set_summary(self, summary: pd.DataFrame) -> None:
        selected = self.selected_round_id()
        self.source.set_summary(summary)
        if selected is not None:
            self.select_round(selected)

    def selected_round_id(self) -> int | None:
        rows = self.selectionModel().selectedRows()
        return int(rows[0].data(ROUND_ID_ROLE)) if rows else None

    def select_round(self, round_id: int) -> None:
        for r in range(self.proxy.rowCount()):
            idx = self.proxy.index(r, 0)
            if idx.data(ROUND_ID_ROLE) == round_id:
                self.selectRow(r)
                self.scrollTo(idx)
                return
