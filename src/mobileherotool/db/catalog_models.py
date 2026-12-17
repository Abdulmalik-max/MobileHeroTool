"""SQLAlchemy ORM models for the MobileHeroTool Android device catalog."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from mobileherotool.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class Manufacturer(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Android device manufacturer (OEM)."""

    __tablename__ = "manufacturers"

    name: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)
    slug: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)
    country: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    models: Mapped[list[DeviceModel]] = relationship(
        back_populates="manufacturer",
        cascade="all, delete-orphan",
    )


class Chipset(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """SoC / Chipset specification."""

    __tablename__ = "chipsets"

    vendor: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    model_code: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    architecture: Mapped[str | None] = mapped_column(String(32), nullable=True)

    variants: Mapped[list[DeviceVariant]] = relationship(back_populates="chipset")


class AndroidVersion(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Android OS version reference."""

    __tablename__ = "android_versions"

    version_name: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, index=True)
    api_level: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    codename: Mapped[str | None] = mapped_column(String(64), nullable=True)

    firmware_builds: Mapped[list[FirmwareBuild]] = relationship(back_populates="android_version")


class DeviceModel(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Marketing device model belonging to a manufacturer."""

    __tablename__ = "device_models"
    __table_args__ = (
        UniqueConstraint("manufacturer_id", "name", name="uq_device_models_mfr_name"),
    )

    manufacturer_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("manufacturers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    codename: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    release_year: Mapped[int | None] = mapped_column(Integer, nullable=True)

    manufacturer: Mapped[Manufacturer] = relationship(back_populates="models")
    variants: Mapped[list[DeviceVariant]] = relationship(
        back_populates="device_model",
        cascade="all, delete-orphan",
    )


class DeviceVariant(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Specific regional or carrier hardware variant identified by exact model number."""

    __tablename__ = "device_variants"

    device_model_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("device_models.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    model_number: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)
    region: Mapped[str | None] = mapped_column(String(64), nullable=True)
    chipset_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("chipsets.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    device_model: Mapped[DeviceModel] = relationship(back_populates="variants")
    chipset: Mapped[Chipset | None] = relationship(back_populates="variants")
    hardware_revisions: Mapped[list[HardwareRevision]] = relationship(
        back_populates="device_variant",
        cascade="all, delete-orphan",
    )
    firmware_builds: Mapped[list[FirmwareBuild]] = relationship(
        back_populates="device_variant",
        cascade="all, delete-orphan",
    )
    compatibilities: Mapped[list[DeviceCompatibility]] = relationship(
        back_populates="device_variant",
        cascade="all, delete-orphan",
    )


class HardwareRevision(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Hardware board revision for a device variant."""

    __tablename__ = "hardware_revisions"
    __table_args__ = (
        UniqueConstraint(
            "device_variant_id",
            "revision_code",
            name="uq_hardware_revisions_variant_code",
        ),
    )

    device_variant_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("device_variants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    revision_code: Mapped[str] = mapped_column(String(64), nullable=False)
    board_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    device_variant: Mapped[DeviceVariant] = relationship(back_populates="hardware_revisions")


class FirmwareBuild(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Known firmware build associated with a device variant and Android version."""

    __tablename__ = "firmware_builds"
    __table_args__ = (
        UniqueConstraint(
            "device_variant_id",
            "build_number",
            name="uq_firmware_builds_variant_build",
        ),
    )

    device_variant_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("device_variants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    android_version_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("android_versions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    build_number: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    security_patch: Mapped[str | None] = mapped_column(String(32), nullable=True)
    region: Mapped[str | None] = mapped_column(String(64), nullable=True)

    device_variant: Mapped[DeviceVariant] = relationship(back_populates="firmware_builds")
    android_version: Mapped[AndroidVersion | None] = relationship(back_populates="firmware_builds")


class ConnectionMode(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Device connection/transport mode (ADB, Fastboot, Download, EDL, etc.)."""

    __tablename__ = "connection_modes"

    code: Mapped[str] = mapped_column(String(48), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class SupportedOperation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Catalog of authorized diagnostic or servicing operations."""

    __tablename__ = "supported_operations"

    code: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    risk_level: Mapped[str] = mapped_column(String(32), nullable=False, default="READ_ONLY")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class DeviceCompatibility(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Compatibility mapping between a device variant, operation, and connection mode."""

    __tablename__ = "device_compatibilities"
    __table_args__ = (
        UniqueConstraint(
            "device_variant_id",
            "supported_operation_id",
            "connection_mode_id",
            name="uq_device_compat_variant_op_mode",
        ),
    )

    device_variant_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("device_variants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    supported_operation_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("supported_operations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    connection_mode_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("connection_modes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    compatibility_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="UNKNOWN",
    )
    validation_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="UNVERIFIED",
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    device_variant: Mapped[DeviceVariant] = relationship(back_populates="compatibilities")
    supported_operation: Mapped[SupportedOperation] = relationship()
    connection_mode: Mapped[ConnectionMode] = relationship()
    evidences: Mapped[list[CompatibilityEvidence]] = relationship(
        back_populates="device_compatibility",
        cascade="all, delete-orphan",
    )


class CompatibilityEvidence(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Evidence backing a DeviceCompatibility record."""

    __tablename__ = "compatibility_evidences"

    device_compatibility_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("device_compatibilities.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    evidence_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source: Mapped[str] = mapped_column(String(128), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    verified_by: Mapped[str] = mapped_column(String(80), nullable=False, default="system")
    verified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    device_compatibility: Mapped[DeviceCompatibility] = relationship(back_populates="evidences")
