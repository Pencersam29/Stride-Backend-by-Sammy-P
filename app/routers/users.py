import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import (
    get_current_user, get_current_admin, require_org_admin_or_manager,
    require_site_admin_write,
)
from ..services.family_sharing import teardown_user_connections
from ..models.user import User, UserType, UserStatus, ProviderRole as ProviderRoleModel, ProviderRoleEnum, FamilyLink
from ..models.admin import Admin
from ..models.compliance import AuditLog, ActorType
from ..models.assignment import Assignment, AssignmentStatus
from ..schemas.user import UserCreate, UserUpdate, UserResponse, UserListResponse, FamilyLinkCreate, FamilyLinkResponse
from ..schemas.health_assessment import HealthScoreCreate, HealthScoreResponse, HealthScoreFamilyResponse

router = APIRouter(prefix="/users", tags=["Users"])


def _build_user_response(user: User) -> UserResponse:
    return UserResponse.model_validate(user)


@router.get("", response_model=UserListResponse, summary="List users (admin or manager)")
def list_users(
    division_id: uuid.UUID = Query(None),
    user_type: UserType = Query(None),
    status: UserStatus = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = {pr.role for pr in current_user.provider_roles}
    if not roles.intersection({ProviderRoleEnum.ADMIN, ProviderRoleEnum.MANAGER}):
        raise HTTPException(status_code=403, detail="Manager or org admin role required")

    q = db.query(User).filter(User.deleted_at.is_(None))
    org_id = current_user.organization_id
    if org_id:
        q = q.filter(User.organization_id == org_id)
    if division_id:
        q = q.filter(User.division_id == division_id)
    if user_type:
        q = q.filter(User.user_type == user_type)
    if status:
        q = q.filter(User.status == status)

    total = q.count()
    items = q.offset(skip).limit(limit).all()
    return UserListResponse(items=[_build_user_response(u) for u in items], total=total)


@router.post("", response_model=UserResponse, status_code=201, summary="Create user (admin/manager)")
def create_user(
    body: UserCreate,
    current_user=Depends(require_org_admin_or_manager),
    db: Session = Depends(get_db),
):
    if body.email and db.query(User).filter(User.email == body.email.lower()).first():
        raise HTTPException(status_code=409, detail="Email already exists")
    if body.phone and db.query(User).filter(User.phone == body.phone).first():
        raise HTTPException(status_code=409, detail="Phone number already exists")
    if not body.email and not body.phone:
        raise HTTPException(status_code=400, detail="Either email or phone is required")

    if body.division_id:
        from ..models.division import Division
        division = db.query(Division).filter(Division.id == body.division_id).first()
        if not division or division.organization_id != current_user.organization_id:
            raise HTTPException(status_code=404, detail="Division not found")

    user = User(
        email=body.email.lower() if body.email else None,
        phone=body.phone or None,
        name=body.name,
        user_type=body.user_type,
        organization_id=current_user.organization_id,
        division_id=body.division_id,
        status=UserStatus.ACTIVE,
        date_of_birth=body.date_of_birth,
    )
    db.add(user)
    db.flush()

    if body.user_type == UserType.PROVIDER and body.provider_roles:
        for role in body.provider_roles:
            db.add(ProviderRoleModel(user_id=user.id, role=role))

    db.commit()
    db.refresh(user)
    return _build_user_response(user)


@router.get("/me", response_model=UserResponse, summary="Get current user profile")
def get_me(current_user=Depends(get_current_user)):
    return _build_user_response(current_user)


@router.patch("/me", response_model=UserResponse, summary="Update current user profile")
def update_me(
    body: UserUpdate,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if body.name is not None:
        current_user.name = body.name
    if body.avatar_url is not None:
        current_user.avatar_url = body.avatar_url
    if body.bio is not None:
        current_user.bio = body.bio
    if body.notification_preference is not None:
        current_user.notification_preference = body.notification_preference
    db.add(AuditLog(
        actor_id=current_user.id, actor_type=ActorType.USER,
        action="update_profile", resource_type="user", resource_id=current_user.id,
        created_at=datetime.now(timezone.utc),
    ))
    db.commit()
    db.refresh(current_user)
    return _build_user_response(current_user)


@router.get("/{user_id}", response_model=UserResponse, summary="Get user by ID")
def get_user(
    user_id: uuid.UUID,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if str(current_user.id) == str(user_id):
        return _build_user_response(current_user)

    roles = {pr.role for pr in current_user.provider_roles}
    if not roles.intersection({ProviderRoleEnum.ADMIN, ProviderRoleEnum.MANAGER, ProviderRoleEnum.PSW, ProviderRoleEnum.LW}):
        raise HTTPException(status_code=403, detail="Access denied")

    user = db.query(User).filter(User.id == user_id, User.deleted_at.is_(None)).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if str(user.organization_id) != str(current_user.organization_id):
        raise HTTPException(status_code=403, detail="Access denied")
    return _build_user_response(user)


@router.patch("/{user_id}", response_model=UserResponse, summary="Update user (admin/manager)")
def update_user(
    user_id: uuid.UUID,
    body: UserUpdate,
    current_user=Depends(require_org_admin_or_manager),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id, User.deleted_at.is_(None)).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if str(user.organization_id) != str(current_user.organization_id):
        raise HTTPException(status_code=403, detail="Access denied")

    if body.name is not None:
        user.name = body.name
    if body.status is not None:
        user.status = body.status
    if body.division_id is not None:
        user.division_id = body.division_id
    if body.avatar_url is not None:
        user.avatar_url = body.avatar_url
    if body.bio is not None:
        user.bio = body.bio
    if body.notification_preference is not None:
        user.notification_preference = body.notification_preference
    if body.provider_roles is not None and user.user_type == UserType.PROVIDER:
        db.query(ProviderRoleModel).filter(ProviderRoleModel.user_id == user_id).delete()
        for role in body.provider_roles:
            db.add(ProviderRoleModel(user_id=user.id, role=role))

    db.add(AuditLog(
        actor_id=current_user.id, actor_type=ActorType.USER,
        action="admin_update_user", resource_type="user", resource_id=user_id,
        created_at=datetime.now(timezone.utc),
    ))
    db.commit()
    db.refresh(user)
    return _build_user_response(user)


@router.delete("/{user_id}", status_code=204, summary="Soft-delete user")
def delete_user(
    user_id: uuid.UUID,
    current_user=Depends(require_org_admin_or_manager),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id, User.deleted_at.is_(None)).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if str(user.organization_id) != str(current_user.organization_id):
        raise HTTPException(status_code=403, detail="Access denied")

    from ..models.assignment import Assignment, AssignmentStatus
    active = db.query(Assignment).filter(
        ((Assignment.client_id == user_id) | (Assignment.provider_id == user_id)),
        Assignment.status == AssignmentStatus.ACTIVE,
    ).count()
    if active > 0:
        raise HTTPException(status_code=409, detail="User has active assignments")

    teardown_user_connections(db, user_id, user.name)
    user.deleted_at = datetime.now(timezone.utc)
    user.status = UserStatus.DELETED
    db.commit()


# ── Family links ─────────────────────────────────────────────────────────────

@router.post("/me/family-links", response_model=FamilyLinkResponse, status_code=201,
             summary="Link a family member to a client")
def create_family_link(
    body: FamilyLinkCreate,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from ..models.user import FamilyLink, UserType as UT
    # Only managers/org admins can create family links
    roles = {pr.role for pr in current_user.provider_roles}
    if not roles.intersection({ProviderRoleEnum.ADMIN, ProviderRoleEnum.MANAGER}):
        raise HTTPException(status_code=403, detail="Manager or org admin required")

    client = db.query(User).filter(User.id == body.client_id).first()
    if not client or client.user_type != UT.CLIENT:
        raise HTTPException(status_code=404, detail="Client not found")

    link = FamilyLink(
        family_member_id=current_user.id,
        client_id=body.client_id,
        invited_by=current_user.id,
    )
    db.add(link)
    db.add(AuditLog(
        actor_id=current_user.id, actor_type=ActorType.USER,
        action="create_family_link", resource_type="family_link",
        resource_id=body.client_id,
        created_at=datetime.now(timezone.utc),
    ))
    db.commit()
    db.refresh(link)
    return FamilyLinkResponse.model_validate(link)


# ── Shared access helpers ─────────────────────────────────────────────────────

def _is_family_portal_member(db: Session, viewer_id: uuid.UUID, client_id: uuid.UUID) -> bool:
    """True if viewer has family portal access to client via FamilyConnection OR FamilyLink."""
    from ..models.family_sharing import FamilyConnection, ConnectionStatus
    connection = db.query(FamilyConnection).filter(
        FamilyConnection.sharer_user_id == client_id,
        FamilyConnection.follower_user_id == viewer_id,
        FamilyConnection.status == ConnectionStatus.ACTIVE,
    ).first()
    if connection:
        return True
    link = db.query(FamilyLink).filter(
        FamilyLink.client_id == client_id,
        FamilyLink.family_member_id == viewer_id,
    ).first()
    return link is not None


def _assert_client_data_access(
    db: Session, viewer, client_id: uuid.UUID
) -> bool:
    """Check access to a client's data. Returns True if viewer is a family portal member
    (response must be filtered); raises 403 otherwise. Allows: self, PSW/LW (assigned),
    ADMIN/MANAGER (same org), family portal members (both relationship types)."""
    if str(viewer.id) == str(client_id):
        return False  # self — full access

    roles = {pr.role for pr in viewer.provider_roles}
    if roles.intersection({ProviderRoleEnum.ADMIN, ProviderRoleEnum.MANAGER}):
        client = db.query(User).filter(User.id == client_id, User.deleted_at.is_(None)).first()
        if client and str(client.organization_id) == str(viewer.organization_id):
            return False  # org role — full access
        raise HTTPException(status_code=403, detail="Access denied")

    if roles.intersection({ProviderRoleEnum.PSW, ProviderRoleEnum.LW}):
        assigned = db.query(Assignment).filter(
            Assignment.provider_id == viewer.id,
            Assignment.client_id == client_id,
            Assignment.status == AssignmentStatus.ACTIVE,
        ).first()
        if assigned:
            return False  # caregiver — full access
        raise HTTPException(status_code=403, detail="Not assigned to this client")

    if viewer.user_type == UserType.FAMILY_MEMBER:
        if _is_family_portal_member(db, viewer.id, client_id):
            return True  # family portal — restricted response
        raise HTTPException(status_code=403, detail="Access denied")

    raise HTTPException(status_code=403, detail="Access denied")


# ── Health assessment scores ───────────────────────────────────────────────────

@router.post("/{user_id}/health-scores", response_model=HealthScoreResponse, status_code=201,
             summary="Record a new health assessment score")
def add_health_score(
    user_id: uuid.UUID,
    body: HealthScoreCreate,
    request: Request,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    is_family = _assert_client_data_access(db, current_user, user_id)
    if is_family:
        raise HTTPException(status_code=403, detail="Family portal members cannot add health scores")

    from ..models.health_assessment import HealthAssessmentScore
    now = datetime.now(timezone.utc)
    recorded_by = None if str(current_user.id) == str(user_id) else current_user.id

    score = HealthAssessmentScore(
        user_id=user_id,
        score_type=body.score_type,
        score_value=body.score_value,
        recorded_at=now,
        recorded_by=recorded_by,
        notes=body.notes,
    )
    db.add(score)
    db.flush()

    db.add(AuditLog(
        actor_id=current_user.id,
        actor_type=ActorType.USER,
        action="add_health_assessment_score",
        resource_type="health_assessment_scores",
        resource_id=score.id,
        details={
            "score_type": body.score_type,
            "score_value": body.score_value,
            "recorded_for": str(user_id),
        },
        created_at=now,
    ))
    db.commit()
    db.refresh(score)
    return HealthScoreResponse.model_validate(score)


@router.get("/{user_id}/health-scores",
            summary="Get health assessment score history")
def get_health_scores(
    user_id: uuid.UUID,
    score_type: str = Query(None),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    is_family = _assert_client_data_access(db, current_user, user_id)

    from ..models.health_assessment import HealthAssessmentScore
    q = (
        db.query(HealthAssessmentScore)
        .filter(HealthAssessmentScore.user_id == user_id)
    )
    if score_type:
        q = q.filter(HealthAssessmentScore.score_type == score_type)
    scores = q.order_by(HealthAssessmentScore.recorded_at.asc()).all()

    if is_family:
        from ..schemas.health_assessment import HealthScoreFamilyResponse
        return [HealthScoreFamilyResponse.model_validate(s) for s in scores]
    return [HealthScoreResponse.model_validate(s) for s in scores]


# ── Stride events ─────────────────────────────────────────────────────────────

@router.get("/{user_id}/stride-events",
            summary="Get stride event history")
def get_stride_events(
    user_id: uuid.UUID,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    is_family = _assert_client_data_access(db, current_user, user_id)

    from ..models.stride import StrideEvent
    from ..schemas.stride import StrideEventResponse, StrideEventFamilyResponse
    events = (
        db.query(StrideEvent)
        .filter(StrideEvent.user_id == user_id)
        .order_by(StrideEvent.occurred_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    if is_family:
        return [StrideEventFamilyResponse.model_validate(e) for e in events]
    return [StrideEventResponse.model_validate(e) for e in events]
