"""SQLAlchemy ORM models for MobileHeroTool Backup and Restore."""

from __future__ import annotations

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from mobileherotool.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class BackupRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Persisted encrypted backup metadata and SHA-256 verification record."""

    __tablename__ = "backup_records"

    backup_code: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, index=True)
    device_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    device_model: Mapped[str] = mapped_column(String(120), nullable=False, default="Unknown")
    model_variant: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    category: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    archive_path: Mapped[str] = mapped_column(Text, nullable=False)
    is_encrypted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    metadata_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    is_sensitive_radio: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False, default="VERIFIED")

    restore_plans: Mapped[list[RestorePlanRecord]] = relationship(
        back_populates="backup",
        cascade="all, delete-orphan",
    )


class RestorePlanRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Persisted compatibility-checked restoration plan."""

    __tablename__ = "restore_plans"

    backup_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("backup_records.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    target_device_id: Mapped[str] = mapped_column(String(128), nullable=False)
    compatibility_decision: Mapped[str] = mapped_column(String(32), nullable=False)
    is_authorized_recovery: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    user_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    plan_steps_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    outcome: Mapped[str] = mapped_column(String(32), nullable=False, default="UNKNOWN")

    backup: Mapped[BackupRecord] = relationship(back_populates="restore_plans")
