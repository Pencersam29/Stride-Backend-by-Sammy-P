from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional

import httpx

from . import BaseCalendarAdapter, NormalizedVisit

# AlayaCare REST API — org-level OAuth 2.0 (client credentials or authorization code).
# Access token is obtained at org level and stored in OrgCalendarConfig.
_DEFAULT_BASE = "https://api.alayacare.com"


def refresh_org_token(client_id: str, client_secret: str, refresh_token: str,
                       base_url: Optional[str] = None) -> dict:
    base = (base_url or _DEFAULT_BASE).rstrip("/")
    resp = httpx.post(f"{base}/oauth/token", data={
        "grant_type": "refresh_token",
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
    }, timeout=10)
    resp.raise_for_status()
    return resp.json()


class AlayaCareAdapter(BaseCalendarAdapter):

    def lookup_caregiver_by_email(self, email: str, *, access_token: str,
                                   base_url: Optional[str] = None, **_) -> Optional[str]:
        base = (base_url or _DEFAULT_BASE).rstrip("/")
        try:
            resp = httpx.get(
                f"{base}/api/v2/employees",
                headers={"Authorization": f"Bearer {access_token}"},
                params={"email": email, "per_page": 1},
                timeout=10,
            )
            resp.raise_for_status()
            items = resp.json().get("data", [])
            return str(items[0]["id"]) if items else None
        except (httpx.HTTPError, KeyError, IndexError):
            return None

    def fetch_visits(self, target_date: date, *, access_token: str, caregiver_external_id: str,
                     base_url: Optional[str] = None, **_) -> list[NormalizedVisit]:
        base = (base_url or _DEFAULT_BASE).rstrip("/")
        date_str = target_date.isoformat()

        resp = httpx.get(
            f"{base}/api/v2/schedule/visits",
            headers={"Authorization": f"Bearer {access_token}"},
            params={
                "employee_id": caregiver_external_id,
                "start_date": date_str,
                "end_date": date_str,
            },
            timeout=10,
        )
        resp.raise_for_status()

        visits = []
        for v in resp.json().get("data", []):
            client_name = v.get("clientName", "").strip()
            start_str = v.get("startTime")
            end_str = v.get("endTime")
            if not client_name or not start_str or not end_str:
                continue
            visits.append(NormalizedVisit(
                recipient_name=client_name,
                start_time=_parse_dt(start_str),
                end_time=_parse_dt(end_str),
                source="alayacare",
            ))
        return visits


def _parse_dt(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt
