"""Add Enterprise Device Recovery tables.

Revision ID: 0004_enterprise_recovery_schema
Revises: 0003_recovery_cases_schema
Create Date: 2026-12-17 02:38:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0004_enterprise_recovery_schema"
down_revision = "0003_recovery_cases_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "enterprise_organizations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("domain", sa.String(length=120), nullable=False),
        sa.Column("emm_provider", sa.String(length=64), nullable=False),
        sa.Column("policy_documentation", sa.Text(), nullable=False),
        sa.Column("contact_email", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_enterprise_organizations")),
        sa.UniqueConstraint("name", name=op.f("uq_enterprise_organizations_name")),
    )
    op.create_index(
        op.f("ix_enterprise_organizations_name"),
        "enterprise_organizations",
        ["name"],
        unique=False,
    )

    op.create_table(
        "enterprise_admins",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=120), nullable=False),
        sa.Column("role", sa.String(length=64), nullable=False),
        sa.Column("permissions_json", sa.Text(), nullable=False),
        sa.Column("is_verified", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["enterprise_organizations.id"],
            name=op.f("fk_enterprise_admins_organization_id_enterprise_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_enterprise_admins")),
    )
    op.create_index(
        op.f("ix_enterprise_admins_organization_id"),
        "enterprise_admins",
        ["organization_id"],
        unique=False,
    )
    op.create_index(op.f("ix_enterprise_admins_email"), "enterprise_admins", ["email"], unique=False)

    op.create_table(
        "enterprise_devices",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("asset_tag", sa.String(length=64), nullable=False),
        sa.Column("serial_or_imei_masked", sa.String(length=64), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column("enrollment_status", sa.String(length=32), nullable=False),
        sa.Column("current_assignee", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["enterprise_organizations.id"],
            name=op.f("fk_enterprise_devices_organization_id_enterprise_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_enterprise_devices")),
        sa.UniqueConstraint("asset_tag", name=op.f("uq_enterprise_devices_asset_tag")),
    )
    op.create_index(
        op.f("ix_enterprise_devices_organization_id"),
        "enterprise_devices",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_enterprise_devices_asset_tag"),
        "enterprise_devices",
        ["asset_tag"],
        unique=False,
    )

    op.create_table(
        "enterprise_enrollment_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("enterprise_device_id", sa.String(length=36), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("emm_reference", sa.String(length=128), nullable=False),
        sa.Column("details", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["enterprise_device_id"],
            ["enterprise_devices.id"],
            name=op.f("fk_enterprise_enrollment_events_enterprise_device_id_enterprise_devices"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_enterprise_enrollment_events")),
    )
    op.create_index(
        op.f("ix_enterprise_enrollment_events_enterprise_device_id"),
        "enterprise_enrollment_events",
        ["enterprise_device_id"],
        unique=False,
    )

    op.create_table(
        "enterprise_reassignments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("enterprise_device_id", sa.String(length=36), nullable=False),
        sa.Column("previous_assignee", sa.String(length=120), nullable=False),
        sa.Column("new_assignee", sa.String(length=120), nullable=False),
        sa.Column("approved_by_admin_id", sa.String(length=36), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["approved_by_admin_id"],
            ["enterprise_admins.id"],
            name=op.f("fk_enterprise_reassignments_approved_by_admin_id_enterprise_admins"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["enterprise_device_id"],
            ["enterprise_devices.id"],
            name=op.f("fk_enterprise_reassignments_enterprise_device_id_enterprise_devices"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_enterprise_reassignments")),
    )
    op.create_index(
        op.f("ix_enterprise_reassignments_enterprise_device_id"),
        "enterprise_reassignments",
        ["enterprise_device_id"],
        unique=False,
    )

    op.create_table(
        "enterprise_support_cases",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("case_code", sa.String(length=32), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("enterprise_device_id", sa.String(length=36), nullable=False),
        sa.Column("admin_id", sa.String(length=36), nullable=True),
        sa.Column("workflow_type", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["admin_id"],
            ["enterprise_admins.id"],
            name=op.f("fk_enterprise_support_cases_admin_id_enterprise_admins"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["enterprise_device_id"],
            ["enterprise_devices.id"],
            name=op.f("fk_enterprise_support_cases_enterprise_device_id_enterprise_devices"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["enterprise_organizations.id"],
            name=op.f("fk_enterprise_support_cases_organization_id_enterprise_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_enterprise_support_cases")),
        sa.UniqueConstraint("case_code", name=op.f("uq_enterprise_support_cases_case_code")),
    )
    op.create_index(
        op.f("ix_enterprise_support_cases_case_code"),
        "enterprise_support_cases",
        ["case_code"],
        unique=False,
    )
    op.create_index(
        op.f("ix_enterprise_support_cases_organization_id"),
        "enterprise_support_cases",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_enterprise_support_cases_enterprise_device_id"),
        "enterprise_support_cases",
        ["enterprise_device_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_enterprise_support_cases_enterprise_device_id"),
        table_name="enterprise_support_cases",
    )
    op.drop_index(
        op.f("ix_enterprise_support_cases_organization_id"),
        table_name="enterprise_support_cases",
    )
    op.drop_index(
        op.f("ix_enterprise_support_cases_case_code"),
        table_name="enterprise_support_cases",
    )
    op.drop_table("enterprise_support_cases")
    op.drop_index(
        op.f("ix_enterprise_reassignments_enterprise_device_id"),
        table_name="enterprise_reassignments",
    )
    op.drop_table("enterprise_reassignments")
    op.drop_index(
        op.f("ix_enterprise_enrollment_events_enterprise_device_id"),
        table_name="enterprise_enrollment_events",
    )
    op.drop_table("enterprise_enrollment_events")
    op.drop_index(op.f("ix_enterprise_devices_asset_tag"), table_name="enterprise_devices")
    op.drop_index(op.f("ix_enterprise_devices_organization_id"), table_name="enterprise_devices")
    op.drop_table("enterprise_devices")
    op.drop_index(op.f("ix_enterprise_admins_email"), table_name="enterprise_admins")
    op.drop_index(op.f("ix_enterprise_admins_organization_id"), table_name="enterprise_admins")
    op.drop_table("enterprise_admins")
    op.drop_index(
        op.f("ix_enterprise_organizations_name"),
        table_name="enterprise_organizations",
    )
    op.drop_table("enterprise_organizations")
