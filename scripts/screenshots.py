"""Render every page with SYNTHETIC sample data and save PNG screenshots.

Usage:  python scripts/screenshots.py [output_dir]

Uses a throwaway database in a temporary folder - your real data is untouched.
Handy for checking the UI after changes and for README images.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ["FAIRWAY_DATA_DIR"] = tempfile.mkdtemp(prefix="fairway_shots_")
os.environ.setdefault("QT_API", "pyside6")

from PySide6.QtWidgets import QApplication  # noqa: E402


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "screenshots"
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    from fairway_analytics.database import Database
    from fairway_analytics.services.sample_data import generate_sample_rounds
    from fairway_analytics.ui.app_context import AppContext
    from fairway_analytics.ui.main_window import MainWindow
    from fairway_analytics.ui.theme import stylesheet
    from fairway_analytics.utils.paths import database_path

    app.setStyleSheet(stylesheet())
    ctx = AppContext(Database(database_path()))
    win = MainWindow(ctx)
    win.resize(1440, 960)
    win.show()

    def shot(name: str, full: bool = False) -> None:
        for _ in range(5):
            app.processEvents()
        page = win.stack.currentWidget()
        scroll = getattr(page, "scroll", None)
        if full and scroll is not None:
            inner = scroll.widget()
            inner.grab().save(str(out / f"{name}.png"))
        else:
            win.grab().save(str(out / f"{name}.png"))
        print("saved", out / f"{name}.png")

    shot("01_empty_dashboard")
    preview = ctx.importer.preview_inputs(generate_sample_rounds(), "sample")
    ctx.importer.commit(preview)
    ctx.notify_changed()
    win.go("dashboard")
    shot("02_dashboard")
    shot("02b_dashboard_full", full=True)
    win.go("history")
    shot("03_history")
    rid = int(ctx.data().summary.sort_values("score").iloc[0]["round_id"])
    win.open_round(rid)
    shot("04_round_detail", full=True)
    win.go("analytics")
    shot("05_analytics")
    shot("05b_analytics_full", full=True)
    win.go("data")
    shot("06_data")
    win.resize(1000, 760)
    win.go("dashboard")
    shot("07_dashboard_narrow")

    from fairway_analytics.ui.round_editor import RoundEditorDialog

    dlg = RoundEditorDialog(ctx, round_id=rid, parent=win)
    dlg.show()
    for _ in range(5):
        app.processEvents()
    dlg.grab().save(str(out / "08_round_editor.png"))
    print("saved", out / "08_round_editor.png")
    dlg.close()
    win.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
