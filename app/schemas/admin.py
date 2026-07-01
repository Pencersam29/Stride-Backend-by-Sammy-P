import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field
from app.models.admin import AdminPrivilege


class AdminCreate(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8)
    name: str = Field(..., min_length=1, max_length=255)
    privilege: AdminPrivilege = AdminPrivilege.READ_ONLY


class AdminUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    privilege: Optional[AdminPrivilege] = None


class AdminResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    email: str
    name: str
    privilege: int
    created_by: Optional[uuid.UUID]
    last_login_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class AdminListResponse(BaseModel):
    items: list[AdminResponse]
    total: int
