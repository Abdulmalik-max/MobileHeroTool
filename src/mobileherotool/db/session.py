"""SQLite/SQLAlchemy engine and session lifecycle management."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from mobileherotool.core.exceptions import DatabaseError


def _configure_sqlite_connection(dbapi_connection: Any, _connection_record: Any) -> None:
    """Enable SQLite foreign keys and WAL mode on each new connection."""
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
    finally:
        cursor.close()


class DatabaseManager:
    """Manages SQLAlchemy engine, session factory, and safe disposal."""

    def __init__(self, database_url: str, *, echo: bool = False) -> None:
        self._database_url = database_url
        try:
            self._engine: Engine = create_engine(
                database_url,
                echo=echo,
                future=True,
                connect_args={"check_same_thread": False},
            )
            if database_url.startswith("sqlite"):
                event.listen(self._engine, "connect", _configure_sqlite_connection)
            self._session_factory = sessionmaker(
                bind=self._engine,
                autoflush=False,
                expire_on_commit=False,
                class_=Session,
            )
        except Exception as exc:
            raise DatabaseError(f"Failed to initialize database engine: {exc}") from exc

    @property
    def engine(self) -> Engine:
        """Return the underlying SQLAlchemy engine."""
        return self._engine

    @property
    def session_factory(self) -> sessionmaker[Session]:
        """Return the SQLAlchemy sessionmaker."""
        return self._session_factory

    @contextmanager
    def session_scope(self) -> Iterator[Session]:
        """Provide a transactional scope around a series of operations."""
        session = self._session_factory()
        try:
            yield session
            session.commit()
        except Exception as exc:
            session.rollback()
            raise DatabaseError(f"Database transaction failed: {exc}") from exc
        finally:
            session.close()

    def health_check(self) -> bool:
        """Verify database connectivity with a lightweight query."""
        try:
            with self._engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception as exc:
            raise DatabaseError(f"Database health check failed: {exc}") from exc

    def dispose(self) -> None:
        """Dispose the SQLAlchemy engine and release all pooled connections."""
        self._engine.dispose()
