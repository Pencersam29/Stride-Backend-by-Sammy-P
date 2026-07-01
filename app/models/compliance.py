import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import String, DateTime, Enum as SAEnum, ForeignKey, JSON, Text
from sqlalchemy.dialects.postgresql import UUID, INET
from sqlalchemy.orm import Mapped, mapped_column
import enum

from .base import Base, UUIDMixin, TimestampMixin


class DataRequestType(str, enum.Enum):
    ACCESS = "access"
    DELETION = "deletion"


class DataRequestStatus(str, enum.Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class ActorType(str, enum.Enum):
    USER = "user"
    ADMIN = "admin"


class DataRequest(Base, UUIDMixin, TimestampMixin):
    """PIPEDA/Law 25 compliance: tracks access and deletion requests."""
    __tablename__ = "data_requests"

    request_type: Mapped[DataRequestType] = mapped_column(
        SAEnum(DataRequestType, name="data_request_type", values_callable=lambda x: [e.value for e in x]), nullable=False
    )
    requester_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    requester_type: Mapped[ActorType] = mapped_column(
        SAEnum(ActorType, name="actor_type", values_callable=lambda x: [e.value for e in x]), nullable=False
    )
    subject_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True
    )
    status: Mapped[DataRequestStatus] = mapped_column(
        SAEnum(DataRequestStatus, name="data_request_status", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=DataRequestStatus.PENDING,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    fulfilled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    fulfilled_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)


class UserConsent(Base, UUIDMixin):
    """Tracks acceptance of versioned legal/compliance documents."""
    __tablename__ = "user_consents"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_type: Mapped[str] = mapped_column(String(100), nullable=False)
    document_version: Mapped[str] = mapped_column(String(20), nullable=False)
    accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ip_address: Mapped[Optional[str]] = mapped_column(INET, nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class AuditLog(Base, UUIDMixin):
    """Audit trail for write operations and sensitive data access."""
    __tablename__ = "audit_logs"

    actor_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    actor_type: Mapped[ActorType] = mapped_column(
        SAEnum(ActorType, name="audit_actor_type", values_callable=lambda x: [e.value for e in x], create_constraint=False), nullable=False
    )
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    details: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
