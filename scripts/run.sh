#!/usr/bin/env bash
# Set up (first run) and launch Fairway Analytics from source on macOS/Linux.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ ! -d .venv ]; then
  python3 -m venv .venv
  .venv/bin/python -m pip install --upgrade pip
  .venv/bin/python -m pip install -r requirements-dev.txt
fi
exec .venv/bin/python main.py
