"""PyInstaller entry point (kept tiny so the package itself is analysed normally)."""

from fairway_analytics.main import main

if __name__ == "__main__":
    raise SystemExit(main())
