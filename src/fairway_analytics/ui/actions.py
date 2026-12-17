"""User-facing workflows shared by several pages (dialogs + service calls)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QStandardPaths, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QWidget

from fairway_analytics.services.backup_service import (
    BackupError,
    backup_database,
    default_backup_name,
    inspect_backup,
    restore_database,
)
from fairway_analytics.services.export_service import export_csv, export_excel
from fairway_analytics.services.import_service import ImportFileError
from fairway_analytics.services.sample_data import generate_sample_rounds
from fairway_analytics.services.template_service import build_template
from fairway_analytics.ui.app_context import AppContext
from fairway_analytics.ui.import_dialog import ImportPreviewDialog
from fairway_analytics.ui.round_editor import RoundEditorDialog
from fairway_analytics.utils.paths import data_dir


def _documents() -> str:
    return QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation) or str(Path.home())


def _busy(fn):  # type: ignore[no-untyped-def]
    """Show a wait cursor while ``fn`` runs."""
    from PySide6.QtCore import Qt

    QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    try:
        return fn()
    finally:
        QApplication.restoreOverrideCursor()


def info(parent: QWidget, title: str, text: str) -> None:
    QMessageBox.information(parent, title, text)


def error(parent: QWidget, title: str, text: str) -> None:
    QMessageBox.warning(parent, title, text)


def open_path(path: Path) -> None:
    """Open a file or folder with the operating system's default handler."""
    if sys.platform == "win32":
        os.startfile(str(path))  # type: ignore[attr-defined]  # noqa: S606
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])  # noqa: S603, S607
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


# ------------------------------------------------------------------ rounds
def add_round(parent: QWidget, ctx: AppContext) -> int | None:
    dlg = RoundEditorDialog(ctx, parent=parent)
    return dlg.saved_round_id if dlg.exec() else None


def edit_round(parent: QWidget, ctx: AppContext, round_id: int) -> bool:
    dlg = RoundEditorDialog(ctx, round_id=round_id, parent=parent)
    return bool(dlg.exec())


def delete_round(parent: QWidget, ctx: AppContext, round_id: int) -> bool:
    data = ctx.data().summary
    row = data[data["round_id"] == round_id]
    desc = "this round"
    if not row.empty:
        r = row.iloc[0]
        desc = f"the {int(r['holes_played'])}-hole round at {r['course_name']} on {r['date']:%b %d, %Y} (score {int(r['score'])})"
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Warning)
    box.setWindowTitle("Delete round?")
    box.setText(f"Delete {desc}?")
    box.setInformativeText("This removes the round and all of its hole-by-hole stats. "
                           "You can undo it only by restoring a backup.")
    delete_btn = box.addButton("Delete round", QMessageBox.ButtonRole.DestructiveRole)
    box.addButton(QMessageBox.StandardButton.Cancel)
    box.exec()
    if box.clickedButton() is not delete_btn:
        return False
    ctx.rounds.delete_round(round_id)
    ctx.notify_changed()
    return True


# ------------------------------------------------------------------ import
def import_files(parent: QWidget, ctx: AppContext) -> None:
    paths, _ = QFileDialog.getOpenFileNames(
        parent, "Import rounds", _documents(),
        "Spreadsheets (*.xlsx *.xlsm *.csv);;Excel workbook (*.xlsx *.xlsm);;CSV files (*.csv)")
    if not paths:
        return
    try:
        preview = _busy(lambda: ctx.importer.preview(paths))
    except ImportFileError as exc:
        error(parent, "Could not import", str(exc))
        return
    except Exception as exc:  # unexpected file problems should never crash the app
        error(parent, "Could not import", f"Something went wrong while reading the file:\n\n{exc}")
        return
    _confirm_and_commit(parent, ctx, preview)


def _confirm_and_commit(parent: QWidget, ctx: AppContext, preview) -> None:  # type: ignore[no-untyped-def]
    dlg = ImportPreviewDialog(preview, parent)
    if not dlg.exec():
        return
    try:
        result = _busy(lambda: ctx.importer.commit(preview, replace_conflicts=dlg.replace_conflicts))
    except Exception as exc:
        error(parent, "Import failed", f"Nothing was imported - your data is unchanged.\n\n{exc}")
        return
    ctx.notify_changed()
    info(parent, "Import complete", result.summary())


def load_sample_data(parent: QWidget, ctx: AppContext) -> None:
    answer = QMessageBox.question(
        parent, "Load sample data?",
        "This adds about 40 SYNTHETIC rounds at fictional courses so you can explore the app.\n\n"
        "They are clearly marked as sample data and can be removed at any time from the Data page.",
    )
    if answer != QMessageBox.StandardButton.Yes:
        return
    preview = ctx.importer.preview_inputs(generate_sample_rounds(), "Built-in sample data")
    if not preview.new:
        info(parent, "Sample data", "The sample rounds are already loaded.")
        return
    result = _busy(lambda: ctx.importer.commit(preview))
    ctx.notify_changed()
    info(parent, "Sample data loaded", result.summary())


def remove_sample_data(parent: QWidget, ctx: AppContext) -> None:
    n = ctx.rounds.count_sample_rounds()
    if not n:
        return
    answer = QMessageBox.question(parent, "Remove sample data?",
                                  f"Remove all {n} sample rounds? Your own rounds are not affected.")
    if answer == QMessageBox.StandardButton.Yes:
        removed = ctx.rounds.delete_sample_rounds()
        ctx.notify_changed()
        info(parent, "Sample data removed", f"Removed {removed} sample rounds.")


def save_template(parent: QWidget) -> None:
    path, _ = QFileDialog.getSaveFileName(
        parent, "Save blank template", str(Path(_documents()) / "Fairway Analytics - Rounds.xlsx"),
        "Excel workbook (*.xlsx)")
    if not path:
        return
    try:
        build_template(path)
    except OSError as exc:
        error(parent, "Could not save template", f"{exc}\n\nIf the file is open in Excel, close it and try again.")
        return
    box = QMessageBox(parent)
    box.setWindowTitle("Template saved")
    box.setText(f"Saved to:\n{path}\n\nFill in the Rounds and Holes sheets, save, then use Import spreadsheet.")
    open_btn = box.addButton("Open in Excel", QMessageBox.ButtonRole.AcceptRole)
    box.addButton(QMessageBox.StandardButton.Close)
    box.exec()
    if box.clickedButton() is open_btn:
        open_path(Path(path))


# ------------------------------------------------------------------ export
def export_data(parent: QWidget, ctx: AppContext, kind: str) -> None:
    data = ctx.data()
    if data.empty:
        info(parent, "Nothing to export", "There are no rounds yet.")
        return
    ext, filt = ("xlsx", "Excel workbook (*.xlsx)") if kind == "excel" else ("csv", "CSV file (*.csv)")
    path, _ = QFileDialog.getSaveFileName(
        parent, "Export rounds", str(Path(_documents()) / f"Fairway Analytics export.{ext}"), filt)
    if not path:
        return
    try:
        _busy(lambda: (export_excel if kind == "excel" else export_csv)(path, data.rounds, data.holes))
    except OSError as exc:
        error(parent, "Export failed", f"{exc}\n\nIf the file is open in another program, close it and try again.")
        return
    info(parent, "Export complete", f"Exported {len(data.rounds)} rounds to:\n{path}")


# ------------------------------------------------------------------ backup
def backup(parent: QWidget, ctx: AppContext) -> None:
    path, _ = QFileDialog.getSaveFileName(
        parent, "Back up your data", str(Path(_documents()) / default_backup_name()),
        "Fairway Analytics backup (*.db)")
    if not path:
        return
    try:
        backup_database(ctx.db, path)
    except (BackupError, OSError) as exc:
        error(parent, "Backup failed", str(exc))
        return
    info(parent, "Backup complete",
         f"Your data was backed up to:\n{path}\n\nKeep a copy somewhere safe, such as a USB drive.")


def restore(parent: QWidget, ctx: AppContext) -> None:
    path, _ = QFileDialog.getOpenFileName(
        parent, "Restore from backup", _documents(), "Fairway Analytics backup (*.db);;All files (*)")
    if not path:
        return
    try:
        rounds = inspect_backup(path)
    except BackupError as exc:
        error(parent, "Cannot restore this file", str(exc))
        return
    answer = QMessageBox.warning(
        parent, "Restore backup?",
        f"This backup contains {rounds} round{'s' if rounds != 1 else ''}.\n\n"
        "Restoring REPLACES all current data with the backup. A safety copy of your current data "
        "will be saved first.\n\nContinue?",
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
    )
    if answer != QMessageBox.StandardButton.Yes:
        return
    try:
        safety = restore_database(ctx.db, path)
    except (BackupError, OSError) as exc:
        error(parent, "Restore failed", str(exc))
        return
    ctx.notify_changed()
    info(parent, "Restore complete",
         f"Restored {rounds} rounds.\n\nYour previous data was saved to:\n{safety}")


def open_data_folder() -> None:
    open_path(data_dir())
