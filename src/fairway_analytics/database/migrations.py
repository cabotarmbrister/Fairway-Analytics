"""Lightweight schema versioning based on SQLite's ``PRAGMA user_version``.

Migration strategy
------------------
* Every released schema has an integer version. The current version is stored
  in the database header (``PRAGMA user_version``).
* A brand-new database is created directly at the latest version with
  ``Base.metadata.create_all``.
* An existing database runs each pending step in :data:`MIGRATIONS` in order,
  inside a single transaction, so a failed upgrade leaves the file untouched.
* To change the schema later: update the ORM models, then append a function
  ``_migrate_to_vN(conn)`` that issues the equivalent ``ALTER TABLE`` / table
  rebuild SQL, and register it in :data:`MIGRATIONS`. Never edit old steps.

This keeps the app dependency-light (no Alembic) while remaining safe for a
single-user desktop database. See ``docs/ARCHITECTURE.md`` for details.
"""

from __future__ import annotations

from collections.abc import Callable

from sqlalchemy import Connection, Engine, inspect, text

from fairway_analytics.models import Base

MigrationStep = Callable[[Connection], None]

# version -> function upgrading from (version - 1) to version.
MIGRATIONS: dict[int, MigrationStep] = {
    # 2: _migrate_to_v2,   <- example of how future steps are registered
}

LATEST_SCHEMA_VERSION = 1 + len(MIGRATIONS)


class SchemaTooNewError(RuntimeError):
    """The database was written by a newer version of the application."""


def get_schema_version(conn: Connection) -> int:
    return int(conn.execute(text("PRAGMA user_version")).scalar_one())


def _set_schema_version(conn: Connection, version: int) -> None:
    conn.execute(text(f"PRAGMA user_version = {int(version)}"))


def migrate(engine: Engine) -> int:
    """Bring the database up to :data:`LATEST_SCHEMA_VERSION`. Returns the version."""
    with engine.begin() as conn:
        version = get_schema_version(conn)
        has_tables = bool(inspect(conn).get_table_names())

        if version == 0 and not has_tables:
            Base.metadata.create_all(conn)
            _set_schema_version(conn, LATEST_SCHEMA_VERSION)
            return LATEST_SCHEMA_VERSION

        if version == 0:
            # Tables exist but were never versioned: treat as v1.
            version = 1

        if version > LATEST_SCHEMA_VERSION:
            raise SchemaTooNewError(
                f"This database uses schema version {version}, but this copy of the "
                f"app only understands up to version {LATEST_SCHEMA_VERSION}. "
                "Please install the latest version of Fairway Analytics."
            )

        for target in range(version + 1, LATEST_SCHEMA_VERSION + 1):
            MIGRATIONS[target](conn)
        _set_schema_version(conn, LATEST_SCHEMA_VERSION)
        return LATEST_SCHEMA_VERSION
