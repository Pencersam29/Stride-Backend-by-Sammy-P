from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional

import httpx

from . import BaseCalendarAdapter, NormalizedVisit

# WellSky (ClearCare) REST API.
# Auth: API key or org-level OAuth depending on subscription tier.
# If access_token is provided it takes precedence over api_key.
_DEFAULT_BASE = "https://api.clearcare.com"


class WellSkyAdapter(BaseCalendarAdapter):

    def lookup_caregiver_by_email(self, email: str, *, api_key: Optional[str] = None,
                                   access_token: Optional[str] = None,
                                   base_url: Optional[str] = None, **_) -> Optional[str]:
        base = (base_url or _DEFAULT_BASE).rstrip("/")
        headers = _auth_headers(api_key, access_token)
        try:
            resp = httpx.get(
                f"{base}/api/v1/workers",
                headers=headers,
                params={"email": email, "limit": 1},
                timeout=10,
            )
            resp.raise_for_status()
            items = resp.json().get("data", [])
            return str(items[0]["id"]) if items else None
        except (httpx.HTTPError, KeyError, IndexError):
            return None

    def fetch_visits(self, target_date: date, *, caregiver_external_id: str,
                     api_key: Optional[str] = None, access_token: Optional[str] = None,
                     base_url: Optional[str] = None, **_) -> list[NormalizedVisit]:
        base = (base_url or _DEFAULT_BASE).rstrip("/")
        headers = _auth_headers(api_key, access_token)
        date_str = target_date.isoformat()

        resp = httpx.get(
            f"{base}/api/v1/shifts",
            headers=headers,
            params={
                "workerId": caregiver_external_id,
                "startDate": date_str,
                "endDate": date_str,
            },
            timeout=10,
        )
        resp.raise_for_status()

        visits = []
        for shift in resp.json().get("data", []):
            client_name = shift.get("clientName", "").strip()
            start_str = shift.get("scheduledStart")
            end_str = shift.get("scheduledEnd")
            if not client_name or not start_str or not end_str:
                continue
            visits.append(NormalizedVisit(
                recipient_name=client_name,
                start_time=_parse_dt(start_str),
                end_time=_parse_dt(end_str),
                source="wellsky",
            ))
        return visits


def _auth_headers(api_key: Optional[str], access_token: Optional[str]) -> dict:
    if access_token:
        return {"Authorization": f"Bearer {access_token}"}
    if api_key:
        return {"Authorization": f"Bearer {api_key}"}
    raise ValueError("WellSky adapter requires api_key or access_token")


def _parse_dt(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt
