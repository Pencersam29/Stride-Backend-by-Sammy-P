import uuid
import secrets
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import get_current_user, require_org_admin_or_manager
from ..models.division import Division
from ..models.invitation import Invitation, InvitationStatus
from ..models.user import User, UserType, UserStatus, ProviderRole as ProviderRoleModel, ProviderRoleEnum
from ..schemas.invitation import InvitationCreate, InvitationResponse, InvitationAccept
from ..services.auth import hash_password

router = APIRouter(prefix="/invitations", tags=["Invitations"])

INVITATION_EXPIRY_DAYS = 7


@router.post("", response_model=InvitationResponse, status_code=201, summary="Create invitation")
def create_invitation(
    body: InvitationCreate,
    current_user=Depends(require_org_admin_or_manager),
    db: Session = Depends(get_db),
):
    caller_roles = {pr.role for pr in current_user.provider_roles}
    if body.role.lower() == ProviderRoleEnum.ADMIN.value and ProviderRoleEnum.ADMIN not in caller_roles:
        raise HTTPException(status_code=403, detail="Only an org admin can invite another admin")

    if body.division_id:
        division = db.query(Division).filter(Division.id == body.division_id).first()
        if not division or division.organization_id != current_user.organization_id:
            raise HTTPException(status_code=404, detail="Division not found")

    token = secrets.token_urlsafe(32)
    invitation = Invitation(
        email=body.email.lower(),
        role=body.role,
        organization_id=current_user.organization_id,
        division_id=body.division_id,
        invited_by=current_user.id,
        token=token,
        expires_at=datetime.now(timezone.utc) + timedelta(days=INVITATION_EXPIRY_DAYS),
    )
    db.add(invitation)
    db.commit()
    db.refresh(invitation)
    return InvitationResponse.model_validate(invitation)


@router.get("", response_model=list[InvitationResponse], summary="List invitations for my org")
def list_invitations(
    current_user=Depends(require_org_admin_or_manager),
    db: Session = Depends(get_db),
):
    invitations = db.query(Invitation).filter(
        Invitation.organization_id == current_user.organization_id
    ).all()
    return [InvitationResponse.model_validate(i) for i in invitations]


@router.get("/{invitation_id}", response_model=InvitationResponse, summary="Get invitation by ID")
def get_invitation(
    invitation_id: uuid.UUID,
    current_user=Depends(require_org_admin_or_manager),
    db: Session = Depends(get_db),
):
    invitation = db.query(Invitation).filter(Invitation.id == invitation_id).first()
    if not invitation or invitation.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Invitation not found")
    return InvitationResponse.model_validate(invitation)


@router.get("/token/{token}", response_model=InvitationResponse, summary="Look up invitation by token (public)")
def get_invitation_by_token(
    token: str,
    db: Session = Depends(get_db),
):
    invitation = db.query(Invitation).filter(Invitation.token == token).first()
    if not invitation:
        raise HTTPException(status_code=404, detail="Invitation not found")
    if invitation.expires_at < datetime.now(timezone.utc):
        invitation.status = InvitationStatus.EXPIRED
        db.commit()
        raise HTTPException(status_code=410, detail="Invitation has expired")
    return InvitationResponse.model_validate(invitation)


@router.post("/accept", response_model=dict, status_code=201, summary="Accept invitation and create account")
def accept_invitation(
    body: InvitationAccept,
    db: Session = Depends(get_db),
):
    invitation = db.query(Invitation).filter(Invitation.token == body.token).first()
    if not invitation or invitation.status != InvitationStatus.PENDING:
        raise HTTPException(status_code=400, detail="Invalid or already used invitation")
    if invitation.expires_at < datetime.now(timezone.utc):
        invitation.status = InvitationStatus.EXPIRED
        db.commit()
        raise HTTPException(status_code=410, detail="Invitation has expired")
    if body.email.lower() != invitation.email.lower():
        raise HTTPException(status_code=400, detail="Email does not match the invitation")
    from datetime import date as _date
    today = _date.today()
    age = today.year - body.date_of_birth.year - (
        (today.month, today.day) < (body.date_of_birth.month, body.date_of_birth.day)
    )
    if age < 16:
        raise HTTPException(status_code=400, detail="You must be 16 or older to create a Stride account")

    if db.query(User).filter(User.email == invitation.email).first():
        raise HTTPException(status_code=409, detail="Email already registered")

    role = invitation.role
    is_provider = role in [r.value for r in ProviderRoleEnum]
    user_type = UserType.PROVIDER if is_provider else UserType.CLIENT

    user = User(
        email=invitation.email,
        password_hash=hash_password(body.password),
        name=body.name,
        user_type=user_type,
        organization_id=invitation.organization_id,
        division_id=invitation.division_id,
        status=UserStatus.ACTIVE,
        date_of_birth=body.date_of_birth,
    )
    db.add(user)
    db.flush()

    if is_provider:
        db.add(ProviderRoleModel(user_id=user.id, role=ProviderRoleEnum(role)))

    invitation.status = InvitationStatus.ACCEPTED
    invitation.accepted_at = datetime.now(timezone.utc)
    db.commit()
    return {"message": "Account created successfully", "user_id": str(user.id)}


@router.delete("/{invitation_id}", status_code=204, summary="Cancel invitation")
def cancel_invitation(
    invitation_id: uuid.UUID,
    current_user=Depends(require_org_admin_or_manager),
    db: Session = Depends(get_db),
):
    invitation = db.query(Invitation).filter(Invitation.id == invitation_id).first()
    if not invitation:
        raise HTTPException(status_code=404, detail="Invitation not found")
    if str(invitation.organization_id) != str(current_user.organization_id):
        raise HTTPException(status_code=403, detail="Access denied")
    invitation.status = InvitationStatus.CANCELLED
    db.commit()
