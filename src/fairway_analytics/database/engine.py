"""SQLite engine/session management."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from fairway_analytics.database.migrations import migrate


def _enable_sqlite_pragmas(dbapi_connection, _connection_record) -> None:  # type: ignore[no-untyped-def]
    cursor = dbapi_connection.cursor()
    # SQLite does not enforce foreign keys unless asked to, per connection.
    cursor.execute("PRAGMA foreign_keys = ON")
    cursor.close()


class Database:
    """Owns the SQLAlchemy engine for one SQLite file.

    Use :meth:`session` for a transactional scope: the block commits on
    success and rolls back on any exception, so partial writes never persist.
    """

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.engine: Engine = self._create_engine()
        self._session_factory = sessionmaker(bind=self.engine, expire_on_commit=False)
        migrate(self.engine)

    def _create_engine(self) -> Engine:
        engine = create_engine(f"sqlite:///{self.path.as_posix()}", future=True)
        event.listen(engine, "connect", _enable_sqlite_pragmas)
        return engine

    @contextmanager
    def session(self) -> Iterator[Session]:
        session = self._session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def dispose(self) -> None:
        """Release all pooled connections (required before replacing the file)."""
        self.engine.dispose()

    def reopen(self) -> None:
        """Re-create the engine after the database file was replaced."""
        self.engine.dispose()
        self.engine = self._create_engine()
        self._session_factory = sessionmaker(bind=self.engine, expire_on_commit=False)
        migrate(self.engine)
