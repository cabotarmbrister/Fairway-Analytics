"""Filesystem locations used by the application.

User data lives in a per-user application data directory, never inside the
source tree:

* Windows: ``%LOCALAPPDATA%\\FairwayAnalytics``
* macOS:   ``~/Library/Application Support/FairwayAnalytics``
* Linux:   ``$XDG_DATA_HOME/fairway-analytics`` (default ``~/.local/share``)

Set the ``FAIRWAY_DATA_DIR`` environment variable to override the location
(used by the test-suite and handy for portable installs).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from fairway_analytics import APP_ID

DATABASE_FILENAME = "fairway_analytics.db"


def data_dir() -> Path:
    """Return (and create) the directory holding the user's database."""
    override = os.environ.get("FAIRWAY_DATA_DIR")
    if override:
        path = Path(override)
    elif sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        path = Path(base) / APP_ID
    elif sys.platform == "darwin":
        path = Path.home() / "Library" / "Application Support" / APP_ID
    else:
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
        path = Path(base) / "fairway-analytics"
    path.mkdir(parents=True, exist_ok=True)
    return path


def database_path() -> Path:
    return data_dir() / DATABASE_FILENAME


def backups_dir() -> Path:
    path = data_dir() / "backups"
    path.mkdir(parents=True, exist_ok=True)
    return path


def resource_root() -> Path:
    """Directory containing bundled resources (works inside PyInstaller too)."""
    bundle_dir = getattr(sys, "_MEIPASS", None)
    if bundle_dir:
        return Path(bundle_dir) / "fairway_analytics" / "resources"
    return Path(__file__).resolve().parent.parent / "resources"


def resource_path(name: str) -> Path:
    return resource_root() / name
