import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, DateTime, Enum as SAEnum, ForeignKey, JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum

from .base import Base, UUIDMixin, TimestampMixin


class DivisionType(str, enum.Enum):
    RETIREMENT_HOME = "retirement_home"
    HOMECARE_PROVIDER = "homecare_provider"


class DivisionStatus(str, enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    DELETED = "deleted"


class Division(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "divisions"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    division_type: Mapped[DivisionType] = mapped_column(
        SAEnum(DivisionType, name="division_type", values_callable=lambda x: [e.value for e in x]), nullable=False
    )
    manager_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", use_alter=True), nullable=True
    )
    status: Mapped[DivisionStatus] = mapped_column(
        SAEnum(DivisionStatus, name="division_status", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=DivisionStatus.ACTIVE,
    )
    # Location fields — used for billing invoicing and population-level data licensing
    address_line1: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    province: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    postal_code: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    billing_contact_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    # Per-location seat tracking for per-division billing
    total_seats: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    used_seats: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    settings: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True, default=dict)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    organization: Mapped["Organization"] = relationship("Organization", back_populates="divisions")
    users: Mapped[list["User"]] = relationship(
        "User",
        foreign_keys="User.division_id",
        back_populates="division",
    )
    manager: Mapped[Optional["User"]] = relationship(
        "User",
        foreign_keys=[manager_id],
        primaryjoin="Division.manager_id == User.id",
    )
    assignments: Mapped[list["Assignment"]] = relationship("Assignment", back_populates="division")
