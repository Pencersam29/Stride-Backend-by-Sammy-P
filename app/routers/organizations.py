import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import get_current_user, get_current_admin, require_site_admin_write
from ..models.organization import Organization
from ..models.admin import Admin
from ..schemas.organization import OrganizationCreate, OrganizationUpdate, OrganizationResponse, OrganizationListResponse

router = APIRouter(prefix="/organizations", tags=["Organizations"])


@router.get("", response_model=OrganizationListResponse, summary="List organizations (admin)")
def list_organizations(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    q = db.query(Organization).filter(Organization.deleted_at.is_(None))
    total = q.count()
    items = q.offset(skip).limit(limit).all()
    return OrganizationListResponse(items=[OrganizationResponse.model_validate(o) for o in items], total=total)


@router.post("", response_model=OrganizationResponse, status_code=201, summary="Create organization (admin)")
def create_organization(
    body: OrganizationCreate,
    admin: Admin = Depends(require_site_admin_write),
    db: Session = Depends(get_db),
):
    org = Organization(
        name=body.name,
        total_seats=body.total_seats,
        stripe_customer_id=body.stripe_customer_id,
        settings=body.settings or {},
    )
    db.add(org)
    db.commit()
    db.refresh(org)
    return OrganizationResponse.model_validate(org)


@router.get("/me", response_model=OrganizationResponse, summary="Get my organization (provider/client)")
def get_my_organization(
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not current_user.organization_id:
        raise HTTPException(status_code=404, detail="Not part of an organization")
    org = db.query(Organization).filter(Organization.id == current_user.organization_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    return OrganizationResponse.model_validate(org)


@router.get("/{org_id}", response_model=OrganizationResponse, summary="Get organization by ID")
def get_organization(
    org_id: uuid.UUID,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    org = db.query(Organization).filter(Organization.id == org_id, Organization.deleted_at.is_(None)).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    # Users can only read their own org; admins handled via separate admin dep
    if str(current_user.organization_id) != str(org_id):
        raise HTTPException(status_code=403, detail="Access denied")
    return OrganizationResponse.model_validate(org)


@router.patch("/{org_id}", response_model=OrganizationResponse, summary="Update organization")
def update_organization(
    org_id: uuid.UUID,
    body: OrganizationUpdate,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from ..models.user import ProviderRoleEnum
    org = db.query(Organization).filter(Organization.id == org_id, Organization.deleted_at.is_(None)).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    # Must be org admin or site admin
    if str(current_user.organization_id) != str(org_id):
        raise HTTPException(status_code=403, detail="Access denied")
    roles = {pr.role for pr in current_user.provider_roles}
    if ProviderRoleEnum.ADMIN not in roles:
        raise HTTPException(status_code=403, detail="Organization admin role required")

    if body.name is not None:
        org.name = body.name
    if body.total_seats is not None:
        org.total_seats = body.total_seats
    if body.status is not None:
        org.status = body.status
    if body.settings is not None:
        org.settings = body.settings

    db.commit()
    db.refresh(org)
    return OrganizationResponse.model_validate(org)


@router.delete("/{org_id}", status_code=204, summary="Soft-delete organization (admin)")
def delete_organization(
    org_id: uuid.UUID,
    admin: Admin = Depends(require_site_admin_write),
    db: Session = Depends(get_db),
):
    from datetime import datetime, timezone
    org = db.query(Organization).filter(Organization.id == org_id, Organization.deleted_at.is_(None)).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    org.deleted_at = datetime.now(timezone.utc)
    org.status = "deleted"
    db.commit()
