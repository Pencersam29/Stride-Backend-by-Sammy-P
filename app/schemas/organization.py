import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
from app.models.organization import OrganizationStatus, SubscriptionStatus


class OrganizationCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    total_seats: int = Field(..., ge=1)
    stripe_customer_id: Optional[str] = None
    settings: Optional[dict] = None


class OrganizationUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    total_seats: Optional[int] = Field(None, ge=1)
    status: Optional[OrganizationStatus] = None
    settings: Optional[dict] = None


class OrganizationResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    name: str
    total_seats: int
    used_seats: int
    status: OrganizationStatus
    stripe_customer_id: Optional[str]
    subscription_status: SubscriptionStatus
    subscription_end_date: Optional[datetime]
    settings: Optional[dict]
    created_at: datetime
    updated_at: datetime


class OrganizationListResponse(BaseModel):
    items: list[OrganizationResponse]
    total: int
