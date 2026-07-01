import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, DateTime, Enum as SAEnum, ForeignKey, JSON, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum

from .base import Base, UUIDMixin, TimestampMixin


class Mobility(str, enum.Enum):
    INDEPENDENT = "independent"          # On my feet, no aids
    AIDED = "aided"                      # Cane, walker, holds onto things
    MOSTLY_SEATED = "mostly_seated"      # Spends most of the day sitting


class MobilityConfidence(str, enum.Enum):
    VERY_CONFIDENT = "very_confident"    # Moves freely, feels steady
    MOSTLY_CONFIDENT = "mostly_confident"  # Generally fine, takes care sometimes
    TAKES_IT_SLOW = "takes_it_slow"      # Prefers something nearby to hold


class PreferredTime(str, enum.Enum):
    MORNING = "morning"
    AFTERNOON = "afternoon"
    EVENING = "evening"
    NO_PREFERENCE = "no_preference"


class Motivation(str, enum.Enum):
    INDEPENDENCE = "independence"   # Stay in own home, do things my way
    FAMILY = "family"               # Keep up with loved ones
    HEALTH = "health"               # Feel stronger, more mobile
    CONFIDENCE = "confidence"       # Feel like myself again
    ALL = "all"                     # Everything above


class SuccessGoal(str, enum.Enum):
    STRONGER = "stronger"               # Feel difference getting up, stairs, carrying
    BETTER_BALANCE = "better_balance"   # Feel steadier, less worried about falling
    MORE_ENERGY = "more_energy"         # Get through the day without running out of steam
    LESS_PAIN = "less_pain"             # Move more freely, wake up feeling looser
    STAYING_SHARP = "staying_sharp"     # Keep mind as active as body


class ActivityLevel(str, enum.Enum):
    JUST_STARTING = "just_starting"          # Even a few minutes is a great start
    COMFORTABLE_ROUTINE = "comfortable_routine"  # Short daily sessions that feel manageable
    READY_FOR_CHALLENGE = "ready_for_challenge"  # Push a little, keep improving


# Valid values for body_focus_areas (stored as JSON array of these strings)
BODY_FOCUS_OPTIONS = {
    "neck_shoulders",    # Upper back tension, stiffness turning head
    "arms_hands",        # Grip, wrist, elbow stiffness
    "back_core",         # Lower back or instability in the middle
    "hips_knees",        # Stiffness sitting/standing, stairs
    "feet_ankles",       # Swelling, tightness, unsteadiness
    "breathing_energy",  # Short of breath or low energy
    "feeling_good",      # No specific areas — just keep moving
}


class QuizResult(Base, UUIDMixin, TimestampMixin):
    """Stores responses to the 10 onboarding wellness quiz questions."""
    __tablename__ = "quiz_results"

    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    # Q1 — How do you get around day to day?
    mobility: Mapped[Optional[Mobility]] = mapped_column(
        SAEnum(Mobility, name="mobility", values_callable=lambda x: [e.value for e in x]), nullable=True
    )

    # Q2 — How confident do you feel moving around?
    mobility_confidence: Mapped[Optional[MobilityConfidence]] = mapped_column(
        SAEnum(MobilityConfidence, name="mobility_confidence", values_callable=lambda x: [e.value for e in x]), nullable=True
    )

    # Q3 — What do you love to do? (free text / voice)
    hobbies: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Q4 — Body focus areas (multi-select, stored as JSON array)
    body_focus_areas: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)

    # Q5 — Preferred time for daily Stride
    preferred_time: Mapped[Optional[PreferredTime]] = mapped_column(
        SAEnum(PreferredTime, name="preferred_time", values_callable=lambda x: [e.value for e in x]), nullable=True
    )

    # Q6 — Who or what are you doing this for?
    motivation: Mapped[Optional[Motivation]] = mapped_column(
        SAEnum(Motivation, name="motivation", values_callable=lambda x: [e.value for e in x]), nullable=True
    )

    # Q7 — What does success look like?
    success_goal: Mapped[Optional[SuccessGoal]] = mapped_column(
        SAEnum(SuccessGoal, name="success_goal", values_callable=lambda x: [e.value for e in x]), nullable=True
    )

    # Q8 — Brain Age score (from the Brain Age Checkup)
    brain_age_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Q9 — 30-second sit-to-stand count
    sit_to_stand_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Q10 — How much movement feels right?
    activity_level: Mapped[Optional[ActivityLevel]] = mapped_column(
        SAEnum(ActivityLevel, name="activity_level", values_callable=lambda x: [e.value for e in x]), nullable=True
    )

    # Q2 (new): exercise comfort position
    exercise_position: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # Q4 (new): what the user loves to do (free text / voice)
    what_i_love: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Q5 (new): why they are taking new Strides (free text / voice)
    why_new_strides: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Q6 (new): something specific they want to be able to do (free text)
    something_specific: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Q9 (new): something they do every day without thinking about it (free text)
    daily_habit: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    user: Mapped[Optional["User"]] = relationship("User", back_populates="quiz_results")
