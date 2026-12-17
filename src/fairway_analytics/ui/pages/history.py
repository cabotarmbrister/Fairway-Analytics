"""Round history: sortable, searchable list of every round."""

from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLineEdit, QVBoxLayout

from fairway_analytics.ui import actions
from fairway_analytics.ui.app_context import AppContext
from fairway_analytics.ui.pages.dashboard import Navigator
from fairway_analytics.ui.rounds_table import RoundsTableView
from fairway_analytics.ui.widgets import BasePage, EmptyState, button, label


class HistoryPage(BasePage):
    def __init__(self, ctx: AppContext, nav: Navigator) -> None:
        super().__init__(ctx)
        self.nav = nav
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 26, 32, 24)
        root.setSpacing(14)

        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(label("Round History", "PageTitle"))
        self.subtitle = label("", "PageSubtitle")
        titles.addWidget(self.subtitle)
        head.addLayout(titles, 1)
        head.addWidget(button("+ Add round", "Primary", self._add))
        root.addLayout(head)

        bar = QHBoxLayout()
        bar.setSpacing(10)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search course, tee, notes or date...")
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(300)
        self.search.setMaximumWidth(380)
        self.type_combo = QComboBox()
        self.type_combo.addItems(["All rounds", "18-hole", "9-hole"])
        bar.addWidget(self.search)
        bar.addWidget(self.type_combo)
        bar.addStretch(1)
        self.open_btn = button("Open details", on_click=self._open_selected)
        self.edit_btn = button("Edit", on_click=self._edit_selected)
        self.delete_btn = button("Delete", "Danger", self._delete_selected)
        for b in (self.open_btn, self.edit_btn, self.delete_btn):
            bar.addWidget(b)
        root.addLayout(bar)

        self.table = RoundsTableView()
        self.table.doubleClicked.connect(lambda _i: self._open_selected())
        self.table.activated.connect(lambda _i: self._open_selected())
        self.table.selectionModel().selectionChanged.connect(lambda *_: self._update_buttons())
        root.addWidget(self.table, 1)
        root.addWidget(label("Tip: click a column header to sort. Double-click a round to see hole-by-hole details.",
                             "Hint"))

        self.empty = EmptyState("No rounds yet", "Rounds you import or add will be listed here.",
                                [("Import spreadsheet", "Primary", lambda: actions.import_files(self, ctx)),
                                 ("Add a round", None, self._add)])
        root.addWidget(self.empty, 1)

        self.search.textChanged.connect(self._apply_filters)
        self.type_combo.currentIndexChanged.connect(self._apply_filters)
        self._update_buttons()

    def refresh(self) -> None:
        summary = self.ctx.data().summary
        self.table.set_summary(summary)
        empty = summary.empty
        self.empty.setVisible(empty)
        self.table.setVisible(not empty)
        self._apply_filters()

    def _apply_filters(self) -> None:
        self.table.proxy.set_text(self.search.text())
        self.table.proxy.set_holes({"18-hole": 18, "9-hole": 9}.get(self.type_combo.currentText()))
        total = self.table.source.rowCount()
        shown = self.table.proxy.rowCount()
        self.subtitle.setText(
            f"{total} round{'s' if total != 1 else ''} recorded" if shown == total
            else f"Showing {shown} of {total} rounds")
        self._update_buttons()

    def _update_buttons(self) -> None:
        has = self.table.selected_round_id() is not None
        for b in (self.open_btn, self.edit_btn, self.delete_btn):
            b.setEnabled(has)

    def _open_selected(self) -> None:
        rid = self.table.selected_round_id()
        if rid is not None:
            self.nav.open_round(rid)

    def _edit_selected(self) -> None:
        rid = self.table.selected_round_id()
        if rid is not None:
            actions.edit_round(self, self.ctx, rid)

    def _delete_selected(self) -> None:
        rid = self.table.selected_round_id()
        if rid is not None:
            actions.delete_round(self, self.ctx, rid)

    def _add(self) -> None:
        rid = actions.add_round(self, self.ctx)
        if rid is not None:
            self.table.select_round(rid)
