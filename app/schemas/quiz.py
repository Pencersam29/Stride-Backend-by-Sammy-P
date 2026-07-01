import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, field_validator
from app.models.quiz import (
    Mobility, MobilityConfidence, PreferredTime,
    Motivation, SuccessGoal, ActivityLevel, BODY_FOCUS_OPTIONS,
)


class QuizResultCreate(BaseModel):
    mobility: Optional[Mobility] = None
    mobility_confidence: Optional[MobilityConfidence] = None
    hobbies: Optional[str] = None
    body_focus_areas: Optional[list[str]] = None
    preferred_time: Optional[PreferredTime] = None
    motivation: Optional[Motivation] = None
    success_goal: Optional[SuccessGoal] = None
    brain_age_score: Optional[int] = None
    sit_to_stand_count: Optional[int] = None
    activity_level: Optional[ActivityLevel] = None
    # New fields (9-question redesign)
    exercise_position: Optional[str] = None
    what_i_love: Optional[str] = None
    why_new_strides: Optional[str] = None
    something_specific: Optional[str] = None
    daily_habit: Optional[str] = None

    @field_validator("body_focus_areas")
    @classmethod
    def validate_body_focus(cls, v: Optional[list]) -> Optional[list]:
        if v is None:
            return v
        invalid = set(v) - BODY_FOCUS_OPTIONS
        if invalid:
            raise ValueError(f"Invalid body focus area(s): {invalid}")
        return v

    @field_validator("brain_age_score")
    @classmethod
    def validate_brain_age(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and not (0 <= v <= 150):
            raise ValueError("Brain age score must be between 0 and 150")
        return v

    @field_validator("sit_to_stand_count")
    @classmethod
    def validate_sit_to_stand(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and not (0 <= v <= 100):
            raise ValueError("Sit-to-stand count must be between 0 and 100")
        return v


class QuizResultResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    user_id: Optional[uuid.UUID]
    mobility: Optional[Mobility]
    mobility_confidence: Optional[MobilityConfidence]
    hobbies: Optional[str]
    body_focus_areas: Optional[list]
    preferred_time: Optional[PreferredTime]
    motivation: Optional[Motivation]
    success_goal: Optional[SuccessGoal]
    brain_age_score: Optional[int]
    sit_to_stand_count: Optional[int]
    activity_level: Optional[ActivityLevel]
    exercise_position: Optional[str]
    what_i_love: Optional[str]
    why_new_strides: Optional[str]
    something_specific: Optional[str]
    daily_habit: Optional[str]
    created_at: datetime
    updated_at: datetime
