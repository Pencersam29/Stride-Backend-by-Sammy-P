import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel
from app.models.compliance import DataRequestType, DataRequestStatus

VALID_DOCUMENT_TYPES = {
    "terms_of_use",
    "privacy_policy",
    "wellness_disclaimer",
    "user_consent_authorization",
    "physiotherapist_exercise_consent",
    "user_directed_disclosure_authorization",
}


class ConsentCreate(BaseModel):
    document_type: str
    document_version: str
    user_agent: Optional[str] = None


class ConsentResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    user_id: uuid.UUID
    document_type: str
    document_version: str
    accepted_at: datetime


class DataRequestCreate(BaseModel):
    request_type: DataRequestType
    subject_user_id: Optional[uuid.UUID] = None
    notes: Optional[str] = None


class DataRequestResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    request_type: DataRequestType
    requester_id: uuid.UUID
    requester_type: str
    subject_user_id: uuid.UUID
    status: DataRequestStatus
    notes: Optional[str]
    requested_at: datetime
    fulfilled_at: Optional[datetime]
    fulfilled_by: Optional[uuid.UUID]
    created_at: datetime


class UserDataExport(BaseModel):
    user: dict
    quiz_results: list[dict]
    strides: list[dict]
    progress: Optional[dict]
    badges: list[dict]
    assignments: list[dict]
    invitations: list[dict]
    data_requests: list[dict]
    exported_at: datetime
