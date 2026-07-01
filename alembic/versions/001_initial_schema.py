"""Initial schema

Revision ID: 001
Revises:
Create Date: 2026-05-07
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # organizations
    op.create_table(
        "organizations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("total_seats", sa.Integer, nullable=False, default=0),
        sa.Column("used_seats", sa.Integer, nullable=False, default=0),
        sa.Column("status", sa.Enum("active", "suspended", "cancelled", "deleted", name="organization_status"), nullable=False, server_default="active"),
        sa.Column("stripe_customer_id", sa.String(255), nullable=True),
        sa.Column("stripe_subscription_id", sa.String(255), nullable=True),
        sa.Column("subscription_status", sa.Enum("free", "active", "cancelled", "expired", name="subscription_status_org"), nullable=False, server_default="free"),
        sa.Column("subscription_end_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("settings", postgresql.JSON, nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )

    # users (before divisions due to FK circular reference — use deferred FKs)
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), unique=True, nullable=False),
        sa.Column("email_verified", sa.Boolean, nullable=False, default=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("user_type", sa.Enum("provider", "client", "family_member", name="user_type"), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id"), nullable=True),
        sa.Column("division_id", postgresql.UUID(as_uuid=True), nullable=True),  # FK added after divisions table
        sa.Column("status", sa.Enum("active", "inactive", "pending", "deleted", name="user_status"), nullable=False, server_default="pending"),
        sa.Column("age_confirmed", sa.Boolean, nullable=False, default=False),
        sa.Column("avatar_url", sa.String(1024), nullable=True),
        sa.Column("bio", sa.String(2048), nullable=True),
        sa.Column("notification_preference", sa.Enum("morning", "afternoon", "evening", name="notification_preference"), nullable=True),
        sa.Column("subscription_status", sa.Enum("free", "active", "cancelled", "expired", name="user_subscription_status"), nullable=False, server_default="free"),
        sa.Column("subscription_end_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("email_verification_token", sa.String(255), nullable=True),
        sa.Column("password_reset_token", sa.String(255), nullable=True),
        sa.Column("password_reset_expires", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"])
    op.create_index("ix_users_organization_id", "users", ["organization_id"])

    # divisions
    op.create_table(
        "divisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("division_type", sa.Enum("retirement_home", "homecare_provider", name="division_type"), nullable=False),
        sa.Column("manager_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.Enum("active", "inactive", "deleted", name="division_status"), nullable=False, server_default="active"),
        sa.Column("settings", postgresql.JSON, nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )
    op.create_index("ix_divisions_organization_id", "divisions", ["organization_id"])

    # Add deferred FK from users.division_id -> divisions.id
    op.create_foreign_key("fk_users_division_id", "users", "divisions", ["division_id"], ["id"])
    # Add deferred FK from divisions.manager_id -> users.id
    op.create_foreign_key("fk_divisions_manager_id", "divisions", "users", ["manager_id"], ["id"])

    # admins
    op.create_table(
        "admins",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), unique=True, nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("privilege", sa.Integer, nullable=False, default=3),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("admins.id"), nullable=True),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("password_reset_token", sa.String(255), nullable=True),
        sa.Column("password_reset_expires", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )

    # provider_roles
    op.create_table(
        "provider_roles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.Enum("psw", "lw", "admin", "manager", name="provider_role_enum"), nullable=False),
        sa.UniqueConstraint("user_id", "role", name="uq_provider_role"),
    )
    op.create_index("ix_provider_roles_user_id", "provider_roles", ["user_id"])

    # family_links
    op.create_table(
        "family_links",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("family_member_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("client_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("invited_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.UniqueConstraint("family_member_id", "client_id", name="uq_family_link"),
    )

    # assignments
    op.create_table(
        "assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("client_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("provider_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("division_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("divisions.id"), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("assigned_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.Enum("active", "inactive", "completed", name="assignment_status"), nullable=False, server_default="active"),
        sa.Column("can_modify_exercises", sa.Boolean, nullable=False, default=False),
        sa.Column("can_view_medical_info", sa.Boolean, nullable=False, default=False),
        sa.Column("can_schedule_sessions", sa.Boolean, nullable=False, default=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_session_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )
    op.create_index("ix_assignments_client_id", "assignments", ["client_id"])
    op.create_index("ix_assignments_provider_id", "assignments", ["provider_id"])

    # exercises
    op.create_table(
        "exercises",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("exercise_type", sa.Enum("physical", "stretching", "balance", "strength", "cardio", name="exercise_type"), nullable=False),
        sa.Column("difficulty", sa.Enum("beginner", "intermediate", "advanced", name="difficulty_level"), nullable=False, server_default="beginner"),
        sa.Column("body_areas", postgresql.JSON, nullable=True),
        sa.Column("gif_url", sa.String(1024), nullable=True),
        sa.Column("duration_seconds", sa.Integer, nullable=True),
        sa.Column("instructions", postgresql.JSON, nullable=True),
        sa.Column("modifications", postgresql.JSON, nullable=True),
        sa.Column("equipment_needed", postgresql.JSON, nullable=True),
        sa.Column("safety", postgresql.JSON, nullable=True),
        sa.Column("target_muscles", postgresql.JSON, nullable=True),
        sa.Column("benefits", postgresql.JSON, nullable=True),
        sa.Column("points_mobility", sa.Integer, nullable=False, default=0),
        sa.Column("points_balance", sa.Integer, nullable=False, default=0),
        sa.Column("points_cognition", sa.Integer, nullable=False, default=0),
        sa.Column("is_active", sa.Boolean, nullable=False, default=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )

    # brain_games
    op.create_table(
        "brain_games",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("game_type", sa.Enum("memory", "word", "number", "visual", "puzzle", "cognitive", name="brain_game_type"), nullable=False),
        sa.Column("difficulty", sa.Enum("beginner", "intermediate", "advanced", name="brain_game_difficulty"), nullable=False, server_default="beginner"),
        sa.Column("gif_url", sa.String(1024), nullable=True),
        sa.Column("duration_seconds", sa.Integer, nullable=True),
        sa.Column("instructions", postgresql.JSON, nullable=True),
        sa.Column("points_cognition", sa.Integer, nullable=False, default=0),
        sa.Column("is_active", sa.Boolean, nullable=False, default=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )

    # stages
    op.create_table(
        "stages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("stage_number", sa.Integer, unique=True, nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("levels_required", sa.Integer, nullable=False, default=10),
        sa.Column("description", sa.String(512), nullable=True),
        sa.Column("icon_url", sa.String(1024), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )

    # levels
    op.create_table(
        "levels",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("level_number", sa.Integer, unique=True, nullable=False),
        sa.Column("strides_required", sa.Integer, nullable=False, default=5),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )

    # strides
    op.create_table(
        "strides",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("exercise_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("exercises.id"), nullable=True),
        sa.Column("brain_game_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("brain_games.id"), nullable=True),
        sa.Column("points_mobility", sa.Integer, nullable=False, default=0),
        sa.Column("points_balance", sa.Integer, nullable=False, default=0),
        sa.Column("points_cognition", sa.Integer, nullable=False, default=0),
        sa.Column("total_points", sa.Integer, nullable=False, default=0),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )
    op.create_index("ix_strides_user_id", "strides", ["user_id"])

    # user_progress
    op.create_table(
        "user_progress",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), unique=True, nullable=False),
        sa.Column("total_strides", sa.Integer, nullable=False, default=0),
        sa.Column("total_points_mobility", sa.Integer, nullable=False, default=0),
        sa.Column("total_points_balance", sa.Integer, nullable=False, default=0),
        sa.Column("total_points_cognition", sa.Integer, nullable=False, default=0),
        sa.Column("total_points", sa.Integer, nullable=False, default=0),
        sa.Column("current_level", sa.Integer, nullable=False, default=1),
        sa.Column("current_stage_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("stages.id"), nullable=True),
        sa.Column("current_streak", sa.Integer, nullable=False, default=0),
        sa.Column("longest_streak", sa.Integer, nullable=False, default=0),
        sa.Column("last_stride_date", sa.Date, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )

    # badges
    op.create_table(
        "badges",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(100), unique=True, nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("icon_url", sa.String(1024), nullable=True),
        sa.Column("trigger_type", sa.Enum(
            "first_stride", "streak_7", "streak_30", "first_level_up",
            "first_stage_promotion", "total_strides_50", "total_strides_100", "all_body_areas",
            name="badge_trigger"), nullable=False),
        sa.Column("trigger_value", sa.Integer, nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, default=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )

    # user_badges
    op.create_table(
        "user_badges",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("badge_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("badges.id"), nullable=False),
        sa.Column("earned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "badge_id", name="uq_user_badge"),
    )

    # quiz_results
    op.create_table(
        "quiz_results",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("exercise_preference", sa.String(255), nullable=True),
        sa.Column("balance_steadiness", sa.String(100), nullable=True),
        sa.Column("hobbies", sa.Text, nullable=True),
        sa.Column("goals", sa.Text, nullable=True),
        sa.Column("aspirations", sa.Text, nullable=True),
        sa.Column("preferred_time", sa.Enum("morning", "afternoon", "evening", name="preferred_time"), nullable=True),
        sa.Column("tai_chi_interest", sa.Boolean, nullable=True),
        sa.Column("body_focus_areas", postgresql.JSON, nullable=True),
        sa.Column("brain_age_score", sa.Integer, nullable=True),
        sa.Column("sit_to_stand_count", sa.Integer, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )
    op.create_index("ix_quiz_results_user_id", "quiz_results", ["user_id"])

    # invitations
    op.create_table(
        "invitations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("role", sa.String(50), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id"), nullable=True),
        sa.Column("division_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("divisions.id"), nullable=True),
        sa.Column("invited_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("token", sa.String(255), unique=True, nullable=False),
        sa.Column("status", sa.Enum("pending", "accepted", "expired", "cancelled", name="invitation_status"), nullable=False, server_default="pending"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )

    # data_requests
    op.create_table(
        "data_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("request_type", sa.Enum("access", "deletion", name="data_request_type"), nullable=False),
        sa.Column("requester_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("requester_type", sa.Enum("user", "admin", name="actor_type"), nullable=False),
        sa.Column("subject_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("status", sa.Enum("pending", "in_progress", "completed", "cancelled", name="data_request_status"), nullable=False, server_default="pending"),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("fulfilled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("fulfilled_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )

    # audit_logs
    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_type", sa.Enum("user", "admin", name="audit_actor_type", create_constraint=False), nullable=False),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("resource_type", sa.String(100), nullable=False),
        sa.Column("resource_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("details", postgresql.JSON, nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_logs_actor_id", "audit_logs", ["actor_id"])
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])

    # ── Seed data ────────────────────────────────────────────────────────────
    _seed_stages()
    _seed_levels()
    _seed_badges()


def _seed_stages():
    from app.models.stride import STAGE_NAMES
    import uuid
    from datetime import datetime, timezone

    stage_data = [
        {"id": str(uuid.uuid4()), "stage_number": i + 1, "name": name, "levels_required": 10,
         "created_at": datetime.now(timezone.utc), "updated_at": datetime.now(timezone.utc)}
        for i, name in enumerate(STAGE_NAMES)
    ]
    op.bulk_insert(
        sa.table("stages",
                 sa.column("id"), sa.column("stage_number"), sa.column("name"),
                 sa.column("levels_required"), sa.column("created_at"), sa.column("updated_at")),
        stage_data,
    )


def _seed_levels():
    import uuid
    from datetime import datetime, timezone

    level_data = [
        {"id": str(uuid.uuid4()), "level_number": i + 1, "strides_required": 5,
         "created_at": datetime.now(timezone.utc), "updated_at": datetime.now(timezone.utc)}
        for i in range(100)
    ]
    op.bulk_insert(
        sa.table("levels",
                 sa.column("id"), sa.column("level_number"), sa.column("strides_required"),
                 sa.column("created_at"), sa.column("updated_at")),
        level_data,
    )


def _seed_badges():
    import uuid
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    badges = [
        {"id": str(uuid.uuid4()), "name": "First Step", "description": "Completed your first Stride!", "trigger_type": "first_stride", "is_active": True, "created_at": now, "updated_at": now},
        {"id": str(uuid.uuid4()), "name": "Week Warrior", "description": "7-day streak — you showed up every day this week!", "trigger_type": "streak_7", "is_active": True, "created_at": now, "updated_at": now},
        {"id": str(uuid.uuid4()), "name": "Monthly Marvel", "description": "30-day streak — incredible consistency!", "trigger_type": "streak_30", "is_active": True, "created_at": now, "updated_at": now},
        {"id": str(uuid.uuid4()), "name": "Level Up", "description": "Reached your first new level.", "trigger_type": "first_level_up", "is_active": True, "created_at": now, "updated_at": now},
        {"id": str(uuid.uuid4()), "name": "Stage Climber", "description": "Promoted to a new stage!", "trigger_type": "first_stage_promotion", "is_active": True, "created_at": now, "updated_at": now},
        {"id": str(uuid.uuid4()), "name": "Half Century", "description": "50 total Strides completed.", "trigger_type": "total_strides_50", "is_active": True, "created_at": now, "updated_at": now},
        {"id": str(uuid.uuid4()), "name": "Century Club", "description": "100 total Strides — you're a wellness champion!", "trigger_type": "total_strides_100", "is_active": True, "created_at": now, "updated_at": now},
        {"id": str(uuid.uuid4()), "name": "Full Body Explorer", "description": "Completed exercises targeting every body area.", "trigger_type": "all_body_areas", "is_active": True, "created_at": now, "updated_at": now},
    ]
    op.bulk_insert(
        sa.table("badges",
                 sa.column("id"), sa.column("name"), sa.column("description"),
                 sa.column("trigger_type"), sa.column("is_active"),
                 sa.column("created_at"), sa.column("updated_at")),
        badges,
    )


def downgrade() -> None:
    for table in [
        "audit_logs", "data_requests", "invitations", "quiz_results",
        "user_badges", "badges", "user_progress", "strides", "levels", "stages",
        "brain_games", "exercises", "assignments", "family_links",
        "provider_roles", "admins",
    ]:
        op.drop_table(table)

    op.drop_constraint("fk_divisions_manager_id", "divisions", type_="foreignkey")
    op.drop_constraint("fk_users_division_id", "users", type_="foreignkey")
    op.drop_table("divisions")
    op.drop_table("users")
    op.drop_table("organizations")

    for enum_name in [
        "organization_status", "subscription_status_org", "user_type", "user_status",
        "notification_preference", "user_subscription_status", "division_type", "division_status",
        "provider_role_enum", "assignment_status", "exercise_type", "difficulty_level",
        "brain_game_type", "brain_game_difficulty", "badge_trigger", "preferred_time",
        "invitation_status", "data_request_type", "actor_type", "data_request_status",
        "audit_actor_type",
    ]:
        sa.Enum(name=enum_name).drop(op.get_bind(), checkfirst=True)
