import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel
from app.models.assignment import AssignmentStatus


class AssignmentCreate(BaseModel):
    client_id: uuid.UUID
    provider_id: uuid.UUID
    division_id: uuid.UUID


class AssignmentUpdate(BaseModel):
    status: Optional[AssignmentStatus] = None


class AssignmentResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    client_id: uuid.UUID
    provider_id: uuid.UUID
    division_id: uuid.UUID
    organization_id: uuid.UUID
    assigned_by: uuid.UUID
    status: AssignmentStatus
    assigned_at: datetime
    last_session_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class AssignmentListResponse(BaseModel):
    items: list[AssignmentResponse]
    total: int
