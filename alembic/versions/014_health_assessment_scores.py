"""Create health_assessment_scores table for score history

Revision ID: 014
Revises: 013
Create Date: 2026-06-11
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "014"
down_revision = "013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "health_assessment_scores",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        # ON DELETE SET NULL — user_id nullified on account anonymization, score history retained
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("score_type", sa.String(50), nullable=False),
        sa.Column("score_value", sa.Integer, nullable=False),
        sa.Column(
            "recorded_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        # NULL if self-recorded; caregiver user_id if entered by caregiver
        sa.Column(
            "recorded_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id"),
            nullable=True,
        ),
        sa.Column("notes", sa.Text, nullable=True),
    )
    op.create_index(
        "ix_health_assessment_scores_user_score_recorded",
        "health_assessment_scores",
        ["user_id", "score_type", "recorded_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_health_assessment_scores_user_score_recorded", table_name="health_assessment_scores")
    op.drop_table("health_assessment_scores")
