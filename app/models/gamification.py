import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, Boolean, DateTime, Enum as SAEnum, ForeignKey, UniqueConstraint, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum

from .base import Base, UUIDMixin, TimestampMixin


class BadgeTrigger(str, enum.Enum):
    FIRST_STRIDE = "first_stride"
    STREAK_7 = "streak_7"
    STREAK_30 = "streak_30"
    FIRST_LEVEL_UP = "first_level_up"
    FIRST_STAGE_PROMOTION = "first_stage_promotion"
    TOTAL_STRIDES_50 = "total_strides_50"
    TOTAL_STRIDES_100 = "total_strides_100"
    ALL_BODY_AREAS = "all_body_areas"


class Badge(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "badges"

    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    icon_url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    trigger_type: Mapped[BadgeTrigger] = mapped_column(
        SAEnum(BadgeTrigger, name="badge_trigger", values_callable=lambda x: [e.value for e in x]), nullable=False
    )
    trigger_value: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    user_badges: Mapped[list["UserBadge"]] = relationship("UserBadge", back_populates="badge")


class UserBadge(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "user_badges"
    __table_args__ = (UniqueConstraint("user_id", "badge_id", name="uq_user_badge"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    badge_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("badges.id"), nullable=False, index=True
    )
    earned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="badges")
    badge: Mapped["Badge"] = relationship("Badge", back_populates="user_badges")
