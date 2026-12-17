"""SQLAlchemy ORM models for the Used Phone Seller Communication module."""

from __future__ import annotations

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from mobileherotool.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class SellerContactRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Seller contact and purchase record for a second-hand device."""

    __tablename__ = "seller_contacts"

    recovery_case_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    seller_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone_or_handle: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    email: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    purchase_source: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    purchase_date: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    case_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")

    payment_evidences: Mapped[list[SellerPaymentEvidenceRecord]] = relationship(
        back_populates="seller_contact",
        cascade="all, delete-orphan",
    )
    communications: Mapped[list[SellerCommunicationLogRecord]] = relationship(
        back_populates="seller_contact",
        cascade="all, delete-orphan",
    )


class SellerPaymentEvidenceRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Encrypted payment or purchase proof attached to a seller record."""

    __tablename__ = "seller_payment_evidences"

    seller_contact_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("seller_contacts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    encrypted_path: Mapped[str] = mapped_column(Text, nullable=False)
    is_encrypted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")

    seller_contact: Mapped[SellerContactRecord] = relationship(
        back_populates="payment_evidences"
    )


class SellerCommunicationLogRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Contact history and user-approval tracking for seller communications."""

    __tablename__ = "seller_communication_logs"

    seller_contact_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("seller_contacts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    template_type: Mapped[str] = mapped_column(String(48), nullable=False)
    language: Mapped[str] = mapped_column(String(8), nullable=False, default="en")
    message_body: Mapped[str] = mapped_column(Text, nullable=False)
    user_approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    delivery_status: Mapped[str] = mapped_column(String(32), nullable=False, default="DRAFT")

    seller_contact: Mapped[SellerContactRecord] = relationship(
        back_populates="communications"
    )
