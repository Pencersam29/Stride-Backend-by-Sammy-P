from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import get_current_user, require_org_admin_or_manager
from ..models.calendar import (
    CalendarConnection, CalendarPlatform, CaregiverPlatformId,
    OrgCalendarConfig, OAUTH_CAREGIVER_PLATFORMS, ORG_MANAGED_PLATFORMS,
)
from ..models.user import User
from ..schemas.calendar import (
    CalendarConnectRequest, CalendarConnectResponse, CalendarDisconnectRequest,
    CalendarStatusResponse, CurrentVisitResponse, OrgCalendarConfigRequest,
    PlatformStatus, VisitResponse,
)
from ..services.calendar.encryption import decrypt, encrypt
from ..services.calendar.schedule_service import (
    attempt_email_lookup, get_current_visit, get_or_create_connection,
)
from ..services.calendar.adapters.google import build_oauth_url as google_oauth_url, exchange_code as google_exchange
from ..services.calendar.adapters.outlook import build_oauth_url as outlook_oauth_url, exchange_code as outlook_exchange

router = APIRouter(prefix="/caregiver/calendar", tags=["Caregiver Schedule"])


# ── POST /caregiver/calendar/connect ─────────────────────────────────────────

@router.post("/connect", response_model=CalendarConnectResponse)
def connect_calendar(
    body: CalendarConnectRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_provider(current_user)

    if body.platform in OAUTH_CAREGIVER_PLATFORMS:
        return _initiate_caregiver_oauth(db, current_user, body.platform)

    # Org-managed platform
    return _connect_org_platform(db, current_user, body.platform, body.external_id)


def _initiate_caregiver_oauth(db: Session, user: User,
                               platform: CalendarPlatform) -> CalendarConnectResponse:
    conn = get_or_create_connection(db, user.id, platform)
    state = uuid.uuid4()
    conn.oauth_state = state
    conn.is_connected = False
    db.commit()

    state_str = str(state)
    if platform == CalendarPlatform.GOOGLE:
        url = google_oauth_url(state_str)
    else:
        url = outlook_oauth_url(state_str)

    return CalendarConnectResponse(type="oauth_redirect", platform=platform, oauth_url=url)


def _connect_org_platform(db: Session, user: User, platform: CalendarPlatform,
                           external_id: str | None) -> CalendarConnectResponse:
    if not user.organization_id:
        raise HTTPException(status_code=422, detail="Caregiver must belong to an organization")

    cfg = (
        db.query(OrgCalendarConfig)
        .filter(
            OrgCalendarConfig.org_id == user.organization_id,
            OrgCalendarConfig.platform == platform,
            OrgCalendarConfig.is_active == True,
        )
        .first()
    )
    if not cfg:
        raise HTTPException(
            status_code=422,
            detail=f"Your organization has not configured {platform.value}. Contact your administrator.",
        )

    # If caller already has their external ID (second call), store and connect
    if external_id:
        _upsert_platform_id(db, user.id, platform, external_id)
        conn = get_or_create_connection(db, user.id, platform)
        conn.is_connected = True
        db.commit()
        return CalendarConnectResponse(type="connected", platform=platform)

    # Try email lookup first
    found_id = attempt_email_lookup(db, user, platform)
    if found_id:
        _upsert_platform_id(db, user.id, platform, found_id)
        conn = get_or_create_connection(db, user.id, platform)
        conn.is_connected = True
        db.commit()
        return CalendarConnectResponse(type="connected", platform=platform)

    return CalendarConnectResponse(
        type="requires_external_id",
        platform=platform,
        message="We couldn't find your account by email. Please enter your employee ID.",
    )


def _upsert_platform_id(db: Session, user_id: uuid.UUID,
                         platform: CalendarPlatform, external_id: str) -> None:
    existing = (
        db.query(CaregiverPlatformId)
        .filter(CaregiverPlatformId.user_id == user_id, CaregiverPlatformId.platform == platform)
        .first()
    )
    if existing:
        existing.external_id = external_id
    else:
        db.add(CaregiverPlatformId(user_id=user_id, platform=platform, external_id=external_id))
    db.flush()


# ── GET /caregiver/calendar/callback/{platform} ───────────────────────────────

@router.get("/callback/{platform}", include_in_schema=False)
def oauth_callback(
    platform: CalendarPlatform,
    code: str = Query(...),
    state: str = Query(...),
    db: Session = Depends(get_db),
):
    """OAuth callback — called by Google/Microsoft redirect, not the mobile app."""
    try:
        state_uuid = uuid.UUID(state)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid state parameter")

    conn = (
        db.query(CalendarConnection)
        .filter(
            CalendarConnection.oauth_state == state_uuid,
            CalendarConnection.platform == platform,
        )
        .first()
    )
    if not conn:
        raise HTTPException(status_code=400, detail="OAuth state not found or expired")

    try:
        if platform == CalendarPlatform.GOOGLE:
            token_data = google_exchange(code)
        else:
            token_data = outlook_exchange(code)
    except Exception:
        raise HTTPException(status_code=502, detail="Token exchange failed")

    conn.encrypted_access_token = encrypt(token_data["access_token"])
    if token_data.get("refresh_token"):
        conn.encrypted_refresh_token = encrypt(token_data["refresh_token"])
    expires_in = token_data.get("expires_in", 3600)
    conn.token_expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
    conn.oauth_state = None
    conn.is_connected = True
    db.commit()

    return {"connected": True, "platform": platform.value}


# ── GET /caregiver/calendar/status ───────────────────────────────────────────

@router.get("/status", response_model=CalendarStatusResponse)
def calendar_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_provider(current_user)
    connections = (
        db.query(CalendarConnection)
        .filter(CalendarConnection.user_id == current_user.id)
        .all()
    )
    connected = {c.platform: c for c in connections}
    statuses = [
        PlatformStatus(
            platform=p,
            is_connected=connected[p].is_connected if p in connected else False,
            last_synced_at=connected[p].last_synced_at if p in connected else None,
        )
        for p in CalendarPlatform
    ]
    return CalendarStatusResponse(connections=statuses)


# ── GET /caregiver/current-visit ─────────────────────────────────────────────

@router.get("/current-visit", response_model=CurrentVisitResponse, tags=["Caregiver Schedule"])
def current_visit(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_provider(current_user)
    result = get_current_visit(db, current_user)

    visit_data = result.get("visit")
    visit_response = None
    if visit_data:
        visit_response = VisitResponse(
            caregiver_id=visit_data["caregiver_id"],
            recipient_name=visit_data["recipient_name"],
            recipient_id=visit_data["recipient_id"],
            start_time=visit_data["start_time"],
            end_time=visit_data["end_time"],
            source=visit_data["source"],
            is_lookahead=visit_data["is_lookahead"],
        )

    return CurrentVisitResponse(
        visit=visit_response,
        matched=result["matched"],
        match_confidence=result["match_confidence"],
    )


# ── DELETE /caregiver/calendar/disconnect ────────────────────────────────────

@router.delete("/disconnect")
def disconnect_calendar(
    body: CalendarDisconnectRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_provider(current_user)
    conn = (
        db.query(CalendarConnection)
        .filter(
            CalendarConnection.user_id == current_user.id,
            CalendarConnection.platform == body.platform,
        )
        .first()
    )
    if not conn:
        return {"disconnected": False, "platform": body.platform.value}

    conn.is_connected = False
    conn.encrypted_access_token = None
    conn.encrypted_refresh_token = None
    conn.token_expires_at = None
    conn.oauth_state = None
    conn.cached_visits_json = None
    conn.cache_date = None
    conn.last_synced_at = None
    db.commit()
    return {"disconnected": True, "platform": body.platform.value}


# ── POST /caregiver/calendar/org-config (org admin only) ─────────────────────

@router.post("/org-config")
def set_org_calendar_config(
    body: OrgCalendarConfigRequest,
    current_user: User = Depends(require_org_admin_or_manager),
    db: Session = Depends(get_db),
):
    if body.platform not in ORG_MANAGED_PLATFORMS:
        raise HTTPException(status_code=422, detail=f"{body.platform.value} is caregiver-level OAuth, not an org platform")
    if not current_user.organization_id:
        raise HTTPException(status_code=422, detail="No organization associated with this account")

    cfg = (
        db.query(OrgCalendarConfig)
        .filter(
            OrgCalendarConfig.org_id == current_user.organization_id,
            OrgCalendarConfig.platform == body.platform,
        )
        .first()
    )
    if not cfg:
        cfg = OrgCalendarConfig(
            org_id=current_user.organization_id,
            platform=body.platform,
        )
        db.add(cfg)

    if body.api_key:
        cfg.encrypted_api_key = encrypt(body.api_key)
    if body.client_id:
        cfg.encrypted_client_id = encrypt(body.client_id)
    if body.client_secret:
        cfg.encrypted_client_secret = encrypt(body.client_secret)
    if body.base_url:
        cfg.base_url = body.base_url
    cfg.is_active = True

    db.commit()
    return {"configured": True, "platform": body.platform.value, "org_id": str(current_user.organization_id)}


# ── Guard ─────────────────────────────────────────────────────────────────────

def _require_provider(user: User) -> None:
    from ..models.user import UserType
    if user.user_type != UserType.PROVIDER:
        raise HTTPException(status_code=403, detail="Provider account required")
