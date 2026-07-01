import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import get_current_user, get_current_admin, require_site_admin_write, require_org_admin_or_manager
from ..models.division import Division
from ..models.user import ProviderRoleEnum
from ..schemas.division import DivisionCreate, DivisionUpdate, DivisionResponse, DivisionListResponse

router = APIRouter(prefix="/divisions", tags=["Divisions"])


@router.get("", response_model=DivisionListResponse, summary="List divisions")
def list_divisions(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Division).filter(Division.deleted_at.is_(None))
    q = q.filter(Division.organization_id == current_user.organization_id)
    total = q.count()
    items = q.offset(skip).limit(limit).all()
    return DivisionListResponse(items=[DivisionResponse.model_validate(d) for d in items], total=total)


@router.post("", response_model=DivisionResponse, status_code=201, summary="Create division")
def create_division(
    body: DivisionCreate,
    current_user=Depends(require_org_admin_or_manager),
    db: Session = Depends(get_db),
):
    division = Division(
        organization_id=current_user.organization_id,
        name=body.name,
        division_type=body.division_type,
        manager_id=body.manager_id,
        address_line1=body.address_line1,
        city=body.city,
        province=body.province,
        postal_code=body.postal_code,
        billing_contact_email=body.billing_contact_email,
        total_seats=body.total_seats,
        settings=body.settings or {},
    )
    db.add(division)
    db.commit()
    db.refresh(division)
    return DivisionResponse.model_validate(division)


@router.get("/{division_id}", response_model=DivisionResponse, summary="Get division by ID")
def get_division(
    division_id: uuid.UUID,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    division = db.query(Division).filter(Division.id == division_id, Division.deleted_at.is_(None)).first()
    if not division:
        raise HTTPException(status_code=404, detail="Division not found")
    if str(division.organization_id) != str(current_user.organization_id):
        raise HTTPException(status_code=403, detail="Access denied")
    return DivisionResponse.model_validate(division)


@router.patch("/{division_id}", response_model=DivisionResponse, summary="Update division")
def update_division(
    division_id: uuid.UUID,
    body: DivisionUpdate,
    current_user=Depends(require_org_admin_or_manager),
    db: Session = Depends(get_db),
):
    division = db.query(Division).filter(Division.id == division_id, Division.deleted_at.is_(None)).first()
    if not division:
        raise HTTPException(status_code=404, detail="Division not found")
    if str(division.organization_id) != str(current_user.organization_id):
        raise HTTPException(status_code=403, detail="Access denied")

    for field in ("name", "division_type", "manager_id", "status",
                  "address_line1", "city", "province", "postal_code",
                  "billing_contact_email", "total_seats", "settings"):
        value = getattr(body, field, None)
        if value is not None:
            setattr(division, field, value)

    db.commit()
    db.refresh(division)
    return DivisionResponse.model_validate(division)


@router.delete("/{division_id}", status_code=204, summary="Soft-delete division")
def delete_division(
    division_id: uuid.UUID,
    current_user=Depends(require_org_admin_or_manager),
    db: Session = Depends(get_db),
):
    from datetime import datetime, timezone
    division = db.query(Division).filter(Division.id == division_id, Division.deleted_at.is_(None)).first()
    if not division:
        raise HTTPException(status_code=404, detail="Division not found")
    if str(division.organization_id) != str(current_user.organization_id):
        raise HTTPException(status_code=403, detail="Access denied")

    from ..models.user import User, UserStatus
    active_count = db.query(User).filter(
        User.division_id == division_id,
        User.status == UserStatus.ACTIVE,
    ).count()
    if active_count > 0:
        raise HTTPException(status_code=409, detail="Cannot delete division with active users")

    division.deleted_at = datetime.now(timezone.utc)
    division.status = "deleted"
    db.commit()
