"""Drop can_modify_exercises and can_schedule_sessions from assignments
   — caregiver access is now determined solely by active assignment existence

Revision ID: 016
Revises: 015
Create Date: 2026-06-11
"""
from alembic import op
import sqlalchemy as sa

revision = "016"
down_revision = "015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("assignments", "can_modify_exercises")
    op.drop_column("assignments", "can_schedule_sessions")


def downgrade() -> None:
    op.add_column("assignments", sa.Column("can_modify_exercises", sa.Boolean, nullable=False, server_default="false"))
    op.add_column("assignments", sa.Column("can_schedule_sessions", sa.Boolean, nullable=False, server_default="false"))
