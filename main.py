"""Convenience launcher: ``python main.py`` from the repository root.

Equivalent to ``python -m fairway_analytics`` once the package is installed.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from fairway_analytics.main import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
