from __future__ import annotations

from datetime import date, datetime, timezone, timedelta
from typing import Optional
from urllib.parse import urlencode
import uuid

import httpx

from . import BaseCalendarAdapter, NormalizedVisit, OAuthCredentials
from ....config import settings

_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
_TOKEN_URL = "https://oauth2.googleapis.com/token"
_EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
_SCOPES = "https://www.googleapis.com/auth/calendar.readonly"


def build_oauth_url(state: str) -> str:
    params = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": settings.GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": _SCOPES,
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    }
    return f"{_AUTH_URL}?{urlencode(params)}"


def exchange_code(code: str) -> dict:
    """Exchange authorization code for tokens. Returns raw token response dict."""
    resp = httpx.post(_TOKEN_URL, data={
        "code": code,
        "client_id": settings.GOOGLE_CLIENT_ID,
        "client_secret": settings.GOOGLE_CLIENT_SECRET,
        "redirect_uri": settings.GOOGLE_REDIRECT_URI,
        "grant_type": "authorization_code",
    }, timeout=10)
    resp.raise_for_status()
    return resp.json()


def refresh_access_token(refresh_token: str) -> dict:
    """Returns updated token response dict (access_token, expires_in)."""
    resp = httpx.post(_TOKEN_URL, data={
        "client_id": settings.GOOGLE_CLIENT_ID,
        "client_secret": settings.GOOGLE_CLIENT_SECRET,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }, timeout=10)
    resp.raise_for_status()
    return resp.json()


class GoogleCalendarAdapter(BaseCalendarAdapter):
    def fetch_visits(self, target_date: date, *, access_token: str, **_) -> list[NormalizedVisit]:
        day_start = datetime(target_date.year, target_date.month, target_date.day,
                             tzinfo=timezone.utc)
        day_end = day_start + timedelta(days=1)

        resp = httpx.get(_EVENTS_URL, headers={"Authorization": f"Bearer {access_token}"}, params={
            "timeMin": day_start.isoformat(),
            "timeMax": day_end.isoformat(),
            "singleEvents": "true",
            "orderBy": "startTime",
        }, timeout=10)
        resp.raise_for_status()

        visits = []
        for event in resp.json().get("items", []):
            start_str = event.get("start", {}).get("dateTime")
            end_str = event.get("end", {}).get("dateTime")
            summary = event.get("summary", "").strip()
            if not start_str or not end_str or not summary:
                continue
            visits.append(NormalizedVisit(
                recipient_name=summary,
                start_time=datetime.fromisoformat(start_str),
                end_time=datetime.fromisoformat(end_str),
                source="google",
            ))
        return visits
