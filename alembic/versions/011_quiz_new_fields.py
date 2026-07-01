"""Add new quiz fields: exercise_position, what_i_love, why_new_strides, something_specific, daily_habit

Revision ID: 011
Revises: 010
Create Date: 2026-06-11
"""
from alembic import op
import sqlalchemy as sa

revision = "011"
down_revision = "010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("quiz_results", sa.Column("exercise_position", sa.String(50), nullable=True))
    op.add_column("quiz_results", sa.Column("what_i_love", sa.Text, nullable=True))
    op.add_column("quiz_results", sa.Column("why_new_strides", sa.Text, nullable=True))
    op.add_column("quiz_results", sa.Column("something_specific", sa.Text, nullable=True))
    op.add_column("quiz_results", sa.Column("daily_habit", sa.Text, nullable=True))


def downgrade() -> None:
    op.drop_column("quiz_results", "daily_habit")
    op.drop_column("quiz_results", "something_specific")
    op.drop_column("quiz_results", "why_new_strides")
    op.drop_column("quiz_results", "what_i_love")
    op.drop_column("quiz_results", "exercise_position")
