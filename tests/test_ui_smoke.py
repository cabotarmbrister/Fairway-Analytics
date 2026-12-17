"""Headless GUI smoke tests: the window builds, pages render, and edits propagate."""

from __future__ import annotations

from datetime import date

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402

from fairway_analytics.database import Database  # noqa: E402
from fairway_analytics.services.sample_data import generate_sample_rounds  # noqa: E402
from fairway_analytics.ui.app_context import AppContext  # noqa: E402
from fairway_analytics.ui.main_window import MainWindow  # noqa: E402
from fairway_analytics.ui.round_editor import ROW_PAR, ROW_PUTTS, ROW_SCORE, RoundEditorDialog  # noqa: E402


@pytest.fixture(scope="module")
def app() -> QApplication:
    return QApplication.instance() or QApplication([])  # type: ignore[return-value]


def _pump(app: QApplication) -> None:
    for _ in range(3):
        app.processEvents()


def test_empty_app_launches(app: QApplication, db: Database) -> None:
    win = MainWindow(AppContext(db))
    win.show()
    _pump(app)
    for page in ("dashboard", "history", "analytics", "data"):
        win.go(page)
        _pump(app)
    dash = win.pages["dashboard"]
    assert not dash.empty.isHidden()  # type: ignore[attr-defined]  # welcome state shown
    assert dash.cards.isHidden()  # type: ignore[attr-defined]  # no fake stats
    win.close()


def test_pages_render_with_data_and_react_to_changes(app: QApplication, db: Database) -> None:
    ctx = AppContext(db)
    ctx.importer.commit(ctx.importer.preview_inputs(generate_sample_rounds(), "sample"))
    ctx.notify_changed()
    win = MainWindow(ctx)
    win.show()
    for page in ("dashboard", "history", "analytics", "data"):
        win.go(page)
        _pump(app)
    dash = win.pages["dashboard"]
    assert dash.c_rounds.value.text() == str(len(generate_sample_rounds()))  # type: ignore[attr-defined]

    rid = int(ctx.data().summary["round_id"].iloc[0])
    win.open_round(rid)
    _pump(app)
    detail = win.pages["round"]
    assert detail.scorecard.columnCount() > 9  # type: ignore[attr-defined]

    # Deleting data updates every page through the data_changed signal.
    ctx.rounds.delete_sample_rounds()
    ctx.notify_changed()
    win.go("dashboard")
    _pump(app)
    assert dash.empty.isVisible()  # type: ignore[attr-defined]
    win.close()


def test_round_editor_builds_valid_round(app: QApplication, db: Database) -> None:
    ctx = AppContext(db)
    dlg = RoundEditorDialog(ctx)
    dlg.course.setCurrentText("Editor Course")
    dlg.date_edit.setDate(date(2026, 5, 1))
    dlg.layout_combo.setCurrentIndex(1)  # front nine
    for hole in dlg.card.holes:
        dlg.card.set_cell(ROW_PAR, hole, "4")
        dlg.card.set_cell(ROW_SCORE, hole, "5")
        dlg.card.set_cell(ROW_PUTTS, hole, "2")
    r, errors = dlg.build_input()
    assert errors == [] and r is not None
    assert r.holes_played == 9 and r.total_strokes == 45
    assert all(h.fairway_hit is None for h in r.holes)

    dlg.card.set_cell(ROW_SCORE, 3, "")
    r, errors = dlg.build_input()
    assert r is None and any("Hole 3: score missing" in e for e in errors)
    dlg.close()
