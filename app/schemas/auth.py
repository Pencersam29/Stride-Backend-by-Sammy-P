import re
from datetime import date
from pydantic import BaseModel, Field, model_validator
from typing import Optional
from app.models.user import UserType


def _normalize_phone(raw: str) -> str:
    """Strip formatting characters and return a consistent phone string."""
    return re.sub(r"[\s\-\(\).]", "", raw)


def _is_email(value: str) -> bool:
    return "@" in value


def _validate_phone_format(phone: str) -> str:
    normalized = _normalize_phone(phone)
    if not re.match(r"^\+?[1-9]\d{9,14}$", normalized):
        raise ValueError("Invalid phone number — include country code (e.g. +1 416 555 0100)")
    return normalized


class SignupRequest(BaseModel):
    identifier: str
    identifier_confirm: Optional[str] = None
    name: str
    date_of_birth: date
    user_type: Optional[UserType] = UserType.CLIENT
    password: Optional[str] = Field(None, min_length=8)

    @model_validator(mode="after")
    def validate_fields(self) -> "SignupRequest":
        if not self.name.strip():
            raise ValueError("Name is required")
        if self.user_type == UserType.PROVIDER:
            raise ValueError("Provider accounts are created by invitation only")
        if not _is_email(self.identifier):
            self.identifier = _validate_phone_format(self.identifier)
        if self.user_type == UserType.CLIENT:
            if self.identifier != self.identifier_confirm:
                raise ValueError("The email addresses do not match" if _is_email(self.identifier) else "The phone numbers do not match")
        if self.user_type == UserType.FAMILY_MEMBER:
            if not self.password:
                raise ValueError("Family member accounts require a password")
        return self


class LoginRequestOTP(BaseModel):
    """Step 1 of new-device sign-in: request a one-time code."""
    identifier: str  # email or phone

    @model_validator(mode="after")
    def normalize(self) -> "LoginRequestOTP":
        if not _is_email(self.identifier):
            self.identifier = _normalize_phone(self.identifier)
        return self


class LoginVerifyRequest(BaseModel):
    """Step 2 of new-device sign-in: verify the one-time code."""
    identifier: str
    code: str

    @model_validator(mode="after")
    def normalize(self) -> "LoginVerifyRequest":
        if not _is_email(self.identifier):
            self.identifier = _normalize_phone(self.identifier)
        return self


class LoginPasswordRequest(BaseModel):
    """Password login for provider (caregiver) accounts."""
    identifier: str  # email or phone
    password: str


class AdminLoginRequest(BaseModel):
    email: str
    password: str


class AdminVerifyRequest(BaseModel):
    email: str
    code: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class RefreshRequest(BaseModel):
    refresh_token: str
