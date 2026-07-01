"""
Core engine: processes a Stride completion, updates progress, streak, levels, stages, badges.
"""
from __future__ import annotations
import uuid
from datetime import datetime, date, timezone
from sqlalchemy.orm import Session

from ..models.stride import Stride, UserProgress, Stage, StrideEvent, STRIDES_PER_LEVEL, LEVELS_PER_STAGE
from ..models.content import Exercise, BrainGame
from ..models.gamification import Badge, UserBadge, BadgeTrigger
from ..models.compliance import AuditLog, ActorType
from ..schemas.stride import StrideCreate, StrideCompletionResult, StrideResponse, UserProgressResponse


def complete_stride(db: Session, user_id: uuid.UUID, req: StrideCreate) -> StrideCompletionResult:
    exercise = None
    brain_game = None
    points_mobility = 0
    points_balance = 0
    points_cognition = 0

    if req.exercise_id:
        exercise = db.query(Exercise).filter(Exercise.id == req.exercise_id, Exercise.is_active == True).first()
        if exercise:
            points_mobility += exercise.points_mobility
            points_balance += exercise.points_balance
            points_cognition += exercise.points_cognition

    if req.brain_game_id:
        brain_game = db.query(BrainGame).filter(BrainGame.id == req.brain_game_id, BrainGame.is_active == True).first()
        if brain_game:
            points_cognition += brain_game.points_cognition

    completed_at = req.completed_at or datetime.now(timezone.utc)
    total_points = points_mobility + points_balance + points_cognition

    stride = Stride(
        user_id=user_id,
        exercise_id=req.exercise_id,
        brain_game_id=req.brain_game_id,
        points_mobility=points_mobility,
        points_balance=points_balance,
        points_cognition=points_cognition,
        total_points=total_points,
        completed_at=completed_at,
    )
    db.add(stride)
    db.flush()

    progress, level_up, stage_up = _update_progress(db, user_id, stride, exercise)
    new_badges = _evaluate_badges(db, user_id, progress)

    now = datetime.now(timezone.utc)

    # Resolve the name shown to the user: client-sent personalized name, else exercise title
    display_name = req.personalized_name or (exercise.title if exercise else None)

    _write_stride_events(
        db, user_id=user_id, stride=stride, exercise=exercise,
        display_name=display_name, level_up=level_up, stage_up=stage_up,
        occurred_at=now,
    )

    db.add(AuditLog(
        actor_id=user_id,
        actor_type=ActorType.USER,
        action="complete_stride",
        resource_type="stride",
        resource_id=stride.id,
        created_at=now,
    ))

    return StrideCompletionResult(
        stride=StrideResponse.model_validate(stride),
        progress=UserProgressResponse.model_validate(progress),
        level_up=level_up,
        stage_up=stage_up,
        new_badges=[{"id": str(b.badge_id), "name": b.badge.name} for b in new_badges],
    )


def _update_progress(db: Session, user_id: uuid.UUID, stride: Stride, exercise: Exercise | None):
    # Row lock so concurrent completions for the same user serialize instead of
    # both reading stale counters and one silently overwriting the other's increments.
    progress = db.query(UserProgress).filter(UserProgress.user_id == user_id).with_for_update().first()
    if not progress:
        first_stage = db.query(Stage).order_by(Stage.stage_number).first()
        progress = UserProgress(
            user_id=user_id,
            current_stage_id=first_stage.id if first_stage else None,
        )
        db.add(progress)
        db.flush()

    progress.total_strides += 1
    progress.total_points_mobility += stride.points_mobility
    progress.total_points_balance += stride.points_balance
    progress.total_points_cognition += stride.points_cognition
    progress.total_points += stride.total_points

    level_up = False
    stage_up = False

    # Level advancement: every STRIDES_PER_LEVEL strides per level
    if progress.total_strides % STRIDES_PER_LEVEL == 0:
        progress.current_level += 1
        level_up = True

        # Stage advancement: every LEVELS_PER_STAGE levels
        if progress.current_level % LEVELS_PER_STAGE == 1 and progress.current_level > 1:
            next_stage_number = ((progress.current_level - 1) // LEVELS_PER_STAGE) + 1
            next_stage = db.query(Stage).filter(Stage.stage_number == next_stage_number).first()
            if next_stage:
                progress.current_stage_id = next_stage.id
                stage_up = True

    today = stride.completed_at.date() if hasattr(stride.completed_at, "date") else stride.completed_at
    _update_streak(progress, today)

    return progress, level_up, stage_up


def _update_streak(progress: UserProgress, today: date):
    if progress.last_stride_date is None:
        progress.current_streak = 1
        progress.last_stride_date = today
    else:
        delta = (today - progress.last_stride_date).days
        if delta < 0:
            # Out-of-order/backdated sync for a day already accounted for — don't regress state.
            return
        elif delta == 1:
            progress.current_streak += 1
            progress.last_stride_date = today
        elif delta == 0:
            pass  # same day, no streak change
        else:
            progress.current_streak = 1  # missed a day, reset
            progress.last_stride_date = today

    if progress.current_streak > progress.longest_streak:
        progress.longest_streak = progress.current_streak


def _evaluate_badges(db: Session, user_id: uuid.UUID, progress: UserProgress) -> list[UserBadge]:
    all_badges = db.query(Badge).filter(Badge.is_active == True).all()
    earned_badge_ids = {ub.badge_id for ub in db.query(UserBadge).filter(UserBadge.user_id == user_id).all()}
    newly_earned = []

    for badge in all_badges:
        if badge.id in earned_badge_ids:
            continue
        if _badge_condition_met(badge, progress, db, user_id):
            ub = UserBadge(
                user_id=user_id,
                badge_id=badge.id,
                earned_at=datetime.now(timezone.utc),
            )
            db.add(ub)
            ub.badge = badge
            newly_earned.append(ub)

    return newly_earned


def _badge_condition_met(badge: Badge, progress: UserProgress, db: Session, user_id: uuid.UUID) -> bool:
    t = badge.trigger_type
    if t == BadgeTrigger.FIRST_STRIDE:
        return progress.total_strides >= 1
    if t == BadgeTrigger.STREAK_7:
        return progress.current_streak >= 7
    if t == BadgeTrigger.STREAK_30:
        return progress.current_streak >= 30
    if t == BadgeTrigger.FIRST_LEVEL_UP:
        return progress.current_level >= 2
    if t == BadgeTrigger.FIRST_STAGE_PROMOTION:
        stage = progress.stage if hasattr(progress, "stage") else None
        return stage is not None and stage.stage_number >= 2
    if t == BadgeTrigger.TOTAL_STRIDES_50:
        return progress.total_strides >= 50
    if t == BadgeTrigger.TOTAL_STRIDES_100:
        return progress.total_strides >= 100
    if t == BadgeTrigger.ALL_BODY_AREAS:
        return _has_completed_all_body_areas(db, user_id)
    return False


def _has_completed_all_body_areas(db: Session, user_id: uuid.UUID) -> bool:
    from ..models.content import BodyArea
    all_areas = {a.value for a in BodyArea}
    strides = (
        db.query(Stride)
        .filter(Stride.user_id == user_id, Stride.exercise_id.isnot(None))
        .join(Exercise, Stride.exercise_id == Exercise.id)
        .all()
    )
    seen_areas = set()
    for s in strides:
        if s.exercise and s.exercise.body_areas:
            seen_areas.update(s.exercise.body_areas)
    return all_areas.issubset(seen_areas)


def _write_stride_events(
    db: Session,
    user_id: uuid.UUID,
    stride: Stride,
    exercise: Exercise | None,
    display_name: str | None,
    level_up: bool,
    stage_up: bool,
    occurred_at: datetime,
) -> None:
    if exercise:
        db.add(StrideEvent(
            user_id=user_id,
            stride_id=stride.id,
            exercise_id=exercise.id,
            event_type="exercise_completed",
            personalized_name=display_name,
            occurred_at=occurred_at,
        ))
    if stride.brain_game_id:
        db.add(StrideEvent(
            user_id=user_id,
            stride_id=stride.id,
            exercise_id=None,
            event_type="brain_game_completed",
            personalized_name=None,
            occurred_at=occurred_at,
        ))
    if level_up:
        db.add(StrideEvent(
            user_id=user_id,
            stride_id=stride.id,
            exercise_id=None,
            event_type="level_up",
            personalized_name=None,
            occurred_at=occurred_at,
        ))
    if stage_up:
        db.add(StrideEvent(
            user_id=user_id,
            stride_id=stride.id,
            exercise_id=None,
            event_type="stage_up",
            personalized_name=None,
            occurred_at=occurred_at,
        ))
