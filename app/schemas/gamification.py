import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
from app.models.gamification import BadgeTrigger


class BadgeCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: str
    icon_url: Optional[str] = None
    trigger_type: BadgeTrigger
    trigger_value: Optional[int] = None


class BadgeResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    name: str
    description: str
    icon_url: Optional[str]
    trigger_type: BadgeTrigger
    trigger_value: Optional[int]
    is_active: bool
    created_at: datetime


class UserBadgeResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    user_id: uuid.UUID
    badge_id: uuid.UUID
    earned_at: datetime
    badge: BadgeResponse


class LeaderboardEntry(BaseModel):
    rank: int
    user_id: uuid.UUID
    name: str
    avatar_url: Optional[str]
    total_points: int
    current_streak: int
    current_level: int
    stage_name: Optional[str]


class LeaderboardResponse(BaseModel):
    entries: list[LeaderboardEntry]
    total: int
    scope: str  # "global" or org_id
