from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone, date
from typing import Optional

import httpx
from rapidfuzz import fuzz
from sqlalchemy.orm import Session

from ...config import settings
from ...models.assignment import Assignment, AssignmentStatus
from ...models.calendar import (
    CalendarConnection, CalendarPlatform, CaregiverPlatformId,
    OrgCalendarConfig, OAUTH_CAREGIVER_PLATFORMS, ORG_MANAGED_PLATFORMS,
)
from ...models.user import User, UserType, ProviderRoleEnum
from .encryption import decrypt, encrypt
from .adapters import NormalizedVisit
from .adapters.google import GoogleCalendarAdapter, refresh_access_token as google_refresh
from .adapters.outlook import OutlookCalendarAdapter, refresh_access_token as outlook_refresh
from .adapters.hhaexchange import HHAeXchangeAdapter
from .adapters.wellsky import WellSkyAdapter
from .adapters.alayacare import AlayaCareAdapter, refresh_org_token as alayacare_refresh
from .adapters.connecteam import ConnecteamAdapter

_ADAPTERS = {
    CalendarPlatform.GOOGLE: GoogleCalendarAdapter(),
    CalendarPlatform.OUTLOOK: OutlookCalendarAdapter(),
    CalendarPlatform.HHAEXCHANGE: HHAeXchangeAdapter(),
    CalendarPlatform.WELLSKY: WellSkyAdapter(),
    CalendarPlatform.ALAYACARE: AlayaCareAdapter(),
    CalendarPlatform.CONNECTEAM: ConnecteamAdapter(),
}


# ── Token refresh ─────────────────────────────────────────────────────────────

def _needs_refresh(expires_at: Optional[datetime]) -> bool:
    if expires_at is None:
        return False
    now = datetime.now(timezone.utc)
    return expires_at <= now + timedelta(minutes=5)


def _refresh_caregiver_token(db: Session, conn: CalendarConnection) -> str:
    """Refresh a caregiver's OAuth access token in-place. Returns the fresh access token."""
    if not conn.encrypted_refresh_token:
        raise ValueError(f"No refresh token for {conn.platform} connection")

    refresh_token = decrypt(conn.encrypted_refresh_token)

    if conn.platform == CalendarPlatform.GOOGLE:
        data = google_refresh(refresh_token)
    elif conn.platform == CalendarPlatform.OUTLOOK:
        data = outlook_refresh(refresh_token)
    else:
        raise ValueError(f"Unexpected caregiver OAuth platform: {conn.platform}")

    new_access = data["access_token"]
    expires_in = data.get("expires_in", 3600)

    conn.encrypted_access_token = encrypt(new_access)
    conn.token_expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
    db.flush()
    return new_access


def _refresh_org_token(db: Session, cfg: OrgCalendarConfig) -> str:
    """Refresh an org-level OAuth access token in-place. Returns the fresh access token."""
    if cfg.platform == CalendarPlatform.ALAYACARE:
        client_id = decrypt(cfg.encrypted_client_id) if cfg.encrypted_client_id else ""
        client_secret = decrypt(cfg.encrypted_client_secret) if cfg.encrypted_client_secret else ""
        refresh_token = decrypt(cfg.encrypted_refresh_token) if cfg.encrypted_refresh_token else ""
        data = alayacare_refresh(client_id, client_secret, refresh_token, cfg.base_url)
    else:
        raise ValueError(f"Unexpected org OAuth platform: {cfg.platform}")

    new_access = data["access_token"]
    expires_in = data.get("expires_in", 3600)
    cfg.encrypted_access_token = encrypt(new_access)
    cfg.token_expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
    db.flush()
    return new_access


# ── Cache helpers ─────────────────────────────────────────────────────────────

def _cache_is_fresh(conn: CalendarConnection, today: date) -> bool:
    if conn.cache_date != today:
        return False
    if conn.last_synced_at is None:
        return False
    age = (datetime.now(timezone.utc) - conn.last_synced_at).total_seconds()
    return age < settings.CALENDAR_SYNC_INTERVAL_SECONDS


def _write_cache(db: Session, conn: CalendarConnection, visits: list[NormalizedVisit]) -> None:
    conn.cached_visits_json = [
        {
            "recipient_name": v.recipient_name,
            "recipient_id": v.recipient_id,
            "start_time": v.start_time.isoformat(),
            "end_time": v.end_time.isoformat(),
            "source": v.source,
        }
        for v in visits
    ]
    conn.last_synced_at = datetime.now(timezone.utc)
    conn.cache_date = datetime.now(timezone.utc).date()
    db.flush()


def _load_cache(conn: CalendarConnection) -> list[NormalizedVisit]:
    if not conn.cached_visits_json:
        return []
    return [
        NormalizedVisit(
            recipient_name=entry["recipient_name"],
            recipient_id=entry.get("recipient_id"),
            start_time=datetime.fromisoformat(entry["start_time"]),
            end_time=datetime.fromisoformat(entry["end_time"]),
            source=entry["source"],
        )
        for entry in conn.cached_visits_json
    ]


# ── Fetch visits for a connection ─────────────────────────────────────────────

def _fetch_visits(db: Session, conn: CalendarConnection, caregiver: User,
                  target_date: date) -> list[NormalizedVisit]:
    adapter = _ADAPTERS[conn.platform]

    if conn.platform in OAUTH_CAREGIVER_PLATFORMS:
        if _needs_refresh(conn.token_expires_at) and conn.encrypted_refresh_token:
            access_token = _refresh_caregiver_token(db, conn)
        else:
            access_token = decrypt(conn.encrypted_access_token) if conn.encrypted_access_token else ""
        return adapter.fetch_visits(target_date, access_token=access_token)

    # Org-managed platform
    cfg = (
        db.query(OrgCalendarConfig)
        .filter(
            OrgCalendarConfig.org_id == caregiver.organization_id,
            OrgCalendarConfig.platform == conn.platform,
            OrgCalendarConfig.is_active == True,
        )
        .first()
    )
    if not cfg:
        return []

    platform_id = (
        db.query(CaregiverPlatformId)
        .filter(
            CaregiverPlatformId.user_id == caregiver.id,
            CaregiverPlatformId.platform == conn.platform,
        )
        .first()
    )
    if not platform_id:
        return []

    kwargs: dict = {
        "caregiver_external_id": platform_id.external_id,
        "base_url": cfg.base_url,
    }

    if cfg.encrypted_api_key:
        kwargs["api_key"] = decrypt(cfg.encrypted_api_key)

    if cfg.encrypted_access_token:
        if _needs_refresh(cfg.token_expires_at) and cfg.encrypted_refresh_token:
            kwargs["access_token"] = _refresh_org_token(db, cfg)
        else:
            kwargs["access_token"] = decrypt(cfg.encrypted_access_token)

    return adapter.fetch_visits(target_date, **kwargs)


# ── Name matching ─────────────────────────────────────────────────────────────

def _candidate_clients(db: Session, caregiver: User) -> list[User]:
    """Return Stride client users this caregiver is authorized to see."""
    roles = {pr.role for pr in caregiver.provider_roles}
    if roles.intersection({ProviderRoleEnum.ADMIN, ProviderRoleEnum.MANAGER}):
        return (
            db.query(User)
            .filter(User.organization_id == caregiver.organization_id, User.user_type == UserType.CLIENT)
            .all()
        )
    assigned_ids = [
        a.client_id for a in db.query(Assignment).filter(
            Assignment.provider_id == caregiver.id,
            Assignment.status == AssignmentStatus.ACTIVE,
        ).all()
    ]
    if not assigned_ids:
        return []
    return db.query(User).filter(User.id.in_(assigned_ids)).all()


def _fuzzy_match(recipient_name: str, candidates: list[User]) -> tuple[Optional[str], float]:
    """Returns (matched_user_id_str, confidence_0_to_100) or (None, best_score)."""
    best_score = 0.0
    best_id: Optional[str] = None
    for client in candidates:
        score = fuzz.token_sort_ratio(recipient_name.lower(), client.name.lower())
        if score > best_score:
            best_score = score
            best_id = str(client.id)
    if best_score >= settings.CALENDAR_MATCH_THRESHOLD:
        return best_id, best_score
    return None, best_score


# ── Main entry point ──────────────────────────────────────────────────────────

def get_current_visit(db: Session, caregiver: User, now: Optional[datetime] = None) -> dict:
    """
    Returns a dict with keys: visit (dict | None), matched (bool), match_confidence (float | None).
    Falls back gracefully — never raises to the caller for external API failures.
    """
    if now is None:
        now = datetime.now(timezone.utc)
    today = now.date()
    lookahead_cutoff = now + timedelta(minutes=settings.CALENDAR_LOOKAHEAD_MINUTES)

    connections = (
        db.query(CalendarConnection)
        .filter(CalendarConnection.user_id == caregiver.id, CalendarConnection.is_connected == True)
        .all()
    )
    if not connections:
        return {"visit": None, "matched": False, "match_confidence": None}

    all_visits: list[NormalizedVisit] = []
    for conn in connections:
        if _cache_is_fresh(conn, today):
            all_visits.extend(_load_cache(conn))
        else:
            try:
                visits = _fetch_visits(db, conn, caregiver, today)
                _write_cache(db, conn, visits)
                all_visits.extend(visits)
            except Exception:
                # External API failure — use stale cache rather than surfacing an error
                all_visits.extend(_load_cache(conn))

    db.commit()

    # Prefer an active visit; fall back to a 15-minute lookahead
    active = next(
        (v for v in all_visits if v.start_time <= now <= v.end_time), None
    )
    upcoming = None
    is_lookahead = False
    if active is None:
        upcoming = next(
            (v for v in sorted(all_visits, key=lambda v: v.start_time)
             if now < v.start_time <= lookahead_cutoff),
            None,
        )
        if upcoming:
            is_lookahead = True

    target_visit = active or upcoming
    if target_visit is None:
        return {"visit": None, "matched": False, "match_confidence": None}

    candidates = _candidate_clients(db, caregiver)
    matched_id, confidence = _fuzzy_match(target_visit.recipient_name, candidates)

    return {
        "visit": {
            "caregiver_id": str(caregiver.id),
            "recipient_name": target_visit.recipient_name,
            "recipient_id": matched_id,
            "start_time": target_visit.start_time,
            "end_time": target_visit.end_time,
            "source": target_visit.source,
            "is_lookahead": is_lookahead,
        },
        "matched": matched_id is not None,
        "match_confidence": confidence if candidates else None,
    }


# ── Connect helpers (used by router) ─────────────────────────────────────────

def attempt_email_lookup(db: Session, caregiver: User, platform: CalendarPlatform) -> Optional[str]:
    """Try to find the caregiver's external ID by email in an org-managed platform."""
    if not caregiver.email:
        return None

    cfg = (
        db.query(OrgCalendarConfig)
        .filter(
            OrgCalendarConfig.org_id == caregiver.organization_id,
            OrgCalendarConfig.platform == platform,
            OrgCalendarConfig.is_active == True,
        )
        .first()
    )
    if not cfg:
        return None

    adapter = _ADAPTERS[platform]
    kwargs: dict = {"base_url": cfg.base_url}

    if cfg.encrypted_api_key:
        kwargs["api_key"] = decrypt(cfg.encrypted_api_key)
    if cfg.encrypted_access_token:
        if _needs_refresh(cfg.token_expires_at) and cfg.encrypted_refresh_token:
            kwargs["access_token"] = _refresh_org_token(db, cfg)
        else:
            kwargs["access_token"] = decrypt(cfg.encrypted_access_token)

    try:
        return adapter.lookup_caregiver_by_email(caregiver.email, **kwargs)
    except Exception:
        return None


def get_or_create_connection(db: Session, user_id: uuid.UUID,
                              platform: CalendarPlatform) -> CalendarConnection:
    conn = (
        db.query(CalendarConnection)
        .filter(CalendarConnection.user_id == user_id, CalendarConnection.platform == platform)
        .first()
    )
    if not conn:
        conn = CalendarConnection(user_id=user_id, platform=platform)
        db.add(conn)
        db.flush()
    return conn
