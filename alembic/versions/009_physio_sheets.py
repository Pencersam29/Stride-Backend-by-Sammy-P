"""Add physio_sheets table for caregiver-uploaded physio sheet images.

Revision ID: 009
Revises: 008
Create Date: 2026-06-09
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "009"
down_revision = "008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "physio_sheets",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("content_type", sa.String(64), nullable=False),
        sa.Column("storage_key", sa.String(512), nullable=False),
        sa.Column("size_bytes", sa.String(32), nullable=False),
        sa.Column("summary", sa.Text, nullable=True),
        sa.Column("recommendations_json", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("analyzed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_physio_sheets_user_id", "physio_sheets", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_physio_sheets_user_id", "physio_sheets")
    op.drop_table("physio_sheets")
