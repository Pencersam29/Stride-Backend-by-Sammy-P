import uuid
from datetime import datetime, date
from typing import Optional
from pydantic import BaseModel, EmailStr, Field
from app.models.user import UserType, UserStatus, ProviderRoleEnum, NotificationPreference, SubscriptionStatus


class UserCreate(BaseModel):
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    name: str = Field(..., min_length=1, max_length=255)
    user_type: UserType
    organization_id: Optional[uuid.UUID] = None
    division_id: Optional[uuid.UUID] = None
    date_of_birth: date
    provider_roles: Optional[list[ProviderRoleEnum]] = None


class UserUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    status: Optional[UserStatus] = None
    organization_id: Optional[uuid.UUID] = None
    division_id: Optional[uuid.UUID] = None
    avatar_url: Optional[str] = None
    bio: Optional[str] = None
    notification_preference: Optional[NotificationPreference] = None
    provider_roles: Optional[list[ProviderRoleEnum]] = None


class UserResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    email: Optional[str]
    phone: Optional[str]
    name: str
    user_type: UserType
    status: UserStatus
    organization_id: Optional[uuid.UUID]
    division_id: Optional[uuid.UUID]
    date_of_birth: date
    avatar_url: Optional[str]
    bio: Optional[str]
    notification_preference: Optional[NotificationPreference]
    subscription_status: SubscriptionStatus
    subscription_end_date: Optional[datetime]
    provider_roles: list[ProviderRoleEnum] = []
    last_login_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    @classmethod
    def model_validate(cls, obj, **kwargs):
        if hasattr(obj, "provider_roles"):
            roles = [pr.role for pr in obj.provider_roles]
            data = {
                "id": obj.id,
                "email": obj.email,
                "phone": obj.phone,
                "name": obj.name,
                "user_type": obj.user_type,
                "status": obj.status,
                "organization_id": obj.organization_id,
                "division_id": obj.division_id,
                "date_of_birth": obj.date_of_birth,
                "avatar_url": obj.avatar_url,
                "bio": obj.bio,
                "notification_preference": obj.notification_preference,
                "subscription_status": obj.subscription_status,
                "subscription_end_date": obj.subscription_end_date,
                "provider_roles": roles,
                "last_login_at": obj.last_login_at,
                "created_at": obj.created_at,
                "updated_at": obj.updated_at,
            }
            return cls(**data)
        return super().model_validate(obj, **kwargs)


class UserListResponse(BaseModel):
    items: list[UserResponse]
    total: int


class FamilyLinkCreate(BaseModel):
    client_id: uuid.UUID


class FamilyLinkResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    family_member_id: uuid.UUID
    client_id: uuid.UUID
    invited_by: uuid.UUID
    created_at: datetime
