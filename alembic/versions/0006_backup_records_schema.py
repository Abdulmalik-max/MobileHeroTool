"""Add Backup and Restore tables.

Revision ID: 0006_backup_records_schema
Revises: 0005_seller_communication_schema
Create Date: 2026-12-17 02:58:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0006_backup_records_schema"
down_revision = "0005_seller_communication_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "backup_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("backup_code", sa.String(length=32), nullable=False),
        sa.Column("device_id", sa.String(length=128), nullable=False),
        sa.Column("device_model", sa.String(length=120), nullable=False),
        sa.Column("model_variant", sa.String(length=80), nullable=False),
        sa.Column("category", sa.String(length=48), nullable=False),
        sa.Column("archive_path", sa.Text(), nullable=False),
        sa.Column("is_encrypted", sa.Boolean(), nullable=False),
        sa.Column("sha256_hash", sa.String(length=64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("metadata_json", sa.Text(), nullable=False),
        sa.Column("is_sensitive_radio", sa.Boolean(), nullable=False),
        sa.Column("outcome", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_backup_records")),
        sa.UniqueConstraint("backup_code", name=op.f("uq_backup_records_backup_code")),
    )
    op.create_index(
        op.f("ix_backup_records_backup_code"),
        "backup_records",
        ["backup_code"],
        unique=False,
    )
    op.create_index(
        op.f("ix_backup_records_device_id"),
        "backup_records",
        ["device_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_backup_records_category"),
        "backup_records",
        ["category"],
        unique=False,
    )

    op.create_table(
        "restore_plans",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("backup_id", sa.String(length=36), nullable=False),
        sa.Column("target_device_id", sa.String(length=128), nullable=False),
        sa.Column("compatibility_decision", sa.String(length=32), nullable=False),
        sa.Column("is_authorized_recovery", sa.Boolean(), nullable=False),
        sa.Column("user_confirmed", sa.Boolean(), nullable=False),
        sa.Column("plan_steps_json", sa.Text(), nullable=False),
        sa.Column("outcome", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["backup_id"],
            ["backup_records.id"],
            name=op.f("fk_restore_plans_backup_id_backup_records"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_restore_plans")),
    )
    op.create_index(
        op.f("ix_restore_plans_backup_id"),
        "restore_plans",
        ["backup_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_restore_plans_backup_id"), table_name="restore_plans")
    op.drop_table("restore_plans")
    op.drop_index(op.f("ix_backup_records_category"), table_name="backup_records")
    op.drop_index(op.f("ix_backup_records_device_id"), table_name="backup_records")
    op.drop_index(op.f("ix_backup_records_backup_code"), table_name="backup_records")
    op.drop_table("backup_records")
