from __future__ import annotations
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from ..models.content import Exercise, BrainGame, ExerciseType, DifficultyLevel, BrainGameType
from ..models.quiz import (
    QuizResult, Mobility, MobilityConfidence, ActivityLevel, SuccessGoal,
)
from ..models.stride import Stride


def get_recommended_exercises(db: Session, user_id: uuid.UUID, limit: int = 5) -> list[Exercise]:
    quiz = (
        db.query(QuizResult)
        .filter(QuizResult.user_id == user_id)
        .order_by(QuizResult.created_at.desc())
        .first()
    )

    allowed_difficulties = _allowed_difficulties(quiz)
    allowed_types = _allowed_exercise_types(quiz)

    q = db.query(Exercise).filter(Exercise.is_active == True)
    if allowed_difficulties:
        q = q.filter(Exercise.difficulty.in_(allowed_difficulties))
    if allowed_types:
        q = q.filter(Exercise.exercise_type.in_(allowed_types))

    candidates = q.all()

    recent_exercise_ids = _recent_exercise_ids(db, user_id)
    user_focus_areas = set(quiz.body_focus_areas or []) if quiz else set()

    def score(ex: Exercise) -> int:
        s = 0
        if ex.body_areas and user_focus_areas:
            s += 2 * len(user_focus_areas.intersection(set(ex.body_areas)))
        if ex.id in recent_exercise_ids:
            s -= 10
        return s

    return sorted(candidates, key=score, reverse=True)[:limit]


def get_recommended_brain_games(db: Session, user_id: uuid.UUID, limit: int = 1) -> list[BrainGame]:
    quiz = (
        db.query(QuizResult)
        .filter(QuizResult.user_id == user_id)
        .order_by(QuizResult.created_at.desc())
        .first()
    )

    allowed_difficulties = _allowed_difficulties(quiz)

    q = db.query(BrainGame).filter(BrainGame.is_active == True)
    if allowed_difficulties:
        q = q.filter(BrainGame.difficulty.in_(allowed_difficulties))

    candidates = q.all()

    recent_brain_game_ids = _recent_brain_game_ids(db, user_id)

    # Prioritize memory/cognitive types when user's goal is staying sharp
    priority_types: set[BrainGameType] = set()
    if quiz and quiz.success_goal == SuccessGoal.STAYING_SHARP:
        priority_types = {BrainGameType.MEMORY, BrainGameType.COGNITIVE}

    def score(bg: BrainGame) -> int:
        s = 0
        if bg.game_type in priority_types:
            s += 3
        if bg.id in recent_brain_game_ids:
            s -= 10
        return s

    return sorted(candidates, key=score, reverse=True)[:limit]


# ── Helpers ───────────────────────────────────────────────────────────────────

def _allowed_difficulties(quiz: QuizResult | None) -> list[DifficultyLevel]:
    """
    Maps activity_level → difficulty pool, then caps it by mobility_confidence.
    Both signals are required to unlock harder content.
    """
    if quiz is None:
        return []  # empty means no filter — return all

    if quiz.activity_level == ActivityLevel.JUST_STARTING:
        pool = [DifficultyLevel.BEGINNER]
    elif quiz.activity_level == ActivityLevel.COMFORTABLE_ROUTINE:
        pool = [DifficultyLevel.BEGINNER, DifficultyLevel.INTERMEDIATE]
    elif quiz.activity_level == ActivityLevel.READY_FOR_CHALLENGE:
        pool = [DifficultyLevel.BEGINNER, DifficultyLevel.INTERMEDIATE, DifficultyLevel.ADVANCED]
    else:
        return []

    # Confidence caps the pool
    if quiz.mobility_confidence == MobilityConfidence.TAKES_IT_SLOW:
        pool = [DifficultyLevel.BEGINNER]
    elif quiz.mobility_confidence == MobilityConfidence.MOSTLY_CONFIDENT:
        pool = [d for d in pool if d != DifficultyLevel.ADVANCED]
    # VERY_CONFIDENT: no cap

    return pool


def _allowed_exercise_types(quiz: QuizResult | None) -> list[ExerciseType] | None:
    """
    Seated users get stretching only; aided users skip high-fall-risk types.
    Returns None when no filter should be applied.
    """
    if quiz is None or quiz.mobility is None:
        return None

    if quiz.mobility == Mobility.MOSTLY_SEATED:
        return [ExerciseType.STRETCHING]

    if quiz.mobility == Mobility.AIDED:
        return [ExerciseType.PHYSICAL, ExerciseType.STRETCHING, ExerciseType.BALANCE]

    return None  # INDEPENDENT: all types


def _recent_exercise_ids(db: Session, user_id: uuid.UUID) -> set[uuid.UUID]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=7)
    rows = (
        db.query(Stride.exercise_id)
        .filter(
            Stride.user_id == user_id,
            Stride.exercise_id.isnot(None),
            Stride.completed_at >= cutoff,
        )
        .all()
    )
    return {row.exercise_id for row in rows}


def _recent_brain_game_ids(db: Session, user_id: uuid.UUID) -> set[uuid.UUID]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=7)
    rows = (
        db.query(Stride.brain_game_id)
        .filter(
            Stride.user_id == user_id,
            Stride.brain_game_id.isnot(None),
            Stride.completed_at >= cutoff,
        )
        .all()
    )
    return {row.brain_game_id for row in rows}
