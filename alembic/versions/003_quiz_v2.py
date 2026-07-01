"""Quiz v2 — align fields with the 10 onboarding questions

Revision ID: 003
Revises: 002
Create Date: 2026-05-22
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "003"
down_revision = "002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # New enums
    op.execute("CREATE TYPE mobility AS ENUM ('independent', 'aided', 'mostly_seated')")
    op.execute("CREATE TYPE mobility_confidence AS ENUM ('very_confident', 'mostly_confident', 'takes_it_slow')")
    op.execute("CREATE TYPE motivation AS ENUM ('independence', 'family', 'health', 'confidence', 'all')")
    op.execute("CREATE TYPE success_goal AS ENUM ('stronger', 'better_balance', 'more_energy', 'less_pain', 'staying_sharp')")
    op.execute("CREATE TYPE activity_level AS ENUM ('just_starting', 'comfortable_routine', 'ready_for_challenge')")

    # Add no_preference to existing preferred_time enum
    op.execute("ALTER TYPE preferred_time ADD VALUE IF NOT EXISTS 'no_preference'")

    # Add new columns
    op.add_column("quiz_results", sa.Column("mobility", sa.Enum("independent", "aided", "mostly_seated", name="mobility"), nullable=True))
    op.add_column("quiz_results", sa.Column("mobility_confidence", sa.Enum("very_confident", "mostly_confident", "takes_it_slow", name="mobility_confidence"), nullable=True))
    op.add_column("quiz_results", sa.Column("motivation", sa.Enum("independence", "family", "health", "confidence", "all", name="motivation"), nullable=True))
    op.add_column("quiz_results", sa.Column("success_goal", sa.Enum("stronger", "better_balance", "more_energy", "less_pain", "staying_sharp", name="success_goal"), nullable=True))
    op.add_column("quiz_results", sa.Column("activity_level", sa.Enum("just_starting", "comfortable_routine", "ready_for_challenge", name="activity_level"), nullable=True))

    # Drop old columns that no longer map to real questions
    op.drop_column("quiz_results", "exercise_preference")
    op.drop_column("quiz_results", "balance_steadiness")
    op.drop_column("quiz_results", "goals")
    op.drop_column("quiz_results", "aspirations")
    op.drop_column("quiz_results", "tai_chi_interest")


def downgrade() -> None:
    op.add_column("quiz_results", sa.Column("tai_chi_interest", sa.Boolean(), nullable=True))
    op.add_column("quiz_results", sa.Column("aspirations", sa.Text(), nullable=True))
    op.add_column("quiz_results", sa.Column("goals", sa.Text(), nullable=True))
    op.add_column("quiz_results", sa.Column("balance_steadiness", sa.String(100), nullable=True))
    op.add_column("quiz_results", sa.Column("exercise_preference", sa.String(255), nullable=True))

    op.drop_column("quiz_results", "activity_level")
    op.drop_column("quiz_results", "success_goal")
    op.drop_column("quiz_results", "motivation")
    op.drop_column("quiz_results", "mobility_confidence")
    op.drop_column("quiz_results", "mobility")

    op.execute("DROP TYPE IF EXISTS activity_level")
    op.execute("DROP TYPE IF EXISTS success_goal")
    op.execute("DROP TYPE IF EXISTS motivation")
    op.execute("DROP TYPE IF EXISTS mobility_confidence")
    op.execute("DROP TYPE IF EXISTS mobility")
