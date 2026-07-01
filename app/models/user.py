import uuid
from datetime import datetime, date
from typing import Optional
from sqlalchemy import (
    String,
    Boolean,
    Date,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    JSON,
    Table,
    Column,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum

from .base import Base, UUIDMixin, TimestampMixin


class UserType(str, enum.Enum):
    PROVIDER = "provider"
    CLIENT = "client"
    FAMILY_MEMBER = "family_member"


class UserStatus(str, enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    PENDING = "pending"
    DELETED = "deleted"


class ProviderRoleEnum(str, enum.Enum):
    PSW = "psw"
    LW = "lw"
    ADMIN = "admin"
    MANAGER = "manager"


class NotificationPreference(str, enum.Enum):
    MORNING = "morning"
    AFTERNOON = "afternoon"
    EVENING = "evening"


class SubscriptionStatus(str, enum.Enum):
    FREE = "free"
    ACTIVE = "active"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class User(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "users"

    email: Mapped[Optional[str]] = mapped_column(String(255), unique=True, nullable=True, index=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), unique=True, nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    user_type: Mapped[UserType] = mapped_column(
        SAEnum(UserType, name="user_type", values_callable=lambda x: [e.value for e in x]), nullable=False
    )
    organization_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=True, index=True
    )
    division_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("divisions.id", use_alter=True),
        nullable=True,
        index=True,
    )
    status: Mapped[UserStatus] = mapped_column(
        SAEnum(UserStatus, name="user_status", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=UserStatus.PENDING,
    )
    date_of_birth: Mapped[date] = mapped_column(Date, nullable=False)
    avatar_url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    bio: Mapped[Optional[str]] = mapped_column(String(2048), nullable=True)
    notification_preference: Mapped[Optional[NotificationPreference]] = mapped_column(
        SAEnum(NotificationPreference, name="notification_preference", values_callable=lambda x: [e.value for e in x]), nullable=True
    )
    subscription_status: Mapped[SubscriptionStatus] = mapped_column(
        SAEnum(SubscriptionStatus, name="user_subscription_status", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=SubscriptionStatus.FREE,
    )
    subscription_end_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    password_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    otp_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    otp_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    organization: Mapped[Optional["Organization"]] = relationship(
        "Organization", back_populates="users"
    )
    division: Mapped[Optional["Division"]] = relationship(
        "Division",
        foreign_keys=[division_id],
        back_populates="users",
    )
    provider_roles: Mapped[list["ProviderRole"]] = relationship(
        "ProviderRole", back_populates="user", cascade="all, delete-orphan"
    )
    client_assignments: Mapped[list["Assignment"]] = relationship(
        "Assignment", foreign_keys="Assignment.client_id", back_populates="client"
    )
    provider_assignments: Mapped[list["Assignment"]] = relationship(
        "Assignment", foreign_keys="Assignment.provider_id", back_populates="provider"
    )
    strides: Mapped[list["Stride"]] = relationship("Stride", back_populates="user")
    progress: Mapped[Optional["UserProgress"]] = relationship(
        "UserProgress", back_populates="user", uselist=False
    )
    quiz_results: Mapped[list["QuizResult"]] = relationship("QuizResult", back_populates="user")
    badges: Mapped[list["UserBadge"]] = relationship("UserBadge", back_populates="user")
    family_links_as_client: Mapped[list["FamilyLink"]] = relationship(
        "FamilyLink", foreign_keys="FamilyLink.client_id", back_populates="client"
    )
    family_links_as_family: Mapped[list["FamilyLink"]] = relationship(
        "FamilyLink", foreign_keys="FamilyLink.family_member_id", back_populates="family_member"
    )
    connections_as_sharer: Mapped[list["FamilyConnection"]] = relationship(
        "FamilyConnection", foreign_keys="FamilyConnection.sharer_user_id", back_populates="sharer"
    )
    connections_as_follower: Mapped[list["FamilyConnection"]] = relationship(
        "FamilyConnection", foreign_keys="FamilyConnection.follower_user_id", back_populates="follower"
    )
    invite_links_created: Mapped[list["FamilyInviteLink"]] = relationship(
        "FamilyInviteLink", foreign_keys="FamilyInviteLink.created_by_user_id", back_populates="created_by"
    )


class ProviderRole(Base, UUIDMixin):
    __tablename__ = "provider_roles"
    __table_args__ = (UniqueConstraint("user_id", "role", name="uq_provider_role"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[ProviderRoleEnum] = mapped_column(
        SAEnum(ProviderRoleEnum, name="provider_role_enum", values_callable=lambda x: [e.value for e in x]), nullable=False
    )

    user: Mapped["User"] = relationship("User", back_populates="provider_roles")


class FamilyLink(Base, UUIDMixin, TimestampMixin):
    """Links a family member account to the client they can observe."""
    __tablename__ = "family_links"
    __table_args__ = (UniqueConstraint("family_member_id", "client_id", name="uq_family_link"),)

    family_member_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    client_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    invited_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)

    family_member: Mapped["User"] = relationship(
        "User", foreign_keys=[family_member_id], back_populates="family_links_as_family"
    )
    client: Mapped["User"] = relationship(
        "User", foreign_keys=[client_id], back_populates="family_links_as_client"
    )
