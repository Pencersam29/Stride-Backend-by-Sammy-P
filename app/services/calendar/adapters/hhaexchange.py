from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional

import httpx

from . import BaseCalendarAdapter, NormalizedVisit

# HHAeXchange REST API — endpoint paths validated against their documented API spec.
# Base URL is org-specific (stored in OrgCalendarConfig.base_url).
_DEFAULT_BASE = "https://api.hhaexchange.com"


class HHAeXchangeAdapter(BaseCalendarAdapter):

    def lookup_caregiver_by_email(self, email: str, *, api_key: str, base_url: Optional[str] = None, **_) -> Optional[str]:
        base = (base_url or _DEFAULT_BASE).rstrip("/")
        try:
            resp = httpx.get(
                f"{base}/v2/employees",
                headers={"X-API-Key": api_key},
                params={"email": email, "pageSize": 1},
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
        date_str = target_date.isoformat()

        resp = httpx.get(
            f"{base}/v2/visits",
            headers={"X-API-Key": api_key},
            params={
                "employeeId": caregiver_external_id,
                "startDate": date_str,
                "endDate": date_str,
            },
            timeout=10,
        )
        resp.raise_for_status()

        visits = []
        for v in resp.json().get("data", []):
            client_name = v.get("clientName", "").strip()
            start_str = v.get("scheduledStart")
            end_str = v.get("scheduledEnd")
            if not client_name or not start_str or not end_str:
                continue
            visits.append(NormalizedVisit(
                recipient_name=client_name,
                start_time=_parse_dt(start_str),
                end_time=_parse_dt(end_str),
                source="hhaexchange",
            ))
        return visits


def _parse_dt(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt
