import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
import enum

from .base import Base, UUIDMixin, TimestampMixin


class AdminPrivilege(int, enum.Enum):
    SUPER_ADMIN = 0  # Full system access
    ADMIN = 1        # Manage orgs, content, users
    MODERATOR = 2    # Read + limited write
    READ_ONLY = 3    # Read only


class Admin(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "admins"

    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    privilege: Mapped[int] = mapped_column(Integer, nullable=False, default=AdminPrivilege.READ_ONLY)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("admins.id", use_alter=True), nullable=True
    )
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    otp_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    otp_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    password_reset_token: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    password_reset_expires: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    def can_modify(self) -> bool:
        return self.privilege <= AdminPrivilege.MODERATOR

    def is_super_admin(self) -> bool:
        return self.privilege == AdminPrivilege.SUPER_ADMIN
