from __future__ import annotations

from datetime import date, datetime, timezone, timedelta
from urllib.parse import urlencode

import httpx

from . import BaseCalendarAdapter, NormalizedVisit
from ....config import settings

_AUTH_BASE = "https://login.microsoftonline.com"
_GRAPH_URL = "https://graph.microsoft.com/v1.0/me/calendarView"
_SCOPES = "Calendars.Read offline_access"


def build_oauth_url(state: str) -> str:
    params = {
        "client_id": settings.MICROSOFT_CLIENT_ID,
        "redirect_uri": settings.MICROSOFT_REDIRECT_URI,
        "response_type": "code",
        "scope": _SCOPES,
        "state": state,
    }
    tenant = settings.MICROSOFT_TENANT_ID
    return f"{_AUTH_BASE}/{tenant}/oauth2/v2.0/authorize?{urlencode(params)}"


def exchange_code(code: str) -> dict:
    tenant = settings.MICROSOFT_TENANT_ID
    resp = httpx.post(f"{_AUTH_BASE}/{tenant}/oauth2/v2.0/token", data={
        "code": code,
        "client_id": settings.MICROSOFT_CLIENT_ID,
        "client_secret": settings.MICROSOFT_CLIENT_SECRET,
        "redirect_uri": settings.MICROSOFT_REDIRECT_URI,
        "grant_type": "authorization_code",
    }, timeout=10)
    resp.raise_for_status()
    return resp.json()


def refresh_access_token(refresh_token: str) -> dict:
    tenant = settings.MICROSOFT_TENANT_ID
    resp = httpx.post(f"{_AUTH_BASE}/{tenant}/oauth2/v2.0/token", data={
        "client_id": settings.MICROSOFT_CLIENT_ID,
        "client_secret": settings.MICROSOFT_CLIENT_SECRET,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }, timeout=10)
    resp.raise_for_status()
    return resp.json()


class OutlookCalendarAdapter(BaseCalendarAdapter):
    def fetch_visits(self, target_date: date, *, access_token: str, **_) -> list[NormalizedVisit]:
        day_start = datetime(target_date.year, target_date.month, target_date.day,
                             tzinfo=timezone.utc)
        day_end = day_start + timedelta(days=1)

        resp = httpx.get(_GRAPH_URL, headers={"Authorization": f"Bearer {access_token}"}, params={
            "startDateTime": day_start.isoformat(),
            "endDateTime": day_end.isoformat(),
            "$select": "subject,start,end",
            "$orderby": "start/dateTime",
            "$top": "50",
        }, timeout=10)
        resp.raise_for_status()

        visits = []
        for event in resp.json().get("value", []):
            subject = event.get("subject", "").strip()
            start_str = event.get("start", {}).get("dateTime")
            end_str = event.get("end", {}).get("dateTime")
            if not subject or not start_str or not end_str:
                continue
            # Graph returns times without timezone suffix when queried with UTC params
            start_dt = datetime.fromisoformat(start_str)
            end_dt = datetime.fromisoformat(end_str)
            if start_dt.tzinfo is None:
                start_dt = start_dt.replace(tzinfo=timezone.utc)
            if end_dt.tzinfo is None:
                end_dt = end_dt.replace(tzinfo=timezone.utc)
            visits.append(NormalizedVisit(
                recipient_name=subject,
                start_time=start_dt,
                end_time=end_dt,
                source="outlook",
            ))
        return visits
