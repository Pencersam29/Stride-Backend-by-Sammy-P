import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import get_current_user
from ..models.quiz import QuizResult
from ..models.user import User, UserType, ProviderRoleEnum
from ..models.assignment import Assignment, AssignmentStatus
from ..models.compliance import AuditLog, ActorType
from ..schemas.quiz import QuizResultCreate, QuizResultResponse
from datetime import datetime, timezone

router = APIRouter(prefix="/quiz", tags=["Quiz"])


@router.post("/me", response_model=QuizResultResponse, status_code=201, summary="Submit onboarding quiz")
def submit_quiz(
    body: QuizResultCreate,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.user_type != UserType.CLIENT:
        raise HTTPException(status_code=403, detail="Only clients can submit quiz responses")

    result = QuizResult(user_id=current_user.id, **body.model_dump())
    db.add(result)

    db.add(AuditLog(
        actor_id=current_user.id, actor_type=ActorType.USER,
        action="submit_quiz", resource_type="quiz_result",
        created_at=datetime.now(timezone.utc),
    ))
    db.commit()
    db.refresh(result)
    return QuizResultResponse.model_validate(result)


@router.get("/me", response_model=list[QuizResultResponse], summary="Get my quiz results")
def get_my_quiz(
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.user_type != UserType.CLIENT:
        raise HTTPException(status_code=403, detail="Clients only")
    results = db.query(QuizResult).filter(QuizResult.user_id == current_user.id).all()
    return [QuizResultResponse.model_validate(r) for r in results]


@router.get("/user/{user_id}", response_model=list[QuizResultResponse],
            summary="Get quiz responses for an assigned client (manager/admin/caregiver)")
def get_user_quiz(
    user_id: uuid.UUID,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _assert_quiz_read_access(db, current_user, user_id)
    db.add(AuditLog(
        actor_id=current_user.id, actor_type=ActorType.USER,
        action="read_quiz_results", resource_type="quiz_result",
        resource_id=user_id, created_at=datetime.now(timezone.utc),
    ))
    results = db.query(QuizResult).filter(QuizResult.user_id == user_id).all()
    return [QuizResultResponse.model_validate(r) for r in results]


@router.post("/user/{user_id}", response_model=QuizResultResponse, status_code=201,
             summary="Submit quiz response on behalf of an assigned client (caregiver/manager/admin)")
def submit_quiz_for_client(
    user_id: uuid.UUID,
    body: QuizResultCreate,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _assert_quiz_write_access(db, current_user, user_id)
    result = QuizResult(user_id=user_id, **body.model_dump())
    db.add(result)
    db.add(AuditLog(
        actor_id=current_user.id, actor_type=ActorType.USER,
        action="submit_quiz_for_client", resource_type="quiz_result",
        resource_id=user_id, created_at=datetime.now(timezone.utc),
        details={"submitted_by": str(current_user.id)},
    ))
    db.commit()
    db.refresh(result)
    return QuizResultResponse.model_validate(result)


# ── Access guards ─────────────────────────────────────────────────────────────

def _assert_quiz_read_access(db: Session, viewer, client_id: uuid.UUID) -> None:
    """Grants read access to ADMIN/MANAGER (org-scoped) and PSW/LW (assignment-scoped).
    Family members are always blocked."""
    if viewer.user_type == UserType.FAMILY_MEMBER:
        raise HTTPException(status_code=403, detail="Access denied")
    roles = {pr.role for pr in viewer.provider_roles}
    if roles.intersection({ProviderRoleEnum.ADMIN, ProviderRoleEnum.MANAGER}):
        _assert_same_org(db, viewer, client_id)
        return
    if roles.intersection({ProviderRoleEnum.PSW, ProviderRoleEnum.LW}):
        _assert_assigned(db, viewer.id, client_id)
        return
    raise HTTPException(status_code=403, detail="Access denied")


def _assert_quiz_write_access(db: Session, actor, client_id: uuid.UUID) -> None:
    """Grants write access to ADMIN/MANAGER (org-scoped) and PSW/LW (assignment-scoped).
    Timestamps are server-set; backdating is not possible via this endpoint."""
    roles = {pr.role for pr in actor.provider_roles}
    if roles.intersection({ProviderRoleEnum.ADMIN, ProviderRoleEnum.MANAGER}):
        _assert_same_org(db, actor, client_id)
        return
    if roles.intersection({ProviderRoleEnum.PSW, ProviderRoleEnum.LW}):
        _assert_assigned(db, actor.id, client_id)
        return
    raise HTTPException(status_code=403, detail="Access denied")


def _assert_same_org(db: Session, actor, client_id: uuid.UUID) -> None:
    client = db.query(User).filter(User.id == client_id, User.deleted_at.is_(None)).first()
    if not client or str(client.organization_id) != str(actor.organization_id):
        raise HTTPException(status_code=403, detail="Access denied")


def _assert_assigned(db: Session, provider_id: uuid.UUID, client_id: uuid.UUID) -> None:
    assigned = db.query(Assignment).filter(
        Assignment.provider_id == provider_id,
        Assignment.client_id == client_id,
        Assignment.status == AssignmentStatus.ACTIVE,
    ).first()
    if not assigned:
        raise HTTPException(status_code=403, detail="Not assigned to this client")
