import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..dependencies import get_current_user, require_site_admin_write
from ..models.content import Exercise
from ..models.user import UserType
from ..schemas.content import ExerciseCreate, ExerciseUpdate, ExerciseResponse, ExerciseListResponse, ExerciseVideoResponse
from ..services.video import generate_video_url

router = APIRouter(prefix="/exercises", tags=["Exercises"])


def _require_non_family(user) -> None:
    """Family portal users may not access exercise content directly."""
    if user.user_type == UserType.FAMILY_MEMBER:
        raise HTTPException(status_code=403, detail="Access denied")


@router.get("", response_model=ExerciseListResponse, summary="List exercises")
def list_exercises(
    is_active: bool = Query(True),
    exercise_type: str = Query(None),
    difficulty: str = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_non_family(current_user)
    q = db.query(Exercise)
    if is_active is not None:
        q = q.filter(Exercise.is_active == is_active)
    if exercise_type:
        q = q.filter(Exercise.exercise_type == exercise_type)
    if difficulty:
        q = q.filter(Exercise.difficulty == difficulty)
    total = q.count()
    items = q.offset(skip).limit(limit).all()
    return ExerciseListResponse(items=[ExerciseResponse.model_validate(e) for e in items], total=total)


@router.post("", response_model=ExerciseResponse, status_code=201, summary="Create exercise (admin)")
def create_exercise(
    body: ExerciseCreate,
    admin=Depends(require_site_admin_write),
    db: Session = Depends(get_db),
):
    exercise = Exercise(**body.model_dump(), created_by=admin.id)
    db.add(exercise)
    db.commit()
    db.refresh(exercise)
    return ExerciseResponse.model_validate(exercise)


@router.get("/{exercise_id}", response_model=ExerciseResponse, summary="Get exercise by ID")
def get_exercise(
    exercise_id: uuid.UUID,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_non_family(current_user)
    exercise = db.query(Exercise).filter(Exercise.id == exercise_id).first()
    if not exercise:
        raise HTTPException(status_code=404, detail="Exercise not found")
    return ExerciseResponse.model_validate(exercise)


@router.patch("/{exercise_id}", response_model=ExerciseResponse, summary="Update exercise (admin)")
def update_exercise(
    exercise_id: uuid.UUID,
    body: ExerciseUpdate,
    admin=Depends(require_site_admin_write),
    db: Session = Depends(get_db),
):
    exercise = db.query(Exercise).filter(Exercise.id == exercise_id).first()
    if not exercise:
        raise HTTPException(status_code=404, detail="Exercise not found")
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(exercise, field, value)
    db.commit()
    db.refresh(exercise)
    return ExerciseResponse.model_validate(exercise)


@router.get("/{exercise_id}/video", response_model=ExerciseVideoResponse, summary="Get presigned video URL")
def get_exercise_video(
    exercise_id: uuid.UUID,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_non_family(current_user)
    exercise = db.query(Exercise).filter(Exercise.id == exercise_id).first()
    if not exercise:
        raise HTTPException(status_code=404, detail="Exercise not found")
    if not exercise.video_s3_key:
        raise HTTPException(status_code=404, detail="No video available for this exercise")
    if not settings.CLOUDFRONT_DOMAIN or not settings.CLOUDFRONT_KEY_PAIR_ID or not settings.CLOUDFRONT_PRIVATE_KEY:
        raise HTTPException(status_code=503, detail="Video delivery not configured")
    url = generate_video_url(exercise.video_s3_key)
    return ExerciseVideoResponse(
        exercise_id=exercise.id,
        url=url,
        expires_in_seconds=settings.VIDEO_URL_EXPIRY_SECONDS,
    )


@router.delete("/{exercise_id}", status_code=204, summary="Deactivate exercise (admin)")
def delete_exercise(
    exercise_id: uuid.UUID,
    admin=Depends(require_site_admin_write),
    db: Session = Depends(get_db),
):
    exercise = db.query(Exercise).filter(Exercise.id == exercise_id).first()
    if not exercise:
        raise HTTPException(status_code=404, detail="Exercise not found")
    exercise.is_active = False
    db.commit()
