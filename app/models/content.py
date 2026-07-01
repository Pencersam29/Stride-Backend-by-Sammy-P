import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, Boolean, DateTime, Enum as SAEnum, ForeignKey, JSON, Text
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum

from .base import Base, UUIDMixin, TimestampMixin


class ExerciseType(str, enum.Enum):
    PHYSICAL = "physical"
    STRETCHING = "stretching"
    BALANCE = "balance"
    STRENGTH = "strength"
    CARDIO = "cardio"


class DifficultyLevel(str, enum.Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class BodyArea(str, enum.Enum):
    NECK_SHOULDERS = "neck_shoulders"
    ARMS_HANDS = "arms_hands"
    BACK_CORE = "back_core"
    HIPS_KNEES = "hips_knees"
    FEET_ANKLES = "feet_ankles"


class BrainGameType(str, enum.Enum):
    MEMORY = "memory"
    WORD = "word"
    NUMBER = "number"
    VISUAL = "visual"
    PUZZLE = "puzzle"
    COGNITIVE = "cognitive"


# Point values are configurable constants; defaults are 0 until defined by the exercise framework
POINTS_MOBILITY_DEFAULT = 0
POINTS_BALANCE_DEFAULT = 0
POINTS_COGNITION_DEFAULT = 0


class Exercise(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "exercises"

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    exercise_type: Mapped[ExerciseType] = mapped_column(
        SAEnum(ExerciseType, name="exercise_type", values_callable=lambda x: [e.value for e in x]), nullable=False
    )
    difficulty: Mapped[DifficultyLevel] = mapped_column(
        SAEnum(DifficultyLevel, name="difficulty_level", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=DifficultyLevel.BEGINNER,
    )
    body_areas: Mapped[Optional[list]] = mapped_column(JSON, nullable=True, default=list)
    gif_url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    duration_seconds: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    instructions: Mapped[Optional[list]] = mapped_column(JSON, nullable=True, default=list)
    modifications: Mapped[Optional[list]] = mapped_column(JSON, nullable=True, default=list)
    equipment_needed: Mapped[Optional[list]] = mapped_column(JSON, nullable=True, default=list)
    safety: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    target_muscles: Mapped[Optional[list]] = mapped_column(JSON, nullable=True, default=list)
    benefits: Mapped[Optional[list]] = mapped_column(JSON, nullable=True, default=list)
    video_s3_key: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    points_mobility: Mapped[int] = mapped_column(Integer, nullable=False, default=POINTS_MOBILITY_DEFAULT)
    points_balance: Mapped[int] = mapped_column(Integer, nullable=False, default=POINTS_BALANCE_DEFAULT)
    points_cognition: Mapped[int] = mapped_column(Integer, nullable=False, default=POINTS_COGNITION_DEFAULT)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)

    strides: Mapped[list["Stride"]] = relationship("Stride", back_populates="exercise")


class BrainGame(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "brain_games"

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    game_type: Mapped[BrainGameType] = mapped_column(
        SAEnum(BrainGameType, name="brain_game_type", values_callable=lambda x: [e.value for e in x]), nullable=False
    )
    difficulty: Mapped[DifficultyLevel] = mapped_column(
        SAEnum(DifficultyLevel, name="brain_game_difficulty", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=DifficultyLevel.BEGINNER,
    )
    gif_url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    duration_seconds: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    instructions: Mapped[Optional[list]] = mapped_column(JSON, nullable=True, default=list)
    points_cognition: Mapped[int] = mapped_column(Integer, nullable=False, default=POINTS_COGNITION_DEFAULT)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)

    strides: Mapped[list["Stride"]] = relationship("Stride", back_populates="brain_game")
