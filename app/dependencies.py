"""
JWT auth dependencies and role-based access control for FastAPI routes.
"""
from __future__ import annotations
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from .models.user import User, UserType, ProviderRoleEnum
from .models.admin import Admin, AdminPrivilege

bearer_scheme = HTTPBearer()


def create_access_token(subject: str, actor_type: str = "user", extra: dict = None) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": subject,
        "actor_type": actor_type,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "type": "access",
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(subject: str, actor_type: str = "user") -> str:
    expire = datetime.now(timezone.utc) + timedelta(days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS)
    payload = {
        "sub": subject,
        "actor_type": actor_type,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "type": "refresh",
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        return payload
    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )


def _get_current_user_id(credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme)) -> tuple[str, str]:
    payload = decode_token(credentials.credentials)
    if payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Not an access token")
    return payload["sub"], payload.get("actor_type", "user")


def get_current_user(
    token_data: tuple = Depends(_get_current_user_id),
    db: Session = Depends(get_db),
) -> User:
    user_id, actor_type = token_data
    if actor_type != "user":
        raise HTTPException(status_code=403, detail="User token required")
    user = db.query(User).filter(User.id == uuid.UUID(user_id)).first()
    if not user or user.deleted_at is not None:
        raise HTTPException(status_code=404, detail="User not found")
    if user.status.value == "deleted":
        raise HTTPException(status_code=403, detail="Account is deactivated")
    return user


def get_current_admin(
    token_data: tuple = Depends(_get_current_user_id),
    db: Session = Depends(get_db),
) -> Admin:
    admin_id, actor_type = token_data
    if actor_type != "admin":
        raise HTTPException(status_code=403, detail="Admin token required")
    admin = db.query(Admin).filter(Admin.id == uuid.UUID(admin_id)).first()
    if not admin:
        raise HTTPException(status_code=404, detail="Admin not found")
    return admin


def get_current_actor(
    token_data: tuple = Depends(_get_current_user_id),
    db: Session = Depends(get_db),
) -> tuple[User | Admin, str]:
    """Returns (actor, actor_type) — works for both user and admin tokens."""
    actor_id, actor_type = token_data
    if actor_type == "admin":
        admin = db.query(Admin).filter(Admin.id == uuid.UUID(actor_id)).first()
        if not admin:
            raise HTTPException(status_code=404, detail="Admin not found")
        return admin, "admin"
    else:
        user = db.query(User).filter(User.id == uuid.UUID(actor_id)).first()
        if not user or user.deleted_at is not None:
            raise HTTPException(status_code=404, detail="User not found")
        return user, "user"


# ── Role guards ──────────────────────────────────────────────────────────────

def require_admin_privilege(min_privilege: int):
    def dependency(admin: Admin = Depends(get_current_admin)) -> Admin:
        if admin.privilege > min_privilege:
            raise HTTPException(status_code=403, detail="Insufficient admin privilege")
        return admin
    return dependency


def require_site_admin(admin: Admin = Depends(get_current_admin)) -> Admin:
    """Privilege level 0-3."""
    return admin


def require_site_admin_write(admin: Admin = Depends(get_current_admin)) -> Admin:
    """Privilege level 0-2 (moderator or higher)."""
    if admin.privilege > AdminPrivilege.MODERATOR:
        raise HTTPException(status_code=403, detail="Insufficient admin privilege")
    return admin


def require_provider_role(role: ProviderRoleEnum):
    def dependency(user: User = Depends(get_current_user)) -> User:
        if user.user_type != UserType.PROVIDER:
            raise HTTPException(status_code=403, detail="Provider account required")
        roles = {pr.role for pr in user.provider_roles}
        if role not in roles:
            raise HTTPException(status_code=403, detail=f"Role '{role}' required")
        return user
    return dependency


def require_client(user: User = Depends(get_current_user)) -> User:
    if user.user_type != UserType.CLIENT:
        raise HTTPException(status_code=403, detail="Client account required")
    return user


def require_org_admin_or_manager(user: User = Depends(get_current_user)) -> User:
    if user.user_type != UserType.PROVIDER:
        raise HTTPException(status_code=403, detail="Provider account required")
    roles = {pr.role for pr in user.provider_roles}
    if not roles.intersection({ProviderRoleEnum.ADMIN, ProviderRoleEnum.MANAGER}):
        raise HTTPException(status_code=403, detail="Org admin or manager role required")
    return user
