import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
from app.models.content import ExerciseType, DifficultyLevel, BodyArea, BrainGameType


class ExerciseCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: str
    exercise_type: ExerciseType
    difficulty: DifficultyLevel = DifficultyLevel.BEGINNER
    body_areas: Optional[list[BodyArea]] = None
    gif_url: Optional[str] = None
    video_s3_key: Optional[str] = None
    duration_seconds: Optional[int] = Field(None, ge=1)
    instructions: Optional[list[dict]] = None
    modifications: Optional[list[dict]] = None
    equipment_needed: Optional[list[str]] = None
    safety: Optional[dict] = None
    target_muscles: Optional[list[str]] = None
    benefits: Optional[list[str]] = None
    points_mobility: int = Field(default=0, ge=0)
    points_balance: int = Field(default=0, ge=0)
    points_cognition: int = Field(default=0, ge=0)


class ExerciseUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    exercise_type: Optional[ExerciseType] = None
    difficulty: Optional[DifficultyLevel] = None
    body_areas: Optional[list[BodyArea]] = None
    gif_url: Optional[str] = None
    video_s3_key: Optional[str] = None
    duration_seconds: Optional[int] = Field(None, ge=1)
    instructions: Optional[list[dict]] = None
    modifications: Optional[list[dict]] = None
    equipment_needed: Optional[list[str]] = None
    safety: Optional[dict] = None
    target_muscles: Optional[list[str]] = None
    benefits: Optional[list[str]] = None
    points_mobility: Optional[int] = Field(None, ge=0)
    points_balance: Optional[int] = Field(None, ge=0)
    points_cognition: Optional[int] = Field(None, ge=0)
    is_active: Optional[bool] = None


class ExerciseResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    title: str
    description: str
    exercise_type: ExerciseType
    difficulty: DifficultyLevel
    body_areas: Optional[list]
    gif_url: Optional[str]
    video_s3_key: Optional[str]
    duration_seconds: Optional[int]
    instructions: Optional[list]
    modifications: Optional[list]
    equipment_needed: Optional[list]
    safety: Optional[dict]
    target_muscles: Optional[list]
    benefits: Optional[list]
    points_mobility: int
    points_balance: int
    points_cognition: int
    is_active: bool
    created_by: Optional[uuid.UUID]
    created_at: datetime
    updated_at: datetime


class ExerciseListResponse(BaseModel):
    items: list[ExerciseResponse]
    total: int


class ExerciseVideoResponse(BaseModel):
    exercise_id: uuid.UUID
    url: str
    expires_in_seconds: int


class BrainGameCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: str
    game_type: BrainGameType
    difficulty: DifficultyLevel = DifficultyLevel.BEGINNER
    gif_url: Optional[str] = None
    duration_seconds: Optional[int] = Field(None, ge=1)
    instructions: Optional[list[dict]] = None
    points_cognition: int = Field(default=0, ge=0)


class BrainGameUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    game_type: Optional[BrainGameType] = None
    difficulty: Optional[DifficultyLevel] = None
    gif_url: Optional[str] = None
    duration_seconds: Optional[int] = Field(None, ge=1)
    instructions: Optional[list[dict]] = None
    points_cognition: Optional[int] = Field(None, ge=0)
    is_active: Optional[bool] = None


class BrainGameResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    title: str
    description: str
    game_type: BrainGameType
    difficulty: DifficultyLevel
    gif_url: Optional[str]
    duration_seconds: Optional[int]
    instructions: Optional[list]
    points_cognition: int
    is_active: bool
    created_by: Optional[uuid.UUID]
    created_at: datetime
    updated_at: datetime


class BrainGameListResponse(BaseModel):
    items: list[BrainGameResponse]
    total: int
