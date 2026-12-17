"""Data management: import, export, backup/restore and round maintenance."""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLineEdit

from fairway_analytics.ui import actions
from fairway_analytics.ui.app_context import AppContext
from fairway_analytics.ui.pages.dashboard import Navigator
from fairway_analytics.ui.rounds_table import RoundsTableView
from fairway_analytics.ui.widgets import Banner, Card, ResponsiveGrid, ScrollPage, button, label
from fairway_analytics.utils.paths import database_path


def _action_card(title: str, text: str, buttons: list) -> Card:  # type: ignore[type-arg]
    card = Card(title)
    card.add(label(text, "Muted", wrap=True))
    card.body.addStretch(1)
    for b in buttons:
        card.add(b)
    return card


class DataPage(ScrollPage):
    def __init__(self, ctx: AppContext, nav: Navigator) -> None:
        super().__init__(ctx, "Data & Import", "Bring in your rounds, keep them safe, and take them anywhere.")
        self.nav = nav

        self.sample_banner = Banner("", "Remove sample data", lambda: actions.remove_sample_data(self, ctx))
        self.content.addWidget(self.sample_banner)

        grid = ResponsiveGrid(min_item_width=280, max_columns=3)
        grid.add(_action_card(
            "Import rounds",
            "Import an Excel workbook made from the template, or CSV files. You'll see a preview first; "
            "rounds you've already imported are skipped automatically.",
            [button("Import spreadsheet...", "Primary", lambda: actions.import_files(self, ctx)),
             button("Get blank Excel template...", on_click=lambda: actions.save_template(self)),
             button("Try sample data", on_click=lambda: actions.load_sample_data(self, ctx),
                    tooltip="Adds synthetic demo rounds at fictional courses")]))
        grid.add(_action_card(
            "Export",
            "Save every round to Excel (same layout as the template, plus a summary sheet) or to a "
            "single CSV file you can open anywhere.",
            [button("Export to Excel...", on_click=lambda: actions.export_data(self, ctx, "excel")),
             button("Export to CSV...", on_click=lambda: actions.export_data(self, ctx, "csv"))]))
        grid.add(_action_card(
            "Backup & restore",
            "Your data is stored only on this computer. Make a backup now and then and keep it somewhere "
            "safe. The app also keeps automatic daily backups.",
            [button("Back up now...", on_click=lambda: actions.backup(self, ctx)),
             button("Restore from backup...", on_click=lambda: actions.restore(self, ctx)),
             button("Open data folder", "Link", actions.open_data_folder,
                    tooltip=str(database_path()))]))
        self.content.addWidget(grid)

        rounds_card = Card("Your rounds", "Select a round to edit or delete it. Double-click to open its details.")
        bar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search...")
        self.search.setClearButtonEnabled(True)
        self.search.setMaximumWidth(300)
        bar.addWidget(self.search)
        bar.addStretch(1)
        self.count = label("", "Muted")
        bar.addWidget(self.count)
        bar.addSpacing(12)
        bar.addWidget(button("+ Add round", "Primary", lambda: actions.add_round(self, ctx)))
        self.edit_btn = button("Edit", on_click=self._edit)
        self.delete_btn = button("Delete", "Danger", self._delete)
        bar.addWidget(self.edit_btn)
        bar.addWidget(self.delete_btn)
        rounds_card.body.addLayout(bar)
        self.table = RoundsTableView()
        self.table.setMinimumHeight(380)
        self.table.doubleClicked.connect(lambda _i: self._open())
        self.table.selectionModel().selectionChanged.connect(lambda *_: self._update_buttons())
        rounds_card.add(self.table, 1)
        self.content.addWidget(rounds_card, 1)
        self.content.addWidget(label(f"Database location: {database_path()}", "Hint"))

        self.search.textChanged.connect(self.table.proxy.set_text)
        self._update_buttons()

    def refresh(self) -> None:
        data = self.ctx.data()
        self.table.set_summary(data.summary)
        n = len(data.summary)
        self.count.setText(f"{n} round{'s' if n != 1 else ''}")
        self.sample_banner.setVisible(data.sample_count > 0)
        self.sample_banner.text.setText(
            f"<b>{data.sample_count} sample rounds</b> (synthetic demo data) are loaded. "
            "Remove them before tracking your own game.")
        self._update_buttons()

    def _update_buttons(self) -> None:
        has = self.table.selected_round_id() is not None
        self.edit_btn.setEnabled(has)
        self.delete_btn.setEnabled(has)

    def _open(self) -> None:
        rid = self.table.selected_round_id()
        if rid is not None:
            self.nav.open_round(rid)

    def _edit(self) -> None:
        rid = self.table.selected_round_id()
        if rid is not None:
            actions.edit_round(self, self.ctx, rid)

    def _delete(self) -> None:
        rid = self.table.selected_round_id()
        if rid is not None:
            actions.delete_round(self, self.ctx, rid)
