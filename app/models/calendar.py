import enum
import uuid
from datetime import datetime, date
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, String, Text
from sqlalchemy import Enum as SAEnum, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, UUIDMixin, TimestampMixin


class CalendarPlatform(str, enum.Enum):
    GOOGLE = "google"
    OUTLOOK = "outlook"
    HHAEXCHANGE = "hhaexchange"
    WELLSKY = "wellsky"
    ALAYACARE = "alayacare"
    CONNECTEAM = "connecteam"


OAUTH_CAREGIVER_PLATFORMS = {CalendarPlatform.GOOGLE, CalendarPlatform.OUTLOOK}
ORG_MANAGED_PLATFORMS = {
    CalendarPlatform.HHAEXCHANGE,
    CalendarPlatform.WELLSKY,
    CalendarPlatform.ALAYACARE,
    CalendarPlatform.CONNECTEAM,
}


class CalendarConnection(Base, UUIDMixin, TimestampMixin):
    """Per-caregiver connection record for any calendar/scheduling platform."""
    __tablename__ = "calendar_connections"
    __table_args__ = (UniqueConstraint("user_id", "platform", name="uq_calendar_connection"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    platform: Mapped[CalendarPlatform] = mapped_column(
        SAEnum(CalendarPlatform, name="calendar_platform", values_callable=lambda x: [e.value for e in x]), nullable=False
    )
    is_connected: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # OAuth tokens — caregiver-level (Google, Outlook only)
    encrypted_access_token: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    encrypted_refresh_token: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    token_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Transient nonce stored during OAuth initiation; cleared on callback completion
    oauth_state: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)

    # Schedule cache — nulled at midnight via cache_date comparison
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cached_visits_json: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    cache_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    user: Mapped["User"] = relationship("User")


class OrgCalendarConfig(Base, UUIDMixin, TimestampMixin):
    """Org-level credentials for scheduling platform integrations (set by B2B admin)."""
    __tablename__ = "org_calendar_configs"
    __table_args__ = (UniqueConstraint("org_id", "platform", name="uq_org_calendar_config"),)

    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    platform: Mapped[CalendarPlatform] = mapped_column(
        SAEnum(CalendarPlatform, name="calendar_platform", values_callable=lambda x: [e.value for e in x]), nullable=False
    )

    # API key auth (HHAeXchange, Connecteam, WellSky API-key tier)
    encrypted_api_key: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # OAuth at org level (AlayaCare, WellSky OAuth tier, WellSky client creds)
    encrypted_client_id: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    encrypted_client_secret: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    encrypted_access_token: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    encrypted_refresh_token: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    token_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Some platforms have org-specific base URLs
    base_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    org: Mapped["Organization"] = relationship("Organization")


class CaregiverPlatformId(Base, UUIDMixin, TimestampMixin):
    """Maps a caregiver to their employee ID in an org-managed scheduling platform."""
    __tablename__ = "caregiver_platform_ids"
    __table_args__ = (UniqueConstraint("user_id", "platform", name="uq_caregiver_platform_id"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    platform: Mapped[CalendarPlatform] = mapped_column(
        SAEnum(CalendarPlatform, name="calendar_platform", values_callable=lambda x: [e.value for e in x]), nullable=False
    )
    external_id: Mapped[str] = mapped_column(String(255), nullable=False)

    user: Mapped["User"] = relationship("User")
