from __future__ import annotations

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, field_validator

from ..models.calendar import CalendarPlatform


class CalendarConnectRequest(BaseModel):
    platform: CalendarPlatform
    external_id: Optional[str] = None  # provided on second call if email lookup failed


class OrgCalendarConfigRequest(BaseModel):
    platform: CalendarPlatform
    api_key: Optional[str] = None
    client_id: Optional[str] = None
    client_secret: Optional[str] = None
    base_url: Optional[str] = None


class CalendarDisconnectRequest(BaseModel):
    platform: CalendarPlatform


class CalendarConnectResponse(BaseModel):
    type: str  # "oauth_redirect" | "connected" | "requires_external_id"
    platform: CalendarPlatform
    oauth_url: Optional[str] = None
    message: Optional[str] = None


class PlatformStatus(BaseModel):
    platform: CalendarPlatform
    is_connected: bool
    last_synced_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class CalendarStatusResponse(BaseModel):
    connections: list[PlatformStatus]


class VisitResponse(BaseModel):
    caregiver_id: str
    recipient_name: str
    recipient_id: Optional[str]
    start_time: datetime
    end_time: datetime
    source: str
    is_lookahead: bool = False  # true if visit hasn't started yet but is within 15 min


class CurrentVisitResponse(BaseModel):
    visit: Optional[VisitResponse]
    matched: bool = False
    match_confidence: Optional[float] = None
