"""Database backup and restore.

Backups use SQLite's online backup API, which produces a consistent copy even
while the app holds the database open. Restoring validates the chosen file,
saves a safety copy of the current data, then swaps the file in.
"""

from __future__ import annotations

import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

from fairway_analytics.database import Database
from fairway_analytics.database.migrations import LATEST_SCHEMA_VERSION
from fairway_analytics.utils.paths import backups_dir

REQUIRED_TABLES = {"courses", "rounds", "hole_stats"}
AUTO_BACKUP_KEEP = 10


class BackupError(RuntimeError):
    pass


def _timestamp() -> str:
    return datetime.now().strftime("%Y-%m-%d_%H%M%S")


def default_backup_name() -> str:
    return f"fairway-analytics-backup_{_timestamp()}.db"


def backup_database(db: Database, destination: Path | str) -> Path:
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.resolve() == db.path.resolve():
        raise BackupError("Choose a different location than the live database.")
    src = sqlite3.connect(db.path)
    dst = sqlite3.connect(destination)
    try:
        with dst:
            src.backup(dst)
    finally:
        dst.close()
        src.close()
    return destination


def inspect_backup(path: Path | str) -> int:
    """Validate a backup file. Returns the number of rounds it contains."""
    path = Path(path)
    if not path.is_file():
        raise BackupError(f"File not found: {path}")
    with path.open("rb") as fh:
        if fh.read(16) != b"SQLite format 3\x00":
            raise BackupError(f"{path.name} is not a Fairway Analytics backup (not a SQLite database).")
    conn = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    try:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not REQUIRED_TABLES <= tables:
            raise BackupError(f"{path.name} does not contain Fairway Analytics data.")
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version > LATEST_SCHEMA_VERSION:
            raise BackupError(
                "This backup was made by a newer version of Fairway Analytics. "
                "Please update the app before restoring it."
            )
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise BackupError(f"{path.name} appears to be damaged (integrity check failed).")
        return int(conn.execute("SELECT COUNT(*) FROM rounds").fetchone()[0])
    except sqlite3.DatabaseError as exc:
        raise BackupError(f"Could not read {path.name}: {exc}") from exc
    finally:
        conn.close()


def restore_database(db: Database, source: Path | str) -> Path:
    """Replace the live database with ``source``.

    Returns the path of the safety copy made of the data being replaced.
    """
    source = Path(source)
    inspect_backup(source)
    safety = backup_database(db, backups_dir() / f"before-restore_{_timestamp()}.db")
    db.dispose()
    tmp = db.path.with_suffix(".restoring")
    try:
        shutil.copy2(source, tmp)
        tmp.replace(db.path)
    except OSError as exc:
        tmp.unlink(missing_ok=True)
        db.reopen()
        raise BackupError(f"Restore failed, your data was not changed: {exc}") from exc
    db.reopen()
    return safety


def auto_backup(db: Database, keep: int = AUTO_BACKUP_KEEP) -> Path | None:
    """Make at most one automatic backup per day and keep the newest ``keep``."""
    if not db.path.exists():
        return None
    folder = backups_dir()
    today = datetime.now().strftime("%Y-%m-%d")
    target = folder / f"auto_{today}.db"
    if not target.exists():
        backup_database(db, target)
    autos = sorted(folder.glob("auto_*.db"))
    for old in autos[:-keep]:
        old.unlink(missing_ok=True)
    return target
