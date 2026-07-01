"""Change user_id FKs on quiz_results, user_progress, and strides to ON DELETE SET NULL
   so that account anonymization retains wellness/session data with user_id nullified.

Revision ID: 017
Revises: 016
Create Date: 2026-06-11
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "017"
down_revision = "016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── quiz_results ──────────────────────────────────────────────────────────
    # Was: NOT NULL + ON DELETE CASCADE  →  nullable + ON DELETE SET NULL
    op.drop_constraint("quiz_results_user_id_fkey", "quiz_results", type_="foreignkey")
    op.alter_column("quiz_results", "user_id", nullable=True)
    op.create_foreign_key(
        "quiz_results_user_id_fkey", "quiz_results", "users",
        ["user_id"], ["id"], ondelete="SET NULL",
    )

    # ── user_progress ─────────────────────────────────────────────────────────
    # Was: NOT NULL (no explicit ondelete)  →  nullable + ON DELETE SET NULL
    op.drop_constraint("user_progress_user_id_fkey", "user_progress", type_="foreignkey")
    op.alter_column("user_progress", "user_id", nullable=True)
    op.create_foreign_key(
        "user_progress_user_id_fkey", "user_progress", "users",
        ["user_id"], ["id"], ondelete="SET NULL",
    )

    # ── strides ───────────────────────────────────────────────────────────────
    # Was: NOT NULL (no explicit ondelete)  →  nullable + ON DELETE SET NULL
    op.drop_constraint("strides_user_id_fkey", "strides", type_="foreignkey")
    op.alter_column("strides", "user_id", nullable=True)
    op.create_foreign_key(
        "strides_user_id_fkey", "strides", "users",
        ["user_id"], ["id"], ondelete="SET NULL",
    )


def downgrade() -> None:
    # Reverse: re-add NOT NULL + ON DELETE CASCADE (quiz_results) / no action (others)
    # Note: downgrade will fail if any rows have NULL user_id

    op.drop_constraint("strides_user_id_fkey", "strides", type_="foreignkey")
    op.alter_column("strides", "user_id", nullable=False)
    op.create_foreign_key("strides_user_id_fkey", "strides", "users", ["user_id"], ["id"])

    op.drop_constraint("user_progress_user_id_fkey", "user_progress", type_="foreignkey")
    op.alter_column("user_progress", "user_id", nullable=False)
    op.create_foreign_key("user_progress_user_id_fkey", "user_progress", "users", ["user_id"], ["id"])

    op.drop_constraint("quiz_results_user_id_fkey", "quiz_results", type_="foreignkey")
    op.alter_column("quiz_results", "user_id", nullable=False)
    op.create_foreign_key(
        "quiz_results_user_id_fkey", "quiz_results", "users",
        ["user_id"], ["id"], ondelete="CASCADE",
    )
