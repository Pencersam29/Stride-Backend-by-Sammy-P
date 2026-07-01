import uuid
from datetime import datetime, date
from typing import Optional
from pydantic import BaseModel, Field


class StrideCreate(BaseModel):
    exercise_id: Optional[uuid.UUID] = None
    brain_game_id: Optional[uuid.UUID] = None
    completed_at: Optional[datetime] = None
    # Personalized name shown to the user at completion — immutable once stored
    personalized_name: Optional[str] = None


class StrideResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    user_id: Optional[uuid.UUID]
    exercise_id: Optional[uuid.UUID]
    brain_game_id: Optional[uuid.UUID]
    points_mobility: int
    points_balance: int
    points_cognition: int
    total_points: int
    completed_at: datetime
    created_at: datetime


class StrideListResponse(BaseModel):
    items: list[StrideResponse]
    total: int


class StageResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    stage_number: int
    name: str
    levels_required: int
    description: Optional[str]
    icon_url: Optional[str]


class LevelResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    level_number: int
    strides_required: int


class UserProgressResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    user_id: Optional[uuid.UUID]
    total_strides: int
    total_points_mobility: int
    total_points_balance: int
    total_points_cognition: int
    total_points: int
    current_level: int
    current_stage_id: Optional[uuid.UUID]
    current_streak: int
    longest_streak: int
    last_stride_date: Optional[date]
    updated_at: datetime

    stage: Optional[StageResponse] = None


class StrideCompletionResult(BaseModel):
    stride: StrideResponse
    progress: UserProgressResponse
    level_up: bool = False
    stage_up: bool = False
    new_badges: list[dict] = []


class StrideEventResponse(BaseModel):
    """Full response — includes exercise_id, stride_id. Not returned to family portal."""
    model_config = {"from_attributes": True}

    id: uuid.UUID
    user_id: Optional[uuid.UUID]
    stride_id: Optional[uuid.UUID]
    exercise_id: Optional[uuid.UUID]
    event_type: str
    personalized_name: Optional[str]
    occurred_at: datetime


class StrideEventFamilyResponse(BaseModel):
    """Family portal response — exercise_id, stride_id, and user_id stripped."""
    model_config = {"from_attributes": True}

    id: uuid.UUID
    event_type: str
    personalized_name: Optional[str]
    occurred_at: datetime
