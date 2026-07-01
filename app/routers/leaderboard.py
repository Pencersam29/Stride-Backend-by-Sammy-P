import uuid
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..dependencies import get_current_user
from ..models.stride import UserProgress, Stage
from ..models.user import User
from ..schemas.gamification import LeaderboardEntry, LeaderboardResponse

router = APIRouter(prefix="/leaderboard", tags=["Leaderboard"])


@router.get("", response_model=LeaderboardResponse, summary="Global leaderboard (top by total points)")
def get_global_leaderboard(
    limit: int = Query(50, ge=1, le=200),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(UserProgress, User, Stage)
        .join(User, UserProgress.user_id == User.id)
        .outerjoin(Stage, UserProgress.current_stage_id == Stage.id)
        .filter(User.deleted_at.is_(None))
        .order_by(UserProgress.total_points.desc(), UserProgress.current_streak.desc())
        .limit(limit)
        .all()
    )
    entries = [
        LeaderboardEntry(
            rank=i + 1,
            user_id=progress.user_id,
            name=user.name,
            avatar_url=user.avatar_url,
            total_points=progress.total_points,
            current_streak=progress.current_streak,
            current_level=progress.current_level,
            stage_name=stage.name if stage else None,
        )
        for i, (progress, user, stage) in enumerate(rows)
    ]
    return LeaderboardResponse(entries=entries, total=len(entries), scope="global")


@router.get("/org/{org_id}", response_model=LeaderboardResponse, summary="Org leaderboard")
def get_org_leaderboard(
    org_id: uuid.UUID,
    limit: int = Query(50, ge=1, le=200),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(UserProgress, User, Stage)
        .join(User, UserProgress.user_id == User.id)
        .outerjoin(Stage, UserProgress.current_stage_id == Stage.id)
        .filter(User.organization_id == org_id, User.deleted_at.is_(None))
        .order_by(UserProgress.total_points.desc(), UserProgress.current_streak.desc())
        .limit(limit)
        .all()
    )
    entries = [
        LeaderboardEntry(
            rank=i + 1,
            user_id=progress.user_id,
            name=user.name,
            avatar_url=user.avatar_url,
            total_points=progress.total_points,
            current_streak=progress.current_streak,
            current_level=progress.current_level,
            stage_name=stage.name if stage else None,
        )
        for i, (progress, user, stage) in enumerate(rows)
    ]
    return LeaderboardResponse(entries=entries, total=len(entries), scope=str(org_id))
