"""Replace age_confirmed flag with date_of_birth + minimum-age CHECK constraint

Revision ID: 012
Revises: 011
Create Date: 2026-06-11
"""
from alembic import op
import sqlalchemy as sa

revision = "012"
down_revision = "011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add nullable first — safe for both empty and populated tables
    op.add_column("users", sa.Column("date_of_birth", sa.Date, nullable=True))
    # Backfill any existing rows with a placeholder so we can enforce NOT NULL
    op.execute("UPDATE users SET date_of_birth = '1950-01-01' WHERE date_of_birth IS NULL")
    op.alter_column("users", "date_of_birth", nullable=False)
    op.create_check_constraint(
        "users_minimum_age",
        "users",
        "EXTRACT(YEAR FROM AGE(date_of_birth)) >= 16",
    )
    op.drop_column("users", "age_confirmed")


def downgrade() -> None:
    op.drop_constraint("users_minimum_age", "users", type_="check")
    op.drop_column("users", "date_of_birth")
    op.add_column(
        "users",
        sa.Column("age_confirmed", sa.Boolean, nullable=False, server_default="false"),
    )
