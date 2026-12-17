"""Application entry point."""

from __future__ import annotations

import logging
import os
import sys
import traceback

os.environ.setdefault("QT_API", "pyside6")

from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from fairway_analytics import APP_ID, APP_NAME, __version__
from fairway_analytics.utils.paths import data_dir, database_path, resource_path

log = logging.getLogger("fairway_analytics")


from fairway_analytics.ui.widgets import WheelGuard  # noqa: E402


def _setup_logging() -> None:
    logging.basicConfig(
        filename=str(data_dir() / "fairway_analytics.log"),
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def _install_excepthook() -> None:
    """Show unexpected errors in a dialog instead of silently closing."""

    def hook(exc_type, exc, tb) -> None:  # type: ignore[no-untyped-def]
        log.error("Unhandled exception", exc_info=(exc_type, exc, tb))
        if QApplication.instance() is not None:
            QMessageBox.critical(
                None, f"{APP_NAME} - unexpected error",
                f"Something went wrong:\n\n{exc}\n\nYour data has not been lost. Details were written to "
                f"{data_dir() / 'fairway_analytics.log'}",
            )
        else:
            traceback.print_exception(exc_type, exc, tb)

    sys.excepthook = hook


def main(argv: list[str] | None = None) -> int:
    _setup_logging()
    if sys.platform == "win32":
        try:  # give the taskbar our own icon instead of Python's
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001 - purely cosmetic
            pass

    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setOrganizationName(APP_ID)
    app.setStyle("Fusion")
    app._wheel_guard = WheelGuard(app)  # type: ignore[attr-defined]
    app.installEventFilter(app._wheel_guard)  # type: ignore[attr-defined]
    app.setFont(QFont("Segoe UI", 10))
    icon_file = resource_path("icon.png")
    if icon_file.exists():
        app.setWindowIcon(QIcon(str(icon_file)))
    _install_excepthook()

    # Import UI lazily so Qt is initialised first.
    from fairway_analytics.database import Database
    from fairway_analytics.services.backup_service import auto_backup
    from fairway_analytics.ui.app_context import AppContext
    from fairway_analytics.ui.main_window import MainWindow
    from fairway_analytics.ui.theme import stylesheet

    app.setStyleSheet(stylesheet())
    try:
        db = Database(database_path())
    except Exception as exc:  # noqa: BLE001
        log.exception("Could not open database")
        QMessageBox.critical(None, APP_NAME, f"Could not open your data file:\n{database_path()}\n\n{exc}")
        return 1
    try:
        auto_backup(db)
    except Exception:  # noqa: BLE001 - a failed auto-backup must never block startup
        log.exception("Automatic backup failed")

    ctx = AppContext(db)
    window = MainWindow(ctx)
    window.show()
    log.info("Started %s %s with database %s", APP_NAME, __version__, db.path)
    if "--self-test" in (argv if argv is not None else sys.argv):
        from PySide6.QtCore import QTimer

        QTimer.singleShot(500, lambda: app.exit(_self_test(app, window, ctx)))
    return app.exec()


def _self_test(app: QApplication, window, ctx) -> int:  # type: ignore[no-untyped-def]
    """Exercise the core workflow inside a packaged build; returns an exit code.

    Run with FAIRWAY_DATA_DIR pointing at an empty temporary folder - it loads
    SYNTHETIC sample data into whatever database is configured.
    """
    try:
        from fairway_analytics.services.export_service import export_excel
        from fairway_analytics.services.sample_data import generate_sample_rounds

        result = ctx.importer.commit(ctx.importer.preview_inputs(generate_sample_rounds(), "self-test"))
        ctx.notify_changed()
        for page in ("dashboard", "history", "analytics", "data"):
            window.go(page)
            app.processEvents()
        data = ctx.data()
        window.open_round(int(data.summary["round_id"].iloc[0]))
        app.processEvents()
        export_excel(data_dir() / "self_test_export.xlsx", data.rounds, data.holes)
        log.info("Self-test passed: %s", result.summary())
        return 0
    except Exception:  # noqa: BLE001
        log.exception("Self-test failed")
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
