import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, field_validator

VALID_SCORE_TYPES = {"brain_age", "sit_to_stand"}


class HealthScoreCreate(BaseModel):
    score_type: str
    score_value: int
    notes: Optional[str] = None

    @field_validator("score_type")
    @classmethod
    def validate_score_type(cls, v: str) -> str:
        if v not in VALID_SCORE_TYPES:
            raise ValueError(f"score_type must be one of: {sorted(VALID_SCORE_TYPES)}")
        return v

    @field_validator("score_value")
    @classmethod
    def validate_score_value(cls, v: int) -> int:
        if v < 0:
            raise ValueError("score_value must be non-negative")
        return v


class HealthScoreResponse(BaseModel):
    """Full response — includes recorded_by. Not returned to family portal members."""
    model_config = {"from_attributes": True}

    id: uuid.UUID
    user_id: Optional[uuid.UUID]
    score_type: str
    score_value: int
    recorded_at: datetime
    recorded_by: Optional[uuid.UUID]
    notes: Optional[str]


class HealthScoreFamilyResponse(BaseModel):
    """Family portal response — recorded_by stripped."""
    model_config = {"from_attributes": True}

    id: uuid.UUID
    user_id: Optional[uuid.UUID]
    score_type: str
    score_value: int
    recorded_at: datetime
    notes: Optional[str]
