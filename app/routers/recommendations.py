from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import require_client
from ..schemas.content import ExerciseResponse, BrainGameResponse
from ..services.recommendations import get_recommended_exercises, get_recommended_brain_games

router = APIRouter(prefix="/recommendations", tags=["Recommendations"])


class RecommendationsResponse(BaseModel):
    exercises: list[ExerciseResponse]
    brain_games: list[BrainGameResponse]


@router.get("", response_model=RecommendationsResponse, summary="Get personalised exercise and brain game recommendations")
def recommendations(
    exercise_limit: int = Query(5, ge=1, le=20),
    brain_game_limit: int = Query(1, ge=1, le=5),
    current_user=Depends(require_client),
    db: Session = Depends(get_db),
):
    exercises = get_recommended_exercises(db, current_user.id, limit=exercise_limit)
    brain_games = get_recommended_brain_games(db, current_user.id, limit=brain_game_limit)
    return RecommendationsResponse(
        exercises=[ExerciseResponse.model_validate(e) for e in exercises],
        brain_games=[BrainGameResponse.model_validate(bg) for bg in brain_games],
    )
