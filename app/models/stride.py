import uuid
from datetime import datetime, date
from typing import Optional
from sqlalchemy import String, Integer, Boolean, DateTime, Date, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, UUIDMixin, TimestampMixin

STRIDES_PER_LEVEL = 5
LEVELS_PER_STAGE = 10

STAGE_NAMES = [
    "Turtle", "Otter", "Fox", "Deer", "Crane",
    "Wolf", "Hawk", "Bear", "Lion", "Eagle",
]


class Stage(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "stages"

    stage_number: Mapped[int] = mapped_column(Integer, unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    levels_required: Mapped[int] = mapped_column(Integer, nullable=False, default=LEVELS_PER_STAGE)
    description: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    icon_url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)

    user_progresses: Mapped[list["UserProgress"]] = relationship("UserProgress", back_populates="stage")


class Level(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "levels"

    level_number: Mapped[int] = mapped_column(Integer, unique=True, nullable=False)
    strides_required: Mapped[int] = mapped_column(Integer, nullable=False, default=STRIDES_PER_LEVEL)


class Stride(Base, UUIDMixin, TimestampMixin):
    """A completed Stride session: 1 exercise + 1 brain game."""
    __tablename__ = "strides"

    # Nullable — user_id set to NULL on account anonymization (ON DELETE SET NULL via migration 017)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    exercise_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("exercises.id"), nullable=True
    )
    brain_game_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("brain_games.id"), nullable=True
    )
    points_mobility: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    points_balance: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    points_cognition: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="strides")
    exercise: Mapped[Optional["Exercise"]] = relationship("Exercise", back_populates="strides")
    brain_game: Mapped[Optional["BrainGame"]] = relationship("BrainGame", back_populates="strides")


class UserProgress(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "user_progress"

    # Nullable — user_id set to NULL on account anonymization (ON DELETE SET NULL via migration 017)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), unique=True, nullable=True
    )
    total_strides: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_points_mobility: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_points_balance: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_points_cognition: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    current_level: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    current_stage_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("stages.id"), nullable=True
    )
    current_streak: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    longest_streak: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_stride_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    user: Mapped[Optional["User"]] = relationship("User", back_populates="progress")
    stage: Mapped[Optional["Stage"]] = relationship("Stage", back_populates="user_progresses")


class StrideEvent(Base, UUIDMixin):
    """Immutable event log written by stride_engine on completion/level-up/stage-up."""
    __tablename__ = "stride_events"

    # Nullable — user_id set to NULL on account anonymization
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    stride_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("strides.id", ondelete="SET NULL"), nullable=True
    )
    # Internal use only — never exposed to family portal
    exercise_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("exercises.id", ondelete="SET NULL"), nullable=True
    )
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    # Immutable personalized name shown to user at completion time
    personalized_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
