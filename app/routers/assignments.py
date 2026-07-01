import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import get_current_user, require_org_admin_or_manager
from ..models.assignment import Assignment, AssignmentStatus
from ..models.user import User, UserType, ProviderRoleEnum
from ..models.division import Division
from ..models.compliance import AuditLog, ActorType
from ..schemas.assignment import AssignmentCreate, AssignmentUpdate, AssignmentResponse, AssignmentListResponse

router = APIRouter(prefix="/assignments", tags=["Assignments"])


@router.get("", response_model=AssignmentListResponse, summary="List assignments")
def list_assignments(
    division_id: uuid.UUID = Query(None),
    provider_id: uuid.UUID = Query(None),
    client_id: uuid.UUID = Query(None),
    status: AssignmentStatus = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = {pr.role for pr in current_user.provider_roles}
    q = db.query(Assignment)

    if ProviderRoleEnum.ADMIN in roles:
        # Org-wide visibility
        q = q.filter(Assignment.organization_id == current_user.organization_id)
    elif ProviderRoleEnum.MANAGER in roles:
        # Managers see only their own division
        q = q.filter(Assignment.division_id == current_user.division_id)
    elif ProviderRoleEnum.PSW in roles or ProviderRoleEnum.LW in roles:
        q = q.filter(Assignment.provider_id == current_user.id)
    elif current_user.user_type == UserType.CLIENT:
        q = q.filter(Assignment.client_id == current_user.id)
    else:
        raise HTTPException(status_code=403, detail="Access denied")

    if division_id:
        q = q.filter(Assignment.division_id == division_id)
    if provider_id:
        q = q.filter(Assignment.provider_id == provider_id)
    if client_id:
        q = q.filter(Assignment.client_id == client_id)
    if status:
        q = q.filter(Assignment.status == status)

    total = q.count()
    items = q.offset(skip).limit(limit).all()
    return AssignmentListResponse(items=[AssignmentResponse.model_validate(a) for a in items], total=total)


@router.post("", response_model=AssignmentResponse, status_code=201, summary="Create assignment")
def create_assignment(
    body: AssignmentCreate,
    current_user=Depends(require_org_admin_or_manager),
    db: Session = Depends(get_db),
):
    client = db.query(User).filter(User.id == body.client_id).first()
    provider = db.query(User).filter(User.id == body.provider_id).first()
    division = db.query(Division).filter(Division.id == body.division_id).first()

    if not client or client.user_type != UserType.CLIENT:
        raise HTTPException(status_code=400, detail="Invalid client")
    if not provider or provider.user_type != UserType.PROVIDER:
        raise HTTPException(status_code=400, detail="Invalid provider")
    if not division:
        raise HTTPException(status_code=400, detail="Division not found")
    if division.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Access denied")
    if client.division_id != body.division_id:
        raise HTTPException(status_code=400, detail="Client does not belong to the specified division")
    if provider.division_id != body.division_id:
        raise HTTPException(status_code=400, detail="Provider does not belong to the specified division")

    provider_roles = {pr.role for pr in provider.provider_roles}
    if not provider_roles.intersection({ProviderRoleEnum.PSW, ProviderRoleEnum.LW}):
        raise HTTPException(status_code=400, detail="Provider must have PSW or LW role")

    assignment = Assignment(
        client_id=body.client_id,
        provider_id=body.provider_id,
        division_id=body.division_id,
        organization_id=division.organization_id,
        assigned_by=current_user.id,
        assigned_at=datetime.now(timezone.utc),
    )
    db.add(assignment)
    db.flush()
    db.add(AuditLog(
        actor_id=current_user.id, actor_type=ActorType.USER,
        action="create_assignment", resource_type="assignment", resource_id=assignment.id,
        details={"client_id": str(body.client_id), "provider_id": str(body.provider_id)},
        created_at=datetime.now(timezone.utc),
    ))
    db.commit()
    db.refresh(assignment)
    return AssignmentResponse.model_validate(assignment)


@router.get("/{assignment_id}", response_model=AssignmentResponse, summary="Get assignment")
def get_assignment(
    assignment_id: uuid.UUID,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
    # Allow provider, client involved, or managers/admins of same org
    roles = {pr.role for pr in current_user.provider_roles}
    is_involved = str(assignment.provider_id) == str(current_user.id) or str(assignment.client_id) == str(current_user.id)
    is_manager = roles.intersection({ProviderRoleEnum.ADMIN, ProviderRoleEnum.MANAGER})
    if not is_involved and not is_manager:
        raise HTTPException(status_code=403, detail="Access denied")
    return AssignmentResponse.model_validate(assignment)


@router.patch("/{assignment_id}", response_model=AssignmentResponse, summary="Update assignment")
def update_assignment(
    assignment_id: uuid.UUID,
    body: AssignmentUpdate,
    current_user=Depends(require_org_admin_or_manager),
    db: Session = Depends(get_db),
):
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
    if str(assignment.organization_id) != str(current_user.organization_id):
        raise HTTPException(status_code=403, detail="Access denied")

    if body.status is not None:
        assignment.status = body.status

    db.add(AuditLog(
        actor_id=current_user.id, actor_type=ActorType.USER,
        action="update_assignment", resource_type="assignment", resource_id=assignment_id,
        details={k: v for k, v in body.model_dump().items() if v is not None},
        created_at=datetime.now(timezone.utc),
    ))
    db.commit()
    db.refresh(assignment)
    return AssignmentResponse.model_validate(assignment)


@router.delete("/{assignment_id}", status_code=204, summary="Delete assignment")
def delete_assignment(
    assignment_id: uuid.UUID,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
    roles = {pr.role for pr in current_user.provider_roles}
    is_own = str(assignment.provider_id) == str(current_user.id)
    is_manager = roles.intersection({ProviderRoleEnum.ADMIN, ProviderRoleEnum.MANAGER})
    if not is_own and not is_manager:
        raise HTTPException(status_code=403, detail="Access denied")
    db.add(AuditLog(
        actor_id=current_user.id, actor_type=ActorType.USER,
        action="delete_assignment", resource_type="assignment", resource_id=assignment_id,
        details={"client_id": str(assignment.client_id), "provider_id": str(assignment.provider_id)},
        created_at=datetime.now(timezone.utc),
    ))
    db.delete(assignment)
    db.commit()
