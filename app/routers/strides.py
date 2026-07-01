import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..dependencies import get_current_user
from ..models.stride import Stride, UserProgress
from ..models.user import User, UserType
from ..models.assignment import Assignment, AssignmentStatus
from ..schemas.stride import (
    StrideCreate, StrideResponse, StrideListResponse, StrideCompletionResult,
    UserProgressResponse,
)
from ..services.stride_engine import complete_stride

router = APIRouter(prefix="/strides", tags=["Strides"])


@router.post("", response_model=StrideCompletionResult, status_code=201, summary="Complete a Stride session")
def log_stride(
    body: StrideCreate,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.user_type != UserType.CLIENT:
        raise HTTPException(status_code=403, detail="Only clients can complete Strides")
    result = complete_stride(db, current_user.id, body)
    db.commit()
    return result


@router.get("", response_model=StrideListResponse, summary="List completed Strides")
def list_strides(
    user_id: uuid.UUID = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_id = user_id or current_user.id

    if str(target_id) != str(current_user.id):
        _assert_can_view_client(db, current_user, target_id)

    q = db.query(Stride).filter(Stride.user_id == target_id).order_by(Stride.completed_at.desc())
    total = q.count()
    items = q.offset(skip).limit(limit).all()
    return StrideListResponse(items=[StrideResponse.model_validate(s) for s in items], total=total)


@router.get("/progress", response_model=UserProgressResponse, summary="Get my progress")
def get_my_progress(
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    progress = (
        db.query(UserProgress)
        .options(joinedload(UserProgress.stage))
        .filter(UserProgress.user_id == current_user.id)
        .first()
    )
    if not progress:
        raise HTTPException(status_code=404, detail="No progress yet — complete your first Stride!")
    return UserProgressResponse.model_validate(progress)


@router.get("/progress/{user_id}", response_model=UserProgressResponse, summary="Get user progress (manager/PSW)")
def get_user_progress(
    user_id: uuid.UUID,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _assert_can_view_client(db, current_user, user_id)
    progress = (
        db.query(UserProgress)
        .options(joinedload(UserProgress.stage))
        .filter(UserProgress.user_id == user_id)
        .first()
    )
    if not progress:
        raise HTTPException(status_code=404, detail="No progress found")
    return UserProgressResponse.model_validate(progress)


def _assert_can_view_client(db: Session, viewer: User, client_id: uuid.UUID):
    """Allow: ADMIN/MANAGER (org-scoped), PSW/LW (assigned), family portal members (read-only)."""
    from ..models.user import ProviderRoleEnum
    roles = {pr.role for pr in viewer.provider_roles}
    if roles.intersection({ProviderRoleEnum.ADMIN, ProviderRoleEnum.MANAGER}):
        client = db.query(User).filter(User.id == client_id).first()
        if client and viewer.organization_id is not None and client.organization_id == viewer.organization_id:
            return
    if roles.intersection({ProviderRoleEnum.PSW, ProviderRoleEnum.LW}):
        assigned = db.query(Assignment).filter(
            Assignment.provider_id == viewer.id,
            Assignment.client_id == client_id,
            Assignment.status == AssignmentStatus.ACTIVE,
        ).first()
        if assigned:
            return
    if viewer.user_type == UserType.FAMILY_MEMBER:
        from ..routers.users import _is_family_portal_member
        if _is_family_portal_member(db, viewer.id, client_id):
            return
    raise HTTPException(status_code=403, detail="Access denied")
