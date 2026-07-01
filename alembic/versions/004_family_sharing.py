"""Family progress sharing — connections and invite_links tables

Revision ID: 004
Revises: 003
Create Date: 2026-06-03
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "004"
down_revision = "003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "connections",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("sharer_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("follower_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.Enum("pending", "active", "revoked", name="connection_status"), nullable=False, server_default="pending"),
        sa.Column("notification_frequency", sa.Enum("every_activity", "weekly", "milestones_only", "off", name="notification_frequency_type"), nullable=False, server_default="weekly"),
        sa.Column("invited_by", sa.Enum("sharer", "follower", name="connection_invited_by"), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("sharer_user_id", "follower_user_id", name="uq_connection"),
    )
    op.create_index("ix_connections_sharer_user_id", "connections", ["sharer_user_id"])
    op.create_index("ix_connections_follower_user_id", "connections", ["follower_user_id"])

    op.create_table(
        "invite_links",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("token", sa.String(64), nullable=False, unique=True),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("linked_to_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("link_type", sa.Enum("sharer_to_follower", "follower_to_sharer", name="invite_link_type"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_invite_links_token", "invite_links", ["token"])
    op.create_index("ix_invite_links_created_by_user_id", "invite_links", ["created_by_user_id"])


def downgrade() -> None:
    op.drop_table("invite_links")
    op.drop_table("connections")

    op.execute("DROP TYPE IF EXISTS invite_link_type")
    op.execute("DROP TYPE IF EXISTS connection_invited_by")
    op.execute("DROP TYPE IF EXISTS notification_frequency_type")
    op.execute("DROP TYPE IF EXISTS connection_status")
