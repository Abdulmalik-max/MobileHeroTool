"""Core SQLAlchemy ORM models for MobileHeroTool."""

from __future__ import annotations

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from mobileherotool.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class AppSettingRecord(Base, TimestampMixin):
    """Persisted application setting key-value pair."""

    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False, default="")
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)


class AuditLogRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable audit log record for security and diagnostic actions."""

    __tablename__ = "audit_logs"

    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    actor: Mapped[str] = mapped_column(String(64), nullable=False, default="system")
    target: Mapped[str | None] = mapped_column(String(128), nullable=True)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False, default="UNKNOWN")
    details_json: Mapped[str | None] = mapped_column(Text, nullable=True)
