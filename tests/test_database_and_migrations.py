"""Tests for SQLAlchemy database initialization and Alembic migrations."""

from __future__ import annotations

import pytest
from sqlalchemy import inspect, select

from mobileherotool.core.config import AppSettings
from mobileherotool.core.exceptions import DatabaseError
from mobileherotool.db.migrations import upgrade_database
from mobileherotool.db.models import AppSettingRecord, AuditLogRecord
from mobileherotool.db.session import DatabaseManager


def test_alembic_migrations_create_schema_and_support_crud(
    isolated_settings: AppSettings,
) -> None:
    isolated_settings.resolved_db_path.parent.mkdir(parents=True, exist_ok=True)
    upgrade_database(isolated_settings.database_url)

    db = DatabaseManager(isolated_settings.database_url)
    try:
        assert db.health_check() is True
        inspector = inspect(db.engine)
        tables = set(inspector.get_table_names())
        assert "app_settings" in tables
        assert "audit_logs" in tables
        assert "alembic_version" in tables

        with db.session_scope() as session:
            session.add(AppSettingRecord(key="test_key", value="test_val"))
            session.add(
                AuditLogRecord(
                    event_type="TEST_EVENT",
                    actor="pytest",
                    target="unit",
                    outcome="VERIFIED",
                )
            )

        with db.session_scope() as session:
            rec = session.scalar(
                select(AppSettingRecord).where(AppSettingRecord.key == "test_key")
            )
            assert rec is not None
            assert rec.value == "test_val"
    finally:
        db.dispose()


def test_session_scope_rolls_back_on_exception(
    isolated_settings: AppSettings,
) -> None:
    isolated_settings.resolved_db_path.parent.mkdir(parents=True, exist_ok=True)
    upgrade_database(isolated_settings.database_url)
    db = DatabaseManager(isolated_settings.database_url)
    try:
        with pytest.raises(DatabaseError):
            with db.session_scope() as session:
                session.add(AppSettingRecord(key="rollback_key", value="should_not_persist"))
                raise RuntimeError("forced failure")

        with db.session_scope() as session:
            rec = session.scalar(
                select(AppSettingRecord).where(AppSettingRecord.key == "rollback_key")
            )
            assert rec is None
    finally:
        db.dispose()
