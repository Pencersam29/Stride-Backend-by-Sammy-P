"""Create stride_events table for immutable event history

Revision ID: 015
Revises: 014
Create Date: 2026-06-11
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "015"
down_revision = "014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "stride_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        # ON DELETE SET NULL — user_id nullified on account anonymization, event history retained
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "stride_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("strides.id", ondelete="SET NULL"),
            nullable=True,
        ),
        # exercise_id: internal only, never exposed to family portal
        sa.Column(
            "exercise_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("exercises.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("event_type", sa.String(50), nullable=False),
        # Immutable name shown to user at completion time — never recomputed on read
        sa.Column("personalized_name", sa.String(255), nullable=True),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_stride_events_user_occurred", "stride_events", ["user_id", "occurred_at"])


def downgrade() -> None:
    op.drop_index("ix_stride_events_user_occurred", table_name="stride_events")
    op.drop_table("stride_events")
