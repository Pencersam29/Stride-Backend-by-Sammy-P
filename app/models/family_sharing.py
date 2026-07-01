import uuid
import enum
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Boolean, DateTime, Enum as SAEnum, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, UUIDMixin, TimestampMixin


class ConnectionStatus(str, enum.Enum):
    PENDING = "pending"
    ACTIVE = "active"
    REVOKED = "revoked"


class NotificationFrequency(str, enum.Enum):
    EVERY_ACTIVITY = "every_activity"
    WEEKLY = "weekly"
    MILESTONES_ONLY = "milestones_only"
    OFF = "off"


class InvitedBy(str, enum.Enum):
    SHARER = "sharer"
    FOLLOWER = "follower"


class LinkType(str, enum.Enum):
    SHARER_TO_FOLLOWER = "sharer_to_follower"   # sharer invites a family member
    FOLLOWER_TO_SHARER = "follower_to_sharer"   # family member requests to follow a sharer


class FamilyConnection(Base, UUIDMixin, TimestampMixin):
    """Consumer family sharing connection between an older adult (sharer) and a family member (follower)."""
    __tablename__ = "connections"
    __table_args__ = (UniqueConstraint("sharer_user_id", "follower_user_id", name="uq_connection"),)

    sharer_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    follower_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[ConnectionStatus] = mapped_column(
        SAEnum(ConnectionStatus, name="connection_status", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=ConnectionStatus.PENDING,
    )
    notification_frequency: Mapped[NotificationFrequency] = mapped_column(
        SAEnum(NotificationFrequency, name="notification_frequency_type", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=NotificationFrequency.WEEKLY,
    )
    invited_by: Mapped[InvitedBy] = mapped_column(
        SAEnum(InvitedBy, name="connection_invited_by", values_callable=lambda x: [e.value for e in x]), nullable=False
    )
    accepted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    sharer: Mapped["User"] = relationship(
        "User", foreign_keys=[sharer_user_id], back_populates="connections_as_sharer"
    )
    follower: Mapped["User"] = relationship(
        "User", foreign_keys=[follower_user_id], back_populates="connections_as_follower"
    )


class FamilyInviteLink(Base, UUIDMixin, TimestampMixin):
    """Single-use, 7-day invite token for establishing a family sharing connection.

    - created_by is the sharer → link_type = SHARER_TO_FOLLOWER (family member accepts to follow)
    - created_by is a family member → link_type = FOLLOWER_TO_SHARER (sharer accepts to be followed)
    """
    __tablename__ = "invite_links"

    token: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    linked_to_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    link_type: Mapped[LinkType] = mapped_column(
        SAEnum(LinkType, name="invite_link_type", values_callable=lambda x: [e.value for e in x]), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    created_by: Mapped["User"] = relationship(
        "User", foreign_keys=[created_by_user_id], back_populates="invite_links_created"
    )
    linked_to: Mapped[Optional["User"]] = relationship(
        "User", foreign_keys=[linked_to_user_id]
    )
