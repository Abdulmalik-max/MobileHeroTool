"""SQLAlchemy implementation of the AuditLogRepository."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import desc, select

from mobileherotool.db.models import AuditLogRecord
from mobileherotool.db.session import DatabaseManager
from mobileherotool.domain.statuses import DiagnosticOutcome


class SqlAlchemyAuditLogRepository:
    """Persists and queries immutable audit log records in SQLite."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self._db = db_manager

    def record(
        self,
        *,
        event_type: str,
        actor: str,
        target: str | None,
        outcome: DiagnosticOutcome,
        details: dict[str, Any] | None = None,
    ) -> str:
        """Persist an audit log record and return its generated UUID."""
        entry = AuditLogRecord(
            event_type=event_type,
            actor=actor,
            target=target,
            outcome=outcome.value,
            details_json=json.dumps(details, ensure_ascii=False) if details else None,
        )
        with self._db.session_scope() as session:
            session.add(entry)
            session.flush()
            return entry.id

    def list_recent(self, *, limit: int = 100) -> list[AuditLogRecord]:
        """Return the most recent audit log records ordered newest-first."""
        with self._db.session_scope() as session:
            stmt = select(AuditLogRecord).order_by(desc(AuditLogRecord.created_at)).limit(limit)
            return list(session.scalars(stmt).all())
