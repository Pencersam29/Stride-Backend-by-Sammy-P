from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional


@dataclass
class NormalizedVisit:
    recipient_name: str
    start_time: datetime
    end_time: datetime
    source: str
    recipient_id: Optional[str] = None  # filled in after name matching


@dataclass
class OAuthCredentials:
    access_token: str
    refresh_token: Optional[str] = None
    token_expires_at: Optional[datetime] = None


@dataclass
class OrgCredentials:
    api_key: Optional[str] = None
    access_token: Optional[str] = None
    refresh_token: Optional[str] = None
    token_expires_at: Optional[datetime] = None
    client_id: Optional[str] = None
    client_secret: Optional[str] = None
    base_url: Optional[str] = None


class BaseCalendarAdapter(ABC):
    """All adapters fetch a list of visits for a single day and return them normalized."""

    @abstractmethod
    def fetch_visits(self, target_date: date, **kwargs) -> list[NormalizedVisit]:
        ...

    def lookup_caregiver_by_email(self, email: str, **kwargs) -> Optional[str]:
        """Return the platform's external employee ID for this email, or None if not found / not supported."""
        return None
