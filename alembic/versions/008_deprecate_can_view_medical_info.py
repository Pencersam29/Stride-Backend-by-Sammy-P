"""Deprecate can_view_medical_info — access is now role-based, not permission-flagged

Revision ID: 008
Revises: 007
Create Date: 2026-06-06
"""
from alembic import op

revision = "008"
down_revision = "007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("assignments", "can_view_medical_info")


def downgrade() -> None:
    import sqlalchemy as sa
    op.add_column(
        "assignments",
        sa.Column("can_view_medical_info", sa.Boolean, nullable=False, server_default="false"),
    )
