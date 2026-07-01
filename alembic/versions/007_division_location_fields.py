"""Add location fields and seat tracking to divisions table

Revision ID: 007
Revises: 006
Create Date: 2026-06-04
"""
from alembic import op
import sqlalchemy as sa

revision = "007"
down_revision = "006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("divisions", sa.Column("address_line1", sa.String(500), nullable=True))
    op.add_column("divisions", sa.Column("city", sa.String(255), nullable=True))
    op.add_column("divisions", sa.Column("province", sa.String(100), nullable=True))
    op.add_column("divisions", sa.Column("postal_code", sa.String(20), nullable=True))
    op.add_column("divisions", sa.Column("billing_contact_email", sa.String(255), nullable=True))
    op.add_column("divisions", sa.Column("total_seats", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("divisions", sa.Column("used_seats", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    op.drop_column("divisions", "used_seats")
    op.drop_column("divisions", "total_seats")
    op.drop_column("divisions", "billing_contact_email")
    op.drop_column("divisions", "postal_code")
    op.drop_column("divisions", "province")
    op.drop_column("divisions", "city")
    op.drop_column("divisions", "address_line1")
