"""SQLAlchemy ORM models for the Used Device Recovery Center."""

from __future__ import annotations

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from mobileherotool.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class RecoveryCaseRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Persisted recovery case for a second-hand Android device."""

    __tablename__ = "recovery_cases"

    case_code: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, index=True)
    manufacturer: Mapped[str] = mapped_column(String(80), nullable=False, default="Unknown")
    model: Mapped[str] = mapped_column(String(120), nullable=False, default="Unknown")
    model_code: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    android_version: Mapped[str] = mapped_column(String(32), nullable=False, default="")

    purchase_date: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    purchase_platform: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    seller_contact_status: Mapped[str] = mapped_column(
        String(64), nullable=False, default="NOT_CONTACTED"
    )
    seller_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")

    lock_type: Mapped[str] = mapped_column(String(32), nullable=False, default="UNKNOWN")
    lock_screen_message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    evidence_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    recovery_status: Mapped[str] = mapped_column(String(32), nullable=False, default="OPEN")
    progress_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    final_outcome: Mapped[str] = mapped_column(String(64), nullable=False, default="PENDING")

    documents: Mapped[list[RecoveryDocumentRecord]] = relationship(
        back_populates="recovery_case",
        cascade="all, delete-orphan",
    )
    events: Mapped[list[RecoveryCaseEventRecord]] = relationship(
        back_populates="recovery_case",
        cascade="all, delete-orphan",
    )


class RecoveryDocumentRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Encrypted purchase or ownership supporting document attached to a case."""

    __tablename__ = "recovery_documents"

    recovery_case_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("recovery_cases.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    document_type: Mapped[str] = mapped_column(String(48), nullable=False, default="receipt")
    encrypted_path: Mapped[str] = mapped_column(Text, nullable=False)
    is_encrypted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    recovery_case: Mapped[RecoveryCaseRecord] = relationship(back_populates="documents")


class RecoveryCaseEventRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Chronological audit/history entry for a recovery case."""

    __tablename__ = "recovery_case_events"

    recovery_case_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("recovery_cases.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    actor: Mapped[str] = mapped_column(String(64), nullable=False, default="user")
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    status_snapshot: Mapped[str] = mapped_column(String(32), nullable=False)

    recovery_case: Mapped[RecoveryCaseRecord] = relationship(back_populates="events")
