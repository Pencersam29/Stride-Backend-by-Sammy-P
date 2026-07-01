from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional

import httpx

from . import BaseCalendarAdapter, NormalizedVisit

# Connecteam REST API — org-level API key auth.
_DEFAULT_BASE = "https://api.connecteam.com"


class ConnecteamAdapter(BaseCalendarAdapter):

    def lookup_caregiver_by_email(self, email: str, *, api_key: str,
                                   base_url: Optional[str] = None, **_) -> Optional[str]:
        base = (base_url or _DEFAULT_BASE).rstrip("/")
        try:
            resp = httpx.get(
                f"{base}/api/v1/users",
                headers={"Authorization": f"Bearer {api_key}"},
                params={"email": email, "limit": 1},
                timeout=10,
            )
            resp.raise_for_status()
            items = resp.json().get("data", [])
            return str(items[0]["id"]) if items else None
        except (httpx.HTTPError, KeyError, IndexError):
            return None

    def fetch_visits(self, target_date: date, *, api_key: str, caregiver_external_id: str,
                     base_url: Optional[str] = None, **_) -> list[NormalizedVisit]:
        base = (base_url or _DEFAULT_BASE).rstrip("/")

        resp = httpx.get(
            f"{base}/api/v1/schedule",
            headers={"Authorization": f"Bearer {api_key}"},
            params={
                "userId": caregiver_external_id,
                "date": target_date.isoformat(),
            },
            timeout=10,
        )
        resp.raise_for_status()

        visits = []
        for shift in resp.json().get("data", []):
            client_name = shift.get("title", "").strip()
            start_str = shift.get("startTime")
            end_str = shift.get("endTime")
            if not client_name or not start_str or not end_str:
                continue
            visits.append(NormalizedVisit(
                recipient_name=client_name,
                start_time=_parse_dt(start_str),
                end_time=_parse_dt(end_str),
                source="connecteam",
            ))
        return visits


def _parse_dt(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt
