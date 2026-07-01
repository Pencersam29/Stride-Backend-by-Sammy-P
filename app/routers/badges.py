import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..dependencies import get_current_user, require_site_admin_write
from ..models.gamification import Badge, UserBadge
from ..schemas.gamification import BadgeCreate, BadgeResponse, UserBadgeResponse

router = APIRouter(prefix="/badges", tags=["Badges"])


@router.get("", response_model=list[BadgeResponse], summary="List all badge definitions")
def list_badges(
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    badges = db.query(Badge).filter(Badge.is_active == True).all()
    return [BadgeResponse.model_validate(b) for b in badges]


@router.post("", response_model=BadgeResponse, status_code=201, summary="Create badge definition (admin)")
def create_badge(
    body: BadgeCreate,
    admin=Depends(require_site_admin_write),
    db: Session = Depends(get_db),
):
    badge = Badge(**body.model_dump())
    db.add(badge)
    db.commit()
    db.refresh(badge)
    return BadgeResponse.model_validate(badge)


@router.get("/me", response_model=list[UserBadgeResponse], summary="Get my earned badges")
def get_my_badges(
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    badges = (
        db.query(UserBadge)
        .options(joinedload(UserBadge.badge))
        .filter(UserBadge.user_id == current_user.id)
        .all()
    )
    return [UserBadgeResponse.model_validate(b) for b in badges]


@router.get("/user/{user_id}", response_model=list[UserBadgeResponse], summary="Get user's earned badges")
def get_user_badges(
    user_id: uuid.UUID,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    badges = (
        db.query(UserBadge)
        .options(joinedload(UserBadge.badge))
        .filter(UserBadge.user_id == user_id)
        .all()
    )
    return [UserBadgeResponse.model_validate(b) for b in badges]
