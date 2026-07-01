"""Add OTP fields to admins table for MFA.

Revision ID: 010
Revises: 009
Create Date: 2026-06-10
"""
import sqlalchemy as sa
from alembic import op

revision = "010"
down_revision = "009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("admins", sa.Column("otp_hash", sa.String(64), nullable=True))
    op.add_column("admins", sa.Column("otp_expires_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("admins", "otp_expires_at")
    op.drop_column("admins", "otp_hash")
