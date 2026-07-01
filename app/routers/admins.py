import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import get_current_admin, require_site_admin_write
from ..models.admin import Admin, AdminPrivilege
from ..schemas.admin import AdminCreate, AdminUpdate, AdminResponse, AdminListResponse
from ..services.auth import hash_password

router = APIRouter(prefix="/admins", tags=["Admins"])


@router.get("", response_model=AdminListResponse, summary="List admins (admin)")
def list_admins(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    q = db.query(Admin)
    total = q.count()
    items = q.offset(skip).limit(limit).all()
    return AdminListResponse(items=[AdminResponse.model_validate(a) for a in items], total=total)


@router.post("", response_model=AdminResponse, status_code=201, summary="Create admin")
def create_admin(
    body: AdminCreate,
    admin: Admin = Depends(require_site_admin_write),
    db: Session = Depends(get_db),
):
    # Admins can only create admins at lower privilege (higher number)
    if body.privilege <= admin.privilege and not admin.is_super_admin():
        raise HTTPException(status_code=403, detail="Cannot create admin at equal or higher privilege")
    if db.query(Admin).filter(Admin.email == body.email.lower()).first():
        raise HTTPException(status_code=409, detail="Email already exists")

    new_admin = Admin(
        email=body.email.lower(),
        password_hash=hash_password(body.password),
        name=body.name,
        privilege=body.privilege,
        created_by=admin.id,
    )
    db.add(new_admin)
    db.commit()
    db.refresh(new_admin)
    return AdminResponse.model_validate(new_admin)


@router.get("/{admin_id}", response_model=AdminResponse, summary="Get admin by ID")
def get_admin(
    admin_id: uuid.UUID,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    target = db.query(Admin).filter(Admin.id == admin_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Admin not found")
    return AdminResponse.model_validate(target)


@router.patch("/{admin_id}", response_model=AdminResponse, summary="Update admin")
def update_admin(
    admin_id: uuid.UUID,
    body: AdminUpdate,
    admin: Admin = Depends(require_site_admin_write),
    db: Session = Depends(get_db),
):
    target = db.query(Admin).filter(Admin.id == admin_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Admin not found")
    if target.privilege <= admin.privilege and not admin.is_super_admin():
        raise HTTPException(status_code=403, detail="Cannot modify admin at equal or higher privilege")
    if body.privilege is not None and body.privilege <= admin.privilege and not admin.is_super_admin():
        raise HTTPException(status_code=403, detail="Cannot promote to equal or higher privilege")

    if body.name is not None:
        target.name = body.name
    if body.privilege is not None:
        target.privilege = body.privilege
    db.commit()
    db.refresh(target)
    return AdminResponse.model_validate(target)


@router.delete("/{admin_id}", status_code=204, summary="Delete admin")
def delete_admin(
    admin_id: uuid.UUID,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    if str(admin.id) == str(admin_id):
        raise HTTPException(status_code=400, detail="Cannot delete yourself")
    target = db.query(Admin).filter(Admin.id == admin_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Admin not found")
    if target.privilege <= admin.privilege and not admin.is_super_admin():
        raise HTTPException(status_code=403, detail="Insufficient privilege to delete this admin")
    db.delete(target)
    db.commit()
