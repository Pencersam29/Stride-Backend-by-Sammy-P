"""Add video_s3_key to exercises table for S3/CloudFront video delivery

Revision ID: 006
Revises: 005
Create Date: 2026-06-04
"""
from alembic import op
import sqlalchemy as sa

revision = "006"
down_revision = "005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("exercises", sa.Column("video_s3_key", sa.String(1024), nullable=True))


def downgrade() -> None:
    op.drop_column("exercises", "video_s3_key")
