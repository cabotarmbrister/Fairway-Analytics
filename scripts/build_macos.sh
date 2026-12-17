#!/usr/bin/env bash
# Build "Fairway Analytics.app" on a Mac and zip it for a GitHub release.
# Must be run on macOS (PyInstaller cannot cross-compile).
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
[ -x "$PY" ] || { python3 -m venv .venv; $PY -m pip install --upgrade pip; $PY -m pip install -r requirements-dev.txt; }
VERSION=$($PY -c "import sys; sys.path.insert(0, 'src'); import fairway_analytics as f; print(f.__version__)")
$PY -m pytest -q
$PY -m PyInstaller --noconfirm --clean fairway_analytics.spec
mkdir -p release
# ditto preserves the bundle structure and permissions correctly.
ditto -c -k --keepParent "dist/Fairway Analytics.app" "release/FairwayAnalytics-${VERSION}-macos.zip"
echo "Release archive: release/FairwayAnalytics-${VERSION}-macos.zip"
