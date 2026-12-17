"""Add Android device catalog schema (11 entities).

Revision ID: 0002_device_catalog_schema
Revises: 0001_initial_schema
Create Date: 2026-12-17 02:15:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0002_device_catalog_schema"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "manufacturers",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("country", sa.String(length=64), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_manufacturers")),
        sa.UniqueConstraint("name", name=op.f("uq_manufacturers_name")),
        sa.UniqueConstraint("slug", name=op.f("uq_manufacturers_slug")),
    )
    op.create_index(op.f("ix_manufacturers_name"), "manufacturers", ["name"], unique=False)
    op.create_index(op.f("ix_manufacturers_slug"), "manufacturers", ["slug"], unique=False)

    op.create_table(
        "chipsets",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("vendor", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("model_code", sa.String(length=64), nullable=True),
        sa.Column("architecture", sa.String(length=32), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_chipsets")),
        sa.UniqueConstraint("name", name=op.f("uq_chipsets_name")),
    )
    op.create_index(op.f("ix_chipsets_vendor"), "chipsets", ["vendor"], unique=False)
    op.create_index(op.f("ix_chipsets_name"), "chipsets", ["name"], unique=False)
    op.create_index(op.f("ix_chipsets_model_code"), "chipsets", ["model_code"], unique=False)

    op.create_table(
        "android_versions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("version_name", sa.String(length=32), nullable=False),
        sa.Column("api_level", sa.Integer(), nullable=False),
        sa.Column("codename", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_android_versions")),
        sa.UniqueConstraint("api_level", name=op.f("uq_android_versions_api_level")),
        sa.UniqueConstraint("version_name", name=op.f("uq_android_versions_version_name")),
    )
    op.create_index(
        op.f("ix_android_versions_version_name"),
        "android_versions",
        ["version_name"],
        unique=False,
    )

    op.create_table(
        "connection_modes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("code", sa.String(length=48), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_connection_modes")),
        sa.UniqueConstraint("code", name=op.f("uq_connection_modes_code")),
    )
    op.create_index(op.f("ix_connection_modes_code"), "connection_modes", ["code"], unique=False)

    op.create_table(
        "supported_operations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("code", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("risk_level", sa.String(length=32), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_supported_operations")),
        sa.UniqueConstraint("code", name=op.f("uq_supported_operations_code")),
    )
    op.create_index(
        op.f("ix_supported_operations_code"),
        "supported_operations",
        ["code"],
        unique=False,
    )

    op.create_table(
        "device_models",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("manufacturer_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("codename", sa.String(length=80), nullable=True),
        sa.Column("release_year", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["manufacturer_id"],
            ["manufacturers.id"],
            name=op.f("fk_device_models_manufacturer_id_manufacturers"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_device_models")),
        sa.UniqueConstraint("manufacturer_id", "name", name="uq_device_models_mfr_name"),
    )
    op.create_index(
        op.f("ix_device_models_manufacturer_id"),
        "device_models",
        ["manufacturer_id"],
        unique=False,
    )
    op.create_index(op.f("ix_device_models_name"), "device_models", ["name"], unique=False)
    op.create_index(op.f("ix_device_models_codename"), "device_models", ["codename"], unique=False)

    op.create_table(
        "device_variants",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("device_model_id", sa.String(length=36), nullable=False),
        sa.Column("model_number", sa.String(length=80), nullable=False),
        sa.Column("region", sa.String(length=64), nullable=True),
        sa.Column("chipset_id", sa.String(length=36), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["chipset_id"],
            ["chipsets.id"],
            name=op.f("fk_device_variants_chipset_id_chipsets"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["device_model_id"],
            ["device_models.id"],
            name=op.f("fk_device_variants_device_model_id_device_models"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_device_variants")),
        sa.UniqueConstraint("model_number", name=op.f("uq_device_variants_model_number")),
    )
    op.create_index(
        op.f("ix_device_variants_device_model_id"),
        "device_variants",
        ["device_model_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_device_variants_model_number"),
        "device_variants",
        ["model_number"],
        unique=False,
    )
    op.create_index(
        op.f("ix_device_variants_chipset_id"),
        "device_variants",
        ["chipset_id"],
        unique=False,
    )

    op.create_table(
        "hardware_revisions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("device_variant_id", sa.String(length=36), nullable=False),
        sa.Column("revision_code", sa.String(length=64), nullable=False),
        sa.Column("board_id", sa.String(length=64), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["device_variant_id"],
            ["device_variants.id"],
            name=op.f("fk_hardware_revisions_device_variant_id_device_variants"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_hardware_revisions")),
        sa.UniqueConstraint(
            "device_variant_id",
            "revision_code",
            name="uq_hardware_revisions_variant_code",
        ),
    )
    op.create_index(
        op.f("ix_hardware_revisions_device_variant_id"),
        "hardware_revisions",
        ["device_variant_id"],
        unique=False,
    )

    op.create_table(
        "firmware_builds",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("device_variant_id", sa.String(length=36), nullable=False),
        sa.Column("android_version_id", sa.String(length=36), nullable=True),
        sa.Column("build_number", sa.String(length=120), nullable=False),
        sa.Column("security_patch", sa.String(length=32), nullable=True),
        sa.Column("region", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["android_version_id"],
            ["android_versions.id"],
            name=op.f("fk_firmware_builds_android_version_id_android_versions"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["device_variant_id"],
            ["device_variants.id"],
            name=op.f("fk_firmware_builds_device_variant_id_device_variants"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_firmware_builds")),
        sa.UniqueConstraint(
            "device_variant_id",
            "build_number",
            name="uq_firmware_builds_variant_build",
        ),
    )
    op.create_index(
        op.f("ix_firmware_builds_device_variant_id"),
        "firmware_builds",
        ["device_variant_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_firmware_builds_android_version_id"),
        "firmware_builds",
        ["android_version_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_firmware_builds_build_number"),
        "firmware_builds",
        ["build_number"],
        unique=False,
    )

    op.create_table(
        "device_compatibilities",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("device_variant_id", sa.String(length=36), nullable=False),
        sa.Column("supported_operation_id", sa.String(length=36), nullable=False),
        sa.Column("connection_mode_id", sa.String(length=36), nullable=False),
        sa.Column("compatibility_status", sa.String(length=32), nullable=False),
        sa.Column("validation_status", sa.String(length=32), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["connection_mode_id"],
            ["connection_modes.id"],
            name=op.f("fk_device_compatibilities_connection_mode_id_connection_modes"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["device_variant_id"],
            ["device_variants.id"],
            name=op.f("fk_device_compatibilities_device_variant_id_device_variants"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["supported_operation_id"],
            ["supported_operations.id"],
            name=op.f("fk_device_compatibilities_supported_operation_id_supported_operations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_device_compatibilities")),
        sa.UniqueConstraint(
            "device_variant_id",
            "supported_operation_id",
            "connection_mode_id",
            name="uq_device_compat_variant_op_mode",
        ),
    )
    op.create_index(
        op.f("ix_device_compatibilities_device_variant_id"),
        "device_compatibilities",
        ["device_variant_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_device_compatibilities_supported_operation_id"),
        "device_compatibilities",
        ["supported_operation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_device_compatibilities_connection_mode_id"),
        "device_compatibilities",
        ["connection_mode_id"],
        unique=False,
    )

    op.create_table(
        "compatibility_evidences",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("device_compatibility_id", sa.String(length=36), nullable=False),
        sa.Column("evidence_type", sa.String(length=64), nullable=False),
        sa.Column("source", sa.String(length=128), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("verified_by", sa.String(length=80), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["device_compatibility_id"],
            ["device_compatibilities.id"],
            name=op.f("fk_compatibility_evidences_device_compatibility_id_device_compatibilities"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_compatibility_evidences")),
    )
    op.create_index(
        op.f("ix_compatibility_evidences_device_compatibility_id"),
        "compatibility_evidences",
        ["device_compatibility_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_compatibility_evidences_device_compatibility_id"),
        table_name="compatibility_evidences",
    )
    op.drop_table("compatibility_evidences")
    op.drop_index(
        op.f("ix_device_compatibilities_connection_mode_id"),
        table_name="device_compatibilities",
    )
    op.drop_index(
        op.f("ix_device_compatibilities_supported_operation_id"),
        table_name="device_compatibilities",
    )
    op.drop_index(
        op.f("ix_device_compatibilities_device_variant_id"),
        table_name="device_compatibilities",
    )
    op.drop_table("device_compatibilities")
    op.drop_index(op.f("ix_firmware_builds_build_number"), table_name="firmware_builds")
    op.drop_index(op.f("ix_firmware_builds_android_version_id"), table_name="firmware_builds")
    op.drop_index(op.f("ix_firmware_builds_device_variant_id"), table_name="firmware_builds")
    op.drop_table("firmware_builds")
    op.drop_index(
        op.f("ix_hardware_revisions_device_variant_id"),
        table_name="hardware_revisions",
    )
    op.drop_table("hardware_revisions")
    op.drop_index(op.f("ix_device_variants_chipset_id"), table_name="device_variants")
    op.drop_index(op.f("ix_device_variants_model_number"), table_name="device_variants")
    op.drop_index(op.f("ix_device_variants_device_model_id"), table_name="device_variants")
    op.drop_table("device_variants")
    op.drop_index(op.f("ix_device_models_codename"), table_name="device_models")
    op.drop_index(op.f("ix_device_models_name"), table_name="device_models")
    op.drop_index(op.f("ix_device_models_manufacturer_id"), table_name="device_models")
    op.drop_table("device_models")
    op.drop_index(op.f("ix_supported_operations_code"), table_name="supported_operations")
    op.drop_table("supported_operations")
    op.drop_index(op.f("ix_connection_modes_code"), table_name="connection_modes")
    op.drop_table("connection_modes")
    op.drop_index(op.f("ix_android_versions_version_name"), table_name="android_versions")
    op.drop_table("android_versions")
    op.drop_index(op.f("ix_chipsets_model_code"), table_name="chipsets")
    op.drop_index(op.f("ix_chipsets_name"), table_name="chipsets")
    op.drop_index(op.f("ix_chipsets_vendor"), table_name="chipsets")
    op.drop_table("chipsets")
    op.drop_index(op.f("ix_manufacturers_slug"), table_name="manufacturers")
    op.drop_index(op.f("ix_manufacturers_name"), table_name="manufacturers")
    op.drop_table("manufacturers")
