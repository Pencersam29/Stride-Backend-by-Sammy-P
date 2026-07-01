import uuid
from datetime import datetime, date
from typing import Optional
from pydantic import BaseModel

from app.models.family_sharing import ConnectionStatus, NotificationFrequency, InvitedBy, LinkType


# ── Invite Links ─────────────────────────────────────────────────────────────

class InviteLinkResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    token: str
    link_type: LinkType
    expires_at: datetime
    used: bool
    created_at: datetime


class InviteLinkResolveResponse(BaseModel):
    """Public-facing response when a token is resolved — reveals only what is needed to show the accept UI."""
    token: str
    link_type: LinkType
    creator_display_name: str      # full name if FOLLOWER_TO_SHARER, first name only if SHARER_TO_FOLLOWER
    creator_user_id: uuid.UUID
    expires_at: datetime


# ── Connections (sharer's view) ───────────────────────────────────────────────

class ConnectionResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    follower_user_id: uuid.UUID
    follower_name: str
    status: ConnectionStatus
    notification_frequency: NotificationFrequency
    invited_by: InvitedBy
    accepted_at: Optional[datetime]
    created_at: datetime


class NotificationFrequencyUpdate(BaseModel):
    notification_frequency: NotificationFrequency


# ── Progress views (follower's view of a sharer) ──────────────────────────────

class SharerProgressCard(BaseModel):
    """Redacted summary card shown in the follower's home screen."""
    connection_id: uuid.UUID
    sharer_user_id: uuid.UUID
    display_name: str              # "FirstName L." format
    stage_name: Optional[str]      # e.g. "Otter"
    current_level: int
    current_streak: int
    last_activity_date: Optional[date]
    strides_this_week: int
    status: ConnectionStatus


class RecentActivityItem(BaseModel):
    """A single completed session — exercise name and date only. No content, instructions, or scores."""
    completed_at: date
    exercise_title: Optional[str]   # None for brain-game-only sessions


class SharerProgressDetail(BaseModel):
    """Expanded detail view — still redacted per privacy rules."""
    connection_id: uuid.UUID
    sharer_user_id: uuid.UUID
    display_name: str
    stage_name: Optional[str]
    stage_number: Optional[int]
    current_level: int
    current_streak: int
    longest_streak: int
    total_strides: int
    last_activity_date: Optional[date]
    strides_this_week: int
    strides_this_month: int
    cognitive_trend: str           # "improving" | "maintaining" | "just getting started"
    recent_activity: list[RecentActivityItem]   # last 10 sessions — title + date, no exercise content
