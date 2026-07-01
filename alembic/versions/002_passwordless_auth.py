"""Passwordless auth — add phone, OTP fields; drop password/email-verification columns

Revision ID: 002
Revises: 001
Create Date: 2026-05-22
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Make email nullable (phone can now be the sole identifier)
    op.alter_column("users", "email", nullable=True)

    # Add phone identifier
    op.add_column("users", sa.Column("phone", sa.String(50), nullable=True))
    op.create_unique_constraint("uq_users_phone", "users", ["phone"])
    op.create_index("ix_users_phone", "users", ["phone"])

    # Add OTP fields for new-device sign-in
    op.add_column("users", sa.Column("otp_hash", sa.String(255), nullable=True))
    op.add_column("users", sa.Column("otp_expires_at", sa.DateTime(timezone=True), nullable=True))

    # Enforce: every user must have at least one identifier
    op.create_check_constraint(
        "ck_users_identifier",
        "users",
        "email IS NOT NULL OR phone IS NOT NULL",
    )

    # Drop password and email-verification columns (no longer used for regular users)
    op.drop_column("users", "password_hash")
    op.drop_column("users", "email_verified")
    op.drop_column("users", "email_verification_token")
    op.drop_column("users", "password_reset_token")
    op.drop_column("users", "password_reset_expires")


def downgrade() -> None:
    op.add_column("users", sa.Column("password_reset_expires", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("password_reset_token", sa.String(255), nullable=True))
    op.add_column("users", sa.Column("email_verification_token", sa.String(255), nullable=True))
    op.add_column("users", sa.Column("email_verified", sa.Boolean(), nullable=False, server_default="false"))
    op.add_column("users", sa.Column("password_hash", sa.String(255), nullable=True))

    op.drop_constraint("ck_users_identifier", "users", type_="check")
    op.drop_index("ix_users_phone", table_name="users")
    op.drop_constraint("uq_users_phone", "users", type_="unique")
    op.drop_column("users", "otp_expires_at")
    op.drop_column("users", "otp_hash")
    op.drop_column("users", "phone")

    op.alter_column("users", "email", nullable=False)
