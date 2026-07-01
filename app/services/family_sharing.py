"""
Service functions for family sharing — called by other routers (privacy, users)
to keep connection state consistent when accounts are deleted.
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from ..models.family_sharing import FamilyConnection, ConnectionStatus
from ..models.user import User


def teardown_user_connections(db: Session, user_id: uuid.UUID, user_name: str) -> None:
    """Clean up family connections when an account is being deleted.

    - Sharer deleting: revoke all follower connections and send notification stubs.
    - Follower deleting: silently remove their connections (no sharer notification per spec).
    """
    now = datetime.now(timezone.utc)

    # Sharer is deleting — followers need to know their connection is gone
    sharer_connections = (
        db.query(FamilyConnection)
        .filter(
            FamilyConnection.sharer_user_id == user_id,
            FamilyConnection.status == ConnectionStatus.ACTIVE,
        )
        .all()
    )
    for conn in sharer_connections:
        conn.status = ConnectionStatus.REVOKED
        # TODO: deliver push notification to conn.follower_user_id:
        # f"{user_name}'s account is no longer active. Your connection has ended."

    # Follower is deleting — silently sever connections on the sharer side
    follower_connections = (
        db.query(FamilyConnection)
        .filter(FamilyConnection.follower_user_id == user_id)
        .all()
    )
    for conn in follower_connections:
        conn.status = ConnectionStatus.REVOKED
