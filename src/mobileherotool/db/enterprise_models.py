"""SQLAlchemy ORM models for the Enterprise Device Recovery module."""

from __future__ import annotations

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from mobileherotool.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class EnterpriseOrganizationRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Organization owning managed Android devices."""

    __tablename__ = "enterprise_organizations"

    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True, index=True)
    domain: Mapped[str] = mapped_column(String(120), nullable=False)
    emm_provider: Mapped[str] = mapped_column(String(64), nullable=False, default="AndroidManagementAPI")
    policy_documentation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    contact_email: Mapped[str] = mapped_column(String(120), nullable=False, default="")

    admins: Mapped[list[EnterpriseAdminRecord]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
    )
    devices: Mapped[list[EnterpriseDeviceRecord]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
    )


class EnterpriseAdminRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Authorized administrator contact and permission record."""

    __tablename__ = "enterprise_admins"

    organization_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("enterprise_organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(64), nullable=False, default="IT_ADMIN")
    permissions_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    organization: Mapped[EnterpriseOrganizationRecord] = relationship(back_populates="admins")


class EnterpriseDeviceRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Corporate-owned Android device ownership and enrollment record."""

    __tablename__ = "enterprise_devices"

    organization_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("enterprise_organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    asset_tag: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    serial_or_imei_masked: Mapped[str] = mapped_column(String(64), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    enrollment_status: Mapped[str] = mapped_column(String(32), nullable=False, default="ENROLLED")
    current_assignee: Mapped[str] = mapped_column(String(120), nullable=False, default="")

    organization: Mapped[EnterpriseOrganizationRecord] = relationship(back_populates="devices")
    enrollment_events: Mapped[list[EnterpriseEnrollmentEventRecord]] = relationship(
        back_populates="device",
        cascade="all, delete-orphan",
    )
    reassignments: Mapped[list[EnterpriseReassignmentRecord]] = relationship(
        back_populates="device",
        cascade="all, delete-orphan",
    )


class EnterpriseEnrollmentEventRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Historical EMM enrollment/release event for an enterprise device."""

    __tablename__ = "enterprise_enrollment_events"

    enterprise_device_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("enterprise_devices.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    emm_reference: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    details: Mapped[str] = mapped_column(Text, nullable=False, default="")

    device: Mapped[EnterpriseDeviceRecord] = relationship(back_populates="enrollment_events")


class EnterpriseReassignmentRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Device reassignment history approved by a verified administrator."""

    __tablename__ = "enterprise_reassignments"

    enterprise_device_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("enterprise_devices.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    previous_assignee: Mapped[str] = mapped_column(String(120), nullable=False)
    new_assignee: Mapped[str] = mapped_column(String(120), nullable=False)
    approved_by_admin_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("enterprise_admins.id", ondelete="SET NULL"),
        nullable=True,
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")

    device: Mapped[EnterpriseDeviceRecord] = relationship(back_populates="reassignments")


class EnterpriseSupportCaseRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Enterprise support case for authorized administrative recovery workflows."""

    __tablename__ = "enterprise_support_cases"

    case_code: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, index=True)
    organization_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("enterprise_organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    enterprise_device_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("enterprise_devices.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    admin_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("enterprise_admins.id", ondelete="SET NULL"),
        nullable=True,
    )
    workflow_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="OPEN")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
