"""
Family progress sharing — consumer-only feature.

Two-sided connection: sharer (older adult client) grants a follower (family member)
read-only, redacted access to their progress. The sharer always controls the relationship.

Separate from the B2B caregiver/organization dashboard.
"""
import uuid
import secrets
from datetime import datetime, date, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import get_current_user
from ..models.user import User, UserType
from ..models.stride import Stride, UserProgress, Stage
from ..models.content import Exercise
from ..models.family_sharing import (
    FamilyConnection, FamilyInviteLink,
    ConnectionStatus, NotificationFrequency, InvitedBy, LinkType,
)
from ..models.compliance import AuditLog, ActorType
from ..schemas.family_sharing import (
    InviteLinkResponse, InviteLinkResolveResponse,
    ConnectionResponse, NotificationFrequencyUpdate,
    SharerProgressCard, SharerProgressDetail, RecentActivityItem,
)

router = APIRouter(prefix="/family", tags=["Family Sharing"])

INVITE_LINK_TTL_DAYS = 7


# ── Helpers ───────────────────────────────────────────────────────────────────

def _display_name(full_name: str) -> str:
    """Returns 'FirstName L.' format."""
    parts = full_name.strip().split()
    if len(parts) >= 2:
        return f"{parts[0]} {parts[1][0]}."
    return parts[0] if parts else "Unknown"


def _strides_since(db: Session, user_id: uuid.UUID, since: datetime) -> int:
    return db.query(Stride).filter(
        Stride.user_id == user_id,
        Stride.completed_at >= since,
    ).count()


def _cognitive_trend(db: Session, user_id: uuid.UUID) -> str:
    """Returns a relative label — never exposes raw scores."""
    recent = (
        db.query(Stride.points_cognition)
        .filter(Stride.user_id == user_id)
        .order_by(Stride.completed_at.desc())
        .limit(10)
        .all()
    )
    if len(recent) < 3:
        return "just getting started"
    scores = [r[0] for r in recent]
    # Compare first half vs second half of recent window
    mid = len(scores) // 2
    older_avg = sum(scores[mid:]) / len(scores[mid:])
    newer_avg = sum(scores[:mid]) / len(scores[:mid])
    if newer_avg > older_avg * 1.05:
        return "improving"
    return "maintaining"


def _get_active_connection(db: Session, sharer_id: uuid.UUID, follower_id: uuid.UUID) -> Optional[FamilyConnection]:
    return db.query(FamilyConnection).filter(
        FamilyConnection.sharer_user_id == sharer_id,
        FamilyConnection.follower_user_id == follower_id,
        FamilyConnection.status == ConnectionStatus.ACTIVE,
    ).first()


def _require_sharer(user: User) -> None:
    if user.user_type not in (UserType.CLIENT,):
        raise HTTPException(status_code=403, detail="Only client accounts can share progress")


def _require_follower(user: User) -> None:
    if user.user_type != UserType.FAMILY_MEMBER:
        raise HTTPException(status_code=403, detail="Only family member accounts can follow sharers")


def _send_notification_stub(event: str, recipient_id: uuid.UUID, data: dict) -> None:
    """Stub — wire to push notification service when delivery infrastructure is ready."""
    pass


# ── Invite Links — public ─────────────────────────────────────────────────────

@router.get(
    "/invite-links/resolve/{token}",
    response_model=InviteLinkResolveResponse,
    summary="Resolve an invite token (public)",
)
def resolve_invite_link(token: str, db: Session = Depends(get_db)):
    """Public endpoint. Returns creator info so the app can show the accept/join UI.
    Does not consume the token.
    """
    link = db.query(FamilyInviteLink).filter(FamilyInviteLink.token == token).first()
    if not link:
        raise HTTPException(status_code=404, detail="This link is invalid or has already been used.")
    if link.used:
        raise HTTPException(
            status_code=410,
            detail="This link has already been used. Ask your family member to send you a new one.",
        )
    if link.expires_at < datetime.now(timezone.utc):
        raise HTTPException(
            status_code=410,
            detail="This link has expired. Ask your family member to send you a new one.",
        )

    creator = db.query(User).filter(User.id == link.created_by_user_id, User.deleted_at.is_(None)).first()
    if not creator:
        raise HTTPException(status_code=410, detail="This link is no longer active.")

    # For follower-to-sharer links, show the follower's full name so the sharer can make an informed decision.
    # For sharer-to-follower links, show only first name (enough for the join prompt).
    if link.link_type == LinkType.FOLLOWER_TO_SHARER:
        display = creator.name
    else:
        parts = creator.name.strip().split()
        display = parts[0] if parts else creator.name

    return InviteLinkResolveResponse(
        token=token,
        link_type=link.link_type,
        creator_display_name=display,
        creator_user_id=creator.id,
        expires_at=link.expires_at,
    )


# ── Invite Links — authenticated ──────────────────────────────────────────────

@router.post(
    "/invite-links",
    response_model=InviteLinkResponse,
    status_code=201,
    summary="Generate an invite link",
)
def create_invite_link(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create (or reuse) an active invite link for the current user.

    - CLIENT users get a SHARER_TO_FOLLOWER link (family member will accept to follow them)
    - FAMILY_MEMBER users get a FOLLOWER_TO_SHARER link (sharer will accept to be followed)
    """
    if current_user.user_type == UserType.CLIENT:
        link_type = LinkType.SHARER_TO_FOLLOWER
    elif current_user.user_type == UserType.FAMILY_MEMBER:
        link_type = LinkType.FOLLOWER_TO_SHARER
    else:
        raise HTTPException(status_code=403, detail="Provider accounts cannot use family sharing")

    # Reuse existing active link if one exists
    existing = (
        db.query(FamilyInviteLink)
        .filter(
            FamilyInviteLink.created_by_user_id == current_user.id,
            FamilyInviteLink.link_type == link_type,
            FamilyInviteLink.used.is_(False),
            FamilyInviteLink.expires_at > datetime.now(timezone.utc),
        )
        .first()
    )
    if existing:
        return InviteLinkResponse.model_validate(existing)

    link = FamilyInviteLink(
        token=secrets.token_urlsafe(32),
        created_by_user_id=current_user.id,
        link_type=link_type,
        expires_at=datetime.now(timezone.utc) + timedelta(days=INVITE_LINK_TTL_DAYS),
        used=False,
    )
    db.add(link)
    db.commit()
    db.refresh(link)
    return InviteLinkResponse.model_validate(link)


@router.get(
    "/invite-links/mine",
    response_model=Optional[InviteLinkResponse],
    summary="Get current active invite link (or null)",
)
def get_my_invite_link(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns the current user's active, unused invite link, if any."""
    if current_user.user_type == UserType.CLIENT:
        link_type = LinkType.SHARER_TO_FOLLOWER
    elif current_user.user_type == UserType.FAMILY_MEMBER:
        link_type = LinkType.FOLLOWER_TO_SHARER
    else:
        raise HTTPException(status_code=403, detail="Provider accounts cannot use family sharing")

    link = (
        db.query(FamilyInviteLink)
        .filter(
            FamilyInviteLink.created_by_user_id == current_user.id,
            FamilyInviteLink.link_type == link_type,
            FamilyInviteLink.used.is_(False),
            FamilyInviteLink.expires_at > datetime.now(timezone.utc),
        )
        .first()
    )
    return InviteLinkResponse.model_validate(link) if link else None


@router.post(
    "/invite-links/{token}/accept",
    response_model=ConnectionResponse,
    summary="Accept an invite (creates the connection)",
)
def accept_invite(
    token: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """The current user accepts the invite.

    - FOLLOWER_TO_SHARER link: current_user must be the target sharer (CLIENT)
    - SHARER_TO_FOLLOWER link: current_user is the family member becoming the follower (FAMILY_MEMBER)
    """
    link = db.query(FamilyInviteLink).filter(FamilyInviteLink.token == token).first()
    if not link or link.used:
        raise HTTPException(status_code=400, detail="This invite link is invalid or has already been used.")
    if link.expires_at < datetime.now(timezone.utc):
        raise HTTPException(
            status_code=410,
            detail="This link has expired. Ask your family member to send you a new one.",
        )
    if link.created_by_user_id == current_user.id:
        raise HTTPException(status_code=400, detail="You cannot accept your own invite link.")

    creator = db.query(User).filter(User.id == link.created_by_user_id, User.deleted_at.is_(None)).first()
    if not creator:
        raise HTTPException(status_code=410, detail="The account associated with this link no longer exists.")

    if link.link_type == LinkType.FOLLOWER_TO_SHARER:
        # Follower sent this link; current_user is accepting as the sharer
        if current_user.user_type != UserType.CLIENT:
            raise HTTPException(
                status_code=403,
                detail="Only client accounts can accept follower requests.",
            )
        sharer_id = current_user.id
        follower_id = creator.id
        invited_by = InvitedBy.FOLLOWER
    else:
        # Sharer sent this link; current_user is accepting as a follower
        if current_user.user_type != UserType.FAMILY_MEMBER:
            raise HTTPException(
                status_code=403,
                detail="Only family member accounts can accept sharer invites.",
            )
        sharer_id = creator.id
        follower_id = current_user.id
        invited_by = InvitedBy.SHARER

    # uq_connection is unique on (sharer_user_id, follower_user_id) across all statuses,
    # so a previously revoked connection must be reactivated rather than re-inserted.
    existing = db.query(FamilyConnection).filter(
        FamilyConnection.sharer_user_id == sharer_id,
        FamilyConnection.follower_user_id == follower_id,
    ).first()
    if existing and existing.status == ConnectionStatus.ACTIVE:
        raise HTTPException(status_code=409, detail="This connection already exists.")

    now = datetime.now(timezone.utc)
    if existing:
        connection = existing
        connection.status = ConnectionStatus.ACTIVE
        connection.notification_frequency = NotificationFrequency.WEEKLY
        connection.invited_by = invited_by
        connection.accepted_at = now
    else:
        connection = FamilyConnection(
            sharer_user_id=sharer_id,
            follower_user_id=follower_id,
            status=ConnectionStatus.ACTIVE,
            notification_frequency=NotificationFrequency.WEEKLY,
            invited_by=invited_by,
            accepted_at=now,
        )
        db.add(connection)

    link.used = True
    link.linked_to_user_id = current_user.id

    db.add(AuditLog(
        actor_id=current_user.id, actor_type=ActorType.USER,
        action="family_connection_accepted", resource_type="connection",
        resource_id=connection.id, created_at=now,
    ))
    db.commit()
    db.refresh(connection)

    sharer = db.query(User).filter(User.id == sharer_id).first()
    follower = db.query(User).filter(User.id == follower_id).first()

    # Notify sharer that a follower is now connected
    _send_notification_stub(
        "connection_activated",
        sharer_id,
        {"follower_name": follower.name if follower else "Someone"},
    )

    return _build_connection_response(connection, db)


@router.post(
    "/invite-links/{token}/decline",
    status_code=204,
    summary="Decline a follower's invite (sharer only)",
)
def decline_invite(
    token: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Sharer declines a follower's request. The follower is not notified — they see neutral 'pending' state."""
    link = db.query(FamilyInviteLink).filter(FamilyInviteLink.token == token).first()
    if not link or link.used:
        raise HTTPException(status_code=400, detail="This invite link is invalid or has already been used.")
    if link.link_type != LinkType.FOLLOWER_TO_SHARER:
        raise HTTPException(status_code=400, detail="Only follower-to-sharer invites can be declined.")
    if current_user.user_type != UserType.CLIENT:
        raise HTTPException(status_code=403, detail="Only client accounts can decline follower requests.")

    now = datetime.now(timezone.utc)
    link.used = True
    link.linked_to_user_id = current_user.id

    db.add(AuditLog(
        actor_id=current_user.id, actor_type=ActorType.USER,
        action="family_invite_declined", resource_type="invite_link",
        resource_id=link.id, created_at=now,
    ))
    db.commit()


# ── Sharer — manage followers ─────────────────────────────────────────────────

@router.get(
    "/connections",
    response_model=list[ConnectionResponse],
    summary="List my followers (sharer view)",
)
def list_connections(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_sharer(current_user)
    connections = (
        db.query(FamilyConnection)
        .filter(
            FamilyConnection.sharer_user_id == current_user.id,
            FamilyConnection.status != ConnectionStatus.REVOKED,
        )
        .order_by(FamilyConnection.created_at.desc())
        .all()
    )
    return [_build_connection_response(c, db) for c in connections]


@router.patch(
    "/connections/{connection_id}",
    response_model=ConnectionResponse,
    summary="Update notification frequency (follower only)",
)
def update_connection(
    connection_id: uuid.UUID,
    body: NotificationFrequencyUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_follower(current_user)
    connection = db.query(FamilyConnection).filter(FamilyConnection.id == connection_id).first()
    if not connection:
        raise HTTPException(status_code=404, detail="Connection not found.")
    if connection.follower_user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied.")
    if connection.status != ConnectionStatus.ACTIVE:
        raise HTTPException(status_code=400, detail="Connection is not active.")
    connection.notification_frequency = body.notification_frequency
    db.commit()
    db.refresh(connection)
    return _build_connection_response(connection, db)


@router.delete(
    "/connections/{connection_id}",
    status_code=204,
    summary="Revoke a follower's access (sharer only)",
)
def revoke_connection(
    connection_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_sharer(current_user)
    connection = _get_my_connection_as_sharer(connection_id, current_user.id, db)
    connection.status = ConnectionStatus.REVOKED

    db.add(AuditLog(
        actor_id=current_user.id, actor_type=ActorType.USER,
        action="family_connection_revoked", resource_type="connection",
        resource_id=connection_id, created_at=datetime.now(timezone.utc),
    ))
    db.commit()


# ── Follower — view sharers ───────────────────────────────────────────────────

@router.get(
    "/following",
    response_model=list[SharerProgressCard],
    summary="List sharers I follow (follower view)",
)
def list_following(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_follower(current_user)
    connections = (
        db.query(FamilyConnection)
        .filter(
            FamilyConnection.follower_user_id == current_user.id,
            FamilyConnection.status == ConnectionStatus.ACTIVE,
        )
        .all()
    )
    return [_build_progress_card(c, db) for c in connections]


@router.get(
    "/following/{sharer_id}",
    response_model=SharerProgressDetail,
    summary="Detailed progress view for a sharer (follower view)",
)
def get_sharer_detail(
    sharer_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_follower(current_user)
    connection = _get_active_connection(db, sharer_id, current_user.id)
    if not connection:
        raise HTTPException(status_code=404, detail="Connection not found or access has been revoked.")
    return _build_progress_detail(connection, db)


# ── Internal builders ─────────────────────────────────────────────────────────

def _get_my_connection_as_sharer(
    connection_id: uuid.UUID, sharer_id: uuid.UUID, db: Session
) -> FamilyConnection:
    connection = db.query(FamilyConnection).filter(FamilyConnection.id == connection_id).first()
    if not connection:
        raise HTTPException(status_code=404, detail="Connection not found.")
    if connection.sharer_user_id != sharer_id:
        raise HTTPException(status_code=403, detail="Access denied.")
    if connection.status == ConnectionStatus.REVOKED:
        raise HTTPException(status_code=400, detail="This connection has already been revoked.")
    return connection


def _build_connection_response(connection: FamilyConnection, db: Session) -> ConnectionResponse:
    follower = db.query(User).filter(User.id == connection.follower_user_id).first()
    return ConnectionResponse(
        id=connection.id,
        follower_user_id=connection.follower_user_id,
        follower_name=follower.name if follower else "Unknown",
        status=connection.status,
        notification_frequency=connection.notification_frequency,
        invited_by=connection.invited_by,
        accepted_at=connection.accepted_at,
        created_at=connection.created_at,
    )


def _build_progress_card(connection: FamilyConnection, db: Session) -> SharerProgressCard:
    sharer = db.query(User).filter(User.id == connection.sharer_user_id).first()
    progress = db.query(UserProgress).filter(UserProgress.user_id == connection.sharer_user_id).first()
    stage = db.query(Stage).filter(Stage.id == progress.current_stage_id).first() if progress and progress.current_stage_id else None

    now = datetime.now(timezone.utc)
    week_ago = now - timedelta(days=7)
    last_stride = (
        db.query(Stride)
        .filter(Stride.user_id == connection.sharer_user_id)
        .order_by(Stride.completed_at.desc())
        .first()
    )

    return SharerProgressCard(
        connection_id=connection.id,
        sharer_user_id=connection.sharer_user_id,
        display_name=_display_name(sharer.name) if sharer else "Unknown",
        stage_name=stage.name if stage else None,
        current_level=progress.current_level if progress else 1,
        current_streak=progress.current_streak if progress else 0,
        last_activity_date=last_stride.completed_at.date() if last_stride else None,
        strides_this_week=_strides_since(db, connection.sharer_user_id, week_ago),
        status=connection.status,
    )


def _build_progress_detail(connection: FamilyConnection, db: Session) -> SharerProgressDetail:
    sharer = db.query(User).filter(User.id == connection.sharer_user_id).first()
    progress = db.query(UserProgress).filter(UserProgress.user_id == connection.sharer_user_id).first()
    stage = db.query(Stage).filter(Stage.id == progress.current_stage_id).first() if progress and progress.current_stage_id else None

    now = datetime.now(timezone.utc)
    week_ago = now - timedelta(days=7)
    month_ago = now - timedelta(days=30)

    recent_strides = (
        db.query(Stride)
        .filter(Stride.user_id == connection.sharer_user_id)
        .order_by(Stride.completed_at.desc())
        .limit(10)
        .all()
    )
    last_stride = recent_strides[0] if recent_strides else None

    exercise_titles: dict[uuid.UUID, str] = {}
    exercise_ids = [s.exercise_id for s in recent_strides if s.exercise_id]
    if exercise_ids:
        rows = db.query(Exercise.id, Exercise.title).filter(Exercise.id.in_(exercise_ids)).all()
        exercise_titles = {row.id: row.title for row in rows}

    return SharerProgressDetail(
        connection_id=connection.id,
        sharer_user_id=connection.sharer_user_id,
        display_name=_display_name(sharer.name) if sharer else "Unknown",
        stage_name=stage.name if stage else None,
        stage_number=stage.stage_number if stage else None,
        current_level=progress.current_level if progress else 1,
        current_streak=progress.current_streak if progress else 0,
        longest_streak=progress.longest_streak if progress else 0,
        total_strides=progress.total_strides if progress else 0,
        last_activity_date=last_stride.completed_at.date() if last_stride else None,
        strides_this_week=_strides_since(db, connection.sharer_user_id, week_ago),
        strides_this_month=_strides_since(db, connection.sharer_user_id, month_ago),
        cognitive_trend=_cognitive_trend(db, connection.sharer_user_id),
        recent_activity=[
            RecentActivityItem(
                completed_at=s.completed_at.date(),
                exercise_title=exercise_titles.get(s.exercise_id) if s.exercise_id else None,
            )
            for s in recent_strides
        ],
    )
