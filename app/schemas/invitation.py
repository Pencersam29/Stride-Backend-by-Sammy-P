import uuid
from datetime import datetime, date
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, model_validator
from app.models.invitation import InvitationStatus


class InvitationCreate(BaseModel):
    email: EmailStr
    role: str
    organization_id: Optional[uuid.UUID] = None
    division_id: Optional[uuid.UUID] = None


class InvitationResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    email: str
    role: str
    organization_id: Optional[uuid.UUID]
    division_id: Optional[uuid.UUID]
    invited_by: uuid.UUID
    status: InvitationStatus
    expires_at: datetime
    accepted_at: Optional[datetime]
    created_at: datetime


class InvitationAccept(BaseModel):
    token: str
    email: EmailStr
    name: str
    password: str = Field(..., min_length=8)
    date_of_birth: date
