from __future__ import annotations
import hashlib
import random
import uuid
from datetime import datetime, date, timedelta, timezone
from passlib.context import CryptContext
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from ..models.user import User, UserType, UserStatus
from ..models.admin import Admin
from ..models.compliance import AuditLog, ActorType
from ..schemas.auth import SignupRequest, _is_email
from ..dependencies import create_access_token, create_refresh_token, decode_token
from .email import send_otp, send_admin_otp

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

OTP_EXPIRE_MINUTES = 10


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def _hash_otp(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()


def _generate_otp() -> str:
    return f"{random.SystemRandom().randint(0, 999999):06d}"


def _calculate_age(dob: date) -> int:
    today = date.today()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def signup_user(
    db: Session, req: SignupRequest, ip: str = None, user_agent: str = None
) -> tuple[User, str, str]:
    """Create a new user and return (user, access_token, refresh_token). No OTP needed at signup."""
    age = _calculate_age(req.date_of_birth)
    if age < 16:
        raise HTTPException(
            status_code=400,
            detail="You must be 16 or older to create a Stride account",
        )

    is_email = _is_email(req.identifier)
    identifier_lower = req.identifier.lower() if is_email else req.identifier

    existing = (
        db.query(User).filter(User.email == identifier_lower).first()
        if is_email
        else db.query(User).filter(User.phone == identifier_lower).first()
    )
    if existing:
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists. Sign in on a new device instead."
            if is_email
            else "An account with this phone number already exists. Sign in on a new device instead.",
        )

    user = User(
        email=identifier_lower if is_email else None,
        phone=identifier_lower if not is_email else None,
        name=req.name.strip(),
        user_type=req.user_type or UserType.CLIENT,
        status=UserStatus.ACTIVE,
        date_of_birth=req.date_of_birth,
        password_hash=hash_password(req.password) if req.password else None,
    )
    db.add(user)
    db.flush()

    _write_audit(db, actor_id=user.id, actor_type=ActorType.USER, action="signup",
                 resource_type="user", resource_id=user.id, ip=ip)

    # Record consent for core compliance documents at account creation
    _record_signup_consents(db, user.id, ip=ip, user_agent=user_agent)

    access_token = create_access_token(str(user.id), actor_type="user")
    refresh_token = create_refresh_token(str(user.id), actor_type="user")
    return user, access_token, refresh_token


_SIGNUP_CONSENT_DOCS = [
    "terms_of_use",
    "privacy_policy",
    "wellness_disclaimer",
    "user_consent_authorization",
]


def _record_signup_consents(
    db: Session, user_id: uuid.UUID, ip: str = None, user_agent: str = None
) -> None:
    from ..models.compliance import UserConsent
    from sqlalchemy.dialects.postgresql import INET
    now = datetime.now(timezone.utc)
    for doc_type in _SIGNUP_CONSENT_DOCS:
        db.add(UserConsent(
            user_id=user_id,
            document_type=doc_type,
            document_version="1.0",
            accepted_at=now,
            ip_address=ip,
            user_agent=user_agent,
        ))


def request_login_otp(db: Session, identifier: str, ip: str = None) -> None:
    """Generate and store an OTP for new-device sign-in. Caller is responsible for delivery."""
    is_email = _is_email(identifier)
    identifier_lower = identifier.lower() if is_email else identifier

    user = (
        db.query(User).filter(User.email == identifier_lower).first()
        if is_email
        else db.query(User).filter(User.phone == identifier_lower).first()
    )
    if not user or user.deleted_at is not None:
        # Don't reveal whether the account exists
        return

    code = _generate_otp()
    user.otp_hash = _hash_otp(code)
    user.otp_expires_at = datetime.now(timezone.utc) + timedelta(minutes=OTP_EXPIRE_MINUTES)

    _write_audit(db, actor_id=user.id, actor_type=ActorType.USER, action="otp_requested",
                 resource_type="user", resource_id=user.id, ip=ip,
                 details={"identifier_type": "email" if is_email else "phone"})

    if is_email:
        send_otp(identifier_lower, code)
    # SMS delivery (Twilio) not yet wired — phone OTPs are generated but not sent
    user._otp_plaintext = code  # transient attribute, never persisted — dev fallback only


def verify_login_otp(db: Session, identifier: str, code: str, ip: str = None) -> tuple[str, str]:
    """Verify OTP and return (access_token, refresh_token) on success."""
    is_email = _is_email(identifier)
    identifier_lower = identifier.lower() if is_email else identifier

    user = (
        db.query(User).filter(User.email == identifier_lower).first()
        if is_email
        else db.query(User).filter(User.phone == identifier_lower).first()
    )

    invalid = HTTPException(status_code=400, detail="Invalid or expired code")

    if not user or user.deleted_at is not None:
        raise invalid
    if not user.otp_hash or not user.otp_expires_at:
        raise invalid
    if user.otp_expires_at < datetime.now(timezone.utc):
        raise invalid
    if user.otp_hash != _hash_otp(code):
        raise invalid

    user.otp_hash = None
    user.otp_expires_at = None
    user.last_login_at = datetime.now(timezone.utc)

    _write_audit(db, actor_id=user.id, actor_type=ActorType.USER, action="login",
                 resource_type="user", resource_id=user.id, ip=ip)

    access_token = create_access_token(str(user.id), actor_type="user")
    refresh_token = create_refresh_token(str(user.id), actor_type="user")
    return access_token, refresh_token


def login_provider_password(db: Session, identifier: str, password: str, ip: str = None) -> tuple[str, str]:
    """Password login for provider and family member accounts."""
    is_email = _is_email(identifier)
    identifier_lower = identifier.lower() if is_email else identifier

    user = (
        db.query(User).filter(User.email == identifier_lower).first()
        if is_email
        else db.query(User).filter(User.phone == identifier_lower).first()
    )

    invalid = HTTPException(status_code=401, detail="Invalid credentials")

    if not user or user.deleted_at is not None:
        raise invalid
    if user.user_type not in (UserType.PROVIDER, UserType.FAMILY_MEMBER):
        raise invalid
    if not user.password_hash or not verify_password(password, user.password_hash):
        raise invalid

    user.last_login_at = datetime.now(timezone.utc)
    _write_audit(db, actor_id=user.id, actor_type=ActorType.USER, action="login_password",
                 resource_type="user", resource_id=user.id, ip=ip)

    access_token = create_access_token(str(user.id), actor_type="user")
    refresh_token = create_refresh_token(str(user.id), actor_type="user")
    return access_token, refresh_token


def login_admin_password(db: Session, email: str, password: str, ip: str = None) -> None:
    """Step 1: verify password, generate OTP, send to admin email."""
    admin = db.query(Admin).filter(Admin.email == email.lower()).first()
    if not admin or not verify_password(password, admin.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    code = _generate_otp()
    admin.otp_hash = _hash_otp(code)
    admin.otp_expires_at = datetime.now(timezone.utc) + timedelta(minutes=OTP_EXPIRE_MINUTES)

    _write_audit(db, actor_id=admin.id, actor_type=ActorType.ADMIN, action="admin_otp_requested",
                 resource_type="admin", resource_id=admin.id, ip=ip)

    send_admin_otp(admin.email, code)


def verify_admin_otp(db: Session, email: str, code: str, ip: str = None) -> tuple[str, str]:
    """Step 2: verify OTP and return (access_token, refresh_token)."""
    admin = db.query(Admin).filter(Admin.email == email.lower()).first()
    invalid = HTTPException(status_code=400, detail="Invalid or expired code")

    if not admin:
        raise invalid
    if not admin.otp_hash or not admin.otp_expires_at:
        raise invalid
    if admin.otp_expires_at < datetime.now(timezone.utc):
        raise invalid
    if admin.otp_hash != _hash_otp(code):
        raise invalid

    admin.otp_hash = None
    admin.otp_expires_at = None
    admin.last_login_at = datetime.now(timezone.utc)

    _write_audit(db, actor_id=admin.id, actor_type=ActorType.ADMIN, action="login",
                 resource_type="admin", resource_id=admin.id, ip=ip)

    access_token = create_access_token(str(admin.id), actor_type="admin")
    refresh_token = create_refresh_token(str(admin.id), actor_type="admin")
    return access_token, refresh_token


def refresh_tokens(db: Session, refresh_token: str) -> tuple[str, str]:
    payload = decode_token(refresh_token)
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Not a refresh token")
    subject = payload["sub"]
    actor_type = payload.get("actor_type", "user")
    new_access = create_access_token(subject, actor_type=actor_type)
    new_refresh = create_refresh_token(subject, actor_type=actor_type)
    return new_access, new_refresh


def _write_audit(db: Session, actor_id: uuid.UUID, actor_type: ActorType,
                 action: str, resource_type: str, resource_id: uuid.UUID = None,
                 details: dict = None, ip: str = None):
    log = AuditLog(
        actor_id=actor_id,
        actor_type=actor_type,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details,
        ip_address=ip,
        created_at=datetime.now(timezone.utc),
    )
    db.add(log)
