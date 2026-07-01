from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
from slowapi import Limiter
from slowapi.util import get_remote_address

from ..database import get_db
from ..schemas.auth import (
    SignupRequest, LoginRequestOTP, LoginVerifyRequest,
    LoginPasswordRequest, AdminLoginRequest, AdminVerifyRequest, TokenResponse, RefreshRequest,
)
from ..services.auth import (
    signup_user, request_login_otp, verify_login_otp,
    login_provider_password, login_admin_password, verify_admin_otp, refresh_tokens,
)
from ..dependencies import get_current_user, create_access_token, create_refresh_token
from ..config import settings
from ..models.compliance import AuditLog, ActorType

limiter = Limiter(key_func=get_remote_address)
router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/signup", response_model=TokenResponse, status_code=201, summary="Create a new account")
@limiter.limit("10/minute")
def signup(request: Request, body: SignupRequest, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    user, access_token, refresh_token = signup_user(db, body, ip=ip, user_agent=user_agent)
    db.commit()
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post("/login/request", summary="Request a sign-in code for a new device")
@limiter.limit("5/minute")
def login_request(request: Request, body: LoginRequestOTP, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else None
    request_login_otp(db, body.identifier, ip=ip)
    db.commit()
    return {"message": "If an account exists, a sign-in code has been sent"}


@router.post("/login/verify", response_model=TokenResponse, summary="Verify sign-in code and receive tokens")
@limiter.limit("10/minute")
def login_verify(request: Request, body: LoginVerifyRequest, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else None
    access_token, refresh_token = verify_login_otp(db, body.identifier, body.code, ip=ip)
    db.commit()
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post("/refresh", response_model=TokenResponse, summary="Refresh access token")
def refresh(body: RefreshRequest, db: Session = Depends(get_db)):
    access_token, new_refresh = refresh_tokens(db, body.refresh_token)
    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh,
        expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post("/login/password", response_model=TokenResponse, summary="Password login (family members and caregivers)")
@limiter.limit("10/minute")
def login_password(request: Request, body: LoginPasswordRequest, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else None
    access_token, refresh_token = login_provider_password(db, body.identifier, body.password, ip=ip)
    db.commit()
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post("/admin/login", summary="Step 1: verify password and send OTP (site admin)")
@limiter.limit("5/minute")
def admin_login(request: Request, body: AdminLoginRequest, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else None
    login_admin_password(db, body.email, body.password, ip=ip)
    db.commit()
    return {"message": "Verification code sent to your email"}


@router.post("/admin/verify", response_model=TokenResponse, summary="Step 2: verify OTP and receive tokens (site admin)")
@limiter.limit("10/minute")
def admin_verify(request: Request, body: AdminVerifyRequest, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else None
    access_token, refresh_token = verify_admin_otp(db, body.email, body.code, ip=ip)
    db.commit()
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post("/logout", summary="Logout (client discards tokens)")
def logout(current_user=Depends(get_current_user)):
    return {"message": "Logged out successfully"}


@router.get("/me", summary="Get current authenticated user")
def get_me(current_user=Depends(get_current_user)):
    from ..schemas.user import UserResponse
    return UserResponse.model_validate(current_user)
