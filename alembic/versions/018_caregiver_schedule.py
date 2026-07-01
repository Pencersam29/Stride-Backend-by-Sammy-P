"""Add caregiver schedule integration: calendar_connections, org_calendar_configs, caregiver_platform_ids

Revision ID: 018
Revises: 017
Create Date: 2026-06-22
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "018"
down_revision = "017"
branch_labels = None
depends_on = None

_platform_enum = postgresql.ENUM(
    "google", "outlook", "hhaexchange", "wellsky", "alayacare", "connecteam",
    name="calendar_platform",
)


def upgrade() -> None:
    _platform_enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "calendar_connections",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("platform",
                  postgresql.ENUM("google", "outlook", "hhaexchange", "wellsky", "alayacare", "connecteam",
                          name="calendar_platform", create_type=False),
                  nullable=False),
        sa.Column("is_connected", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("encrypted_access_token", sa.Text, nullable=True),
        sa.Column("encrypted_refresh_token", sa.Text, nullable=True),
        sa.Column("token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("oauth_state", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cached_visits_json", postgresql.JSONB, nullable=True),
        sa.Column("cache_date", sa.Date, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "platform", name="uq_calendar_connection"),
    )
    op.create_index("ix_calendar_connections_user_id", "calendar_connections", ["user_id"])
    op.create_index("ix_calendar_connections_oauth_state", "calendar_connections", ["oauth_state"])

    op.create_table(
        "org_calendar_configs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("platform",
                  postgresql.ENUM("google", "outlook", "hhaexchange", "wellsky", "alayacare", "connecteam",
                          name="calendar_platform", create_type=False),
                  nullable=False),
        sa.Column("encrypted_api_key", sa.Text, nullable=True),
        sa.Column("encrypted_client_id", sa.Text, nullable=True),
        sa.Column("encrypted_client_secret", sa.Text, nullable=True),
        sa.Column("encrypted_access_token", sa.Text, nullable=True),
        sa.Column("encrypted_refresh_token", sa.Text, nullable=True),
        sa.Column("token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("base_url", sa.String(512), nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("org_id", "platform", name="uq_org_calendar_config"),
    )
    op.create_index("ix_org_calendar_configs_org_id", "org_calendar_configs", ["org_id"])

    op.create_table(
        "caregiver_platform_ids",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("platform",
                  postgresql.ENUM("google", "outlook", "hhaexchange", "wellsky", "alayacare", "connecteam",
                          name="calendar_platform", create_type=False),
                  nullable=False),
        sa.Column("external_id", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "platform", name="uq_caregiver_platform_id"),
    )
    op.create_index("ix_caregiver_platform_ids_user_id", "caregiver_platform_ids", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_caregiver_platform_ids_user_id", table_name="caregiver_platform_ids")
    op.drop_table("caregiver_platform_ids")

    op.drop_index("ix_org_calendar_configs_org_id", table_name="org_calendar_configs")
    op.drop_table("org_calendar_configs")

    op.drop_index("ix_calendar_connections_oauth_state", table_name="calendar_connections")
    op.drop_index("ix_calendar_connections_user_id", table_name="calendar_connections")
    op.drop_table("calendar_connections")

    _platform_enum.drop(op.get_bind(), checkfirst=True)
