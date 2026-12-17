"""Add Used Phone Seller Communication tables.

Revision ID: 0005_seller_communication_schema
Revises: 0004_enterprise_recovery_schema
Create Date: 2026-12-17 02:41:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0005_seller_communication_schema"
down_revision = "0004_enterprise_recovery_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "seller_contacts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("recovery_case_id", sa.String(length=36), nullable=True),
        sa.Column("seller_name", sa.String(length=120), nullable=False),
        sa.Column("phone_or_handle", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=120), nullable=False),
        sa.Column("purchase_source", sa.String(length=120), nullable=False),
        sa.Column("purchase_date", sa.String(length=32), nullable=False),
        sa.Column("case_notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_seller_contacts")),
    )
    op.create_index(
        op.f("ix_seller_contacts_recovery_case_id"),
        "seller_contacts",
        ["recovery_case_id"],
        unique=False,
    )

    op.create_table(
        "seller_payment_evidences",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("seller_contact_id", sa.String(length=36), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("encrypted_path", sa.Text(), nullable=False),
        sa.Column("is_encrypted", sa.Boolean(), nullable=False),
        sa.Column("sha256_hash", sa.String(length=64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["seller_contact_id"],
            ["seller_contacts.id"],
            name=op.f("fk_seller_payment_evidences_seller_contact_id_seller_contacts"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_seller_payment_evidences")),
    )
    op.create_index(
        op.f("ix_seller_payment_evidences_seller_contact_id"),
        "seller_payment_evidences",
        ["seller_contact_id"],
        unique=False,
    )

    op.create_table(
        "seller_communication_logs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("seller_contact_id", sa.String(length=36), nullable=False),
        sa.Column("template_type", sa.String(length=48), nullable=False),
        sa.Column("language", sa.String(length=8), nullable=False),
        sa.Column("message_body", sa.Text(), nullable=False),
        sa.Column("user_approved", sa.Boolean(), nullable=False),
        sa.Column("delivery_status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["seller_contact_id"],
            ["seller_contacts.id"],
            name=op.f("fk_seller_communication_logs_seller_contact_id_seller_contacts"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_seller_communication_logs")),
    )
    op.create_index(
        op.f("ix_seller_communication_logs_seller_contact_id"),
        "seller_communication_logs",
        ["seller_contact_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_seller_communication_logs_seller_contact_id"),
        table_name="seller_communication_logs",
    )
    op.drop_table("seller_communication_logs")
    op.drop_index(
        op.f("ix_seller_payment_evidences_seller_contact_id"),
        table_name="seller_payment_evidences",
    )
    op.drop_table("seller_payment_evidences")
    op.drop_index(
        op.f("ix_seller_contacts_recovery_case_id"),
        table_name="seller_contacts",
    )
    op.drop_table("seller_contacts")
