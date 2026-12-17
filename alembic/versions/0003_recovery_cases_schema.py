"""Add Used Device Recovery Center tables.

Revision ID: 0003_recovery_cases_schema
Revises: 0002_device_catalog_schema
Create Date: 2026-12-17 02:25:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0003_recovery_cases_schema"
down_revision = "0002_device_catalog_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "recovery_cases",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("case_code", sa.String(length=32), nullable=False),
        sa.Column("manufacturer", sa.String(length=80), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column("model_code", sa.String(length=80), nullable=False),
        sa.Column("android_version", sa.String(length=32), nullable=False),
        sa.Column("purchase_date", sa.String(length=32), nullable=False),
        sa.Column("purchase_platform", sa.String(length=80), nullable=False),
        sa.Column("seller_contact_status", sa.String(length=64), nullable=False),
        sa.Column("seller_notes", sa.Text(), nullable=False),
        sa.Column("lock_type", sa.String(length=32), nullable=False),
        sa.Column("lock_screen_message", sa.Text(), nullable=False),
        sa.Column("evidence_summary", sa.Text(), nullable=False),
        sa.Column("recovery_status", sa.String(length=32), nullable=False),
        sa.Column("progress_percent", sa.Integer(), nullable=False),
        sa.Column("final_outcome", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recovery_cases")),
        sa.UniqueConstraint("case_code", name=op.f("uq_recovery_cases_case_code")),
    )
    op.create_index(
        op.f("ix_recovery_cases_case_code"),
        "recovery_cases",
        ["case_code"],
        unique=False,
    )

    op.create_table(
        "recovery_documents",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("recovery_case_id", sa.String(length=36), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("document_type", sa.String(length=48), nullable=False),
        sa.Column("encrypted_path", sa.Text(), nullable=False),
        sa.Column("is_encrypted", sa.Boolean(), nullable=False),
        sa.Column("sha256_hash", sa.String(length=64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["recovery_case_id"],
            ["recovery_cases.id"],
            name=op.f("fk_recovery_documents_recovery_case_id_recovery_cases"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recovery_documents")),
    )
    op.create_index(
        op.f("ix_recovery_documents_recovery_case_id"),
        "recovery_documents",
        ["recovery_case_id"],
        unique=False,
    )

    op.create_table(
        "recovery_case_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("recovery_case_id", sa.String(length=36), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("actor", sa.String(length=64), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("status_snapshot", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["recovery_case_id"],
            ["recovery_cases.id"],
            name=op.f("fk_recovery_case_events_recovery_case_id_recovery_cases"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recovery_case_events")),
    )
    op.create_index(
        op.f("ix_recovery_case_events_recovery_case_id"),
        "recovery_case_events",
        ["recovery_case_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_recovery_case_events_recovery_case_id"),
        table_name="recovery_case_events",
    )
    op.drop_table("recovery_case_events")
    op.drop_index(
        op.f("ix_recovery_documents_recovery_case_id"),
        table_name="recovery_documents",
    )
    op.drop_table("recovery_documents")
    op.drop_index(op.f("ix_recovery_cases_case_code"), table_name="recovery_cases")
    op.drop_table("recovery_cases")
