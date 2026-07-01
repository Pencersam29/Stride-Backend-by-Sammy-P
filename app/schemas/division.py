import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
from app.models.division import DivisionType, DivisionStatus


class DivisionCreate(BaseModel):
    organization_id: uuid.UUID
    name: str = Field(..., min_length=1, max_length=255)
    division_type: DivisionType
    manager_id: Optional[uuid.UUID] = None
    address_line1: Optional[str] = None
    city: Optional[str] = None
    province: Optional[str] = None
    postal_code: Optional[str] = None
    billing_contact_email: Optional[str] = None
    total_seats: int = Field(default=0, ge=0)
    settings: Optional[dict] = None


class DivisionUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    division_type: Optional[DivisionType] = None
    manager_id: Optional[uuid.UUID] = None
    status: Optional[DivisionStatus] = None
    address_line1: Optional[str] = None
    city: Optional[str] = None
    province: Optional[str] = None
    postal_code: Optional[str] = None
    billing_contact_email: Optional[str] = None
    total_seats: Optional[int] = Field(None, ge=0)
    settings: Optional[dict] = None


class DivisionResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    division_type: DivisionType
    manager_id: Optional[uuid.UUID]
    status: DivisionStatus
    address_line1: Optional[str]
    city: Optional[str]
    province: Optional[str]
    postal_code: Optional[str]
    billing_contact_email: Optional[str]
    total_seats: int
    used_seats: int
    settings: Optional[dict]
    created_at: datetime
    updated_at: datetime


class DivisionListResponse(BaseModel):
    items: list[DivisionResponse]
    total: int
