"""
Privacy & Compliance endpoints — PIPEDA / Quebec Law 25.
Access/deletion requests are logged here. Fulfillment is currently manual (Sam Pencer).
"""
import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import get_current_user, get_current_admin, require_site_admin_write
from ..models.compliance import DataRequest, DataRequestType, DataRequestStatus, AuditLog, ActorType, UserConsent
from ..models.user import User, UserStatus
from ..services.family_sharing import teardown_user_connections
from ..schemas.compliance import DataRequestCreate, DataRequestResponse, UserDataExport, ConsentCreate, ConsentResponse, VALID_DOCUMENT_TYPES

router = APIRouter(prefix="/privacy", tags=["Privacy & Compliance"])


@router.post("/consent", response_model=ConsentResponse, status_code=201,
             summary="Record acceptance of a versioned compliance document")
def record_consent(
    body: ConsentCreate,
    request: Request,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if body.document_type not in VALID_DOCUMENT_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown document_type. Valid values: {sorted(VALID_DOCUMENT_TYPES)}",
        )
    ip = request.client.host if request.client else None
    consent = UserConsent(
        user_id=current_user.id,
        document_type=body.document_type,
        document_version=body.document_version,
        ip_address=ip,
        user_agent=body.user_agent,
    )
    db.add(consent)
    db.commit()
    db.refresh(consent)
    return ConsentResponse.model_validate(consent)


@router.post("/access-request", response_model=DataRequestResponse, status_code=201,
             summary="Submit a data access request (PIPEDA right of access)")
def submit_access_request(
    body: DataRequestCreate,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    subject_id = current_user.id  # Users may only request their own data
    req = DataRequest(
        request_type=DataRequestType.ACCESS,
        requester_id=current_user.id,
        requester_type=ActorType.USER,
        subject_user_id=subject_id,
        notes=body.notes,
        requested_at=datetime.now(timezone.utc),
    )
    db.add(req)
    db.add(AuditLog(
        actor_id=current_user.id, actor_type=ActorType.USER,
        action="submit_access_request", resource_type="data_request",
        created_at=datetime.now(timezone.utc),
    ))
    db.commit()
    db.refresh(req)
    return DataRequestResponse.model_validate(req)


@router.post("/deletion-request", response_model=DataRequestResponse, status_code=201,
             summary="Submit a data deletion request (PIPEDA right to erasure)")
def submit_deletion_request(
    body: DataRequestCreate,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    subject_id = current_user.id  # Users may only request their own data
    req = DataRequest(
        request_type=DataRequestType.DELETION,
        requester_id=current_user.id,
        requester_type=ActorType.USER,
        subject_user_id=subject_id,
        notes=body.notes,
        requested_at=datetime.now(timezone.utc),
    )
    db.add(req)
    db.add(AuditLog(
        actor_id=current_user.id, actor_type=ActorType.USER,
        action="submit_deletion_request", resource_type="data_request",
        created_at=datetime.now(timezone.utc),
    ))
    db.commit()
    db.refresh(req)
    return DataRequestResponse.model_validate(req)


@router.get("/requests", response_model=list[DataRequestResponse],
            summary="List all data requests (site admin only)")
def list_data_requests(
    admin=Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    requests = db.query(DataRequest).order_by(DataRequest.requested_at.desc()).all()
    return [DataRequestResponse.model_validate(r) for r in requests]


@router.patch("/requests/{request_id}", response_model=DataRequestResponse,
              summary="Update request status (site admin)")
def update_data_request(
    request_id: uuid.UUID,
    status: DataRequestStatus,
    admin=Depends(require_site_admin_write),
    db: Session = Depends(get_db),
):
    req = db.query(DataRequest).filter(DataRequest.id == request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")
    req.status = status
    if status == DataRequestStatus.COMPLETED:
        req.fulfilled_at = datetime.now(timezone.utc)
        req.fulfilled_by = admin.id
    db.commit()
    db.refresh(req)
    return DataRequestResponse.model_validate(req)


@router.get("/export/{user_id}", response_model=UserDataExport,
            summary="Export all personal data for a user (admin only — PIPEDA compliance)")
def export_user_data(
    user_id: uuid.UUID,
    admin=Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    db.add(AuditLog(
        actor_id=admin.id, actor_type=ActorType.ADMIN,
        action="export_user_data", resource_type="user", resource_id=user_id,
        created_at=datetime.now(timezone.utc),
    ))
    db.commit()

    from ..models.stride import Stride, UserProgress
    from ..models.gamification import UserBadge
    from ..models.quiz import QuizResult
    from ..models.assignment import Assignment
    from ..models.invitation import Invitation

    return UserDataExport(
        user={
            "id": str(user.id),
            "email": user.email,
            "name": user.name,
            "user_type": user.user_type.value,
            "status": user.status.value,
            "date_of_birth": user.date_of_birth.isoformat() if user.date_of_birth else None,
            "organization_id": str(user.organization_id) if user.organization_id else None,
            "division_id": str(user.division_id) if user.division_id else None,
            "created_at": user.created_at.isoformat(),
        },
        quiz_results=[
            {"id": str(r.id), "created_at": r.created_at.isoformat(),
             "exercise_preference": r.exercise_preference, "hobbies": r.hobbies,
             "goals": r.goals, "aspirations": r.aspirations}
            for r in db.query(QuizResult).filter(QuizResult.user_id == user_id).all()
        ],
        strides=[
            {"id": str(s.id), "completed_at": s.completed_at.isoformat(),
             "total_points": s.total_points}
            for s in db.query(Stride).filter(Stride.user_id == user_id).all()
        ],
        progress=(lambda p: {
            "total_strides": p.total_strides, "total_points": p.total_points,
            "current_level": p.current_level, "current_streak": p.current_streak,
        } if p else None)(
            db.query(UserProgress).filter(UserProgress.user_id == user_id).first()
        ),
        badges=[
            {"badge_id": str(b.badge_id), "earned_at": b.earned_at.isoformat()}
            for b in db.query(UserBadge).filter(UserBadge.user_id == user_id).all()
        ],
        assignments=[
            {"id": str(a.id), "status": a.status.value}
            for a in db.query(Assignment).filter(
                (Assignment.client_id == user_id) | (Assignment.provider_id == user_id)
            ).all()
        ],
        invitations=[
            {"id": str(i.id), "email": i.email, "status": i.status.value}
            for i in db.query(Invitation).filter(Invitation.email == user.email).all()
        ],
        data_requests=[
            {"id": str(r.id), "type": r.request_type.value, "status": r.status.value}
            for r in db.query(DataRequest).filter(DataRequest.subject_user_id == user_id).all()
        ],
        exported_at=datetime.now(timezone.utc),
    )


@router.delete("/delete/{user_id}", status_code=200,
               summary="Anonymize user account (admin only — PIPEDA right to erasure)")
def delete_user_data(
    user_id: uuid.UUID,
    admin=Depends(require_site_admin_write),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    now = datetime.now(timezone.utc)

    db.add(AuditLog(
        actor_id=admin.id, actor_type=ActorType.ADMIN,
        action="hard_delete_user", resource_type="user", resource_id=user_id,
        details={"email": user.email, "name": user.name},
        created_at=now,
    ))

    # Sever family connections before nullifying name (followers notified via stub).
    teardown_user_connections(db, user_id, user.name)

    # ── Nullify user_id on retained wellness/progress tables ─────────────────
    from ..models.quiz import QuizResult
    from ..models.stride import Stride, UserProgress, StrideEvent
    from ..models.health_assessment import HealthAssessmentScore
    from sqlalchemy import update

    db.execute(update(QuizResult).where(QuizResult.user_id == user_id).values(user_id=None))
    db.execute(update(Stride).where(Stride.user_id == user_id).values(user_id=None))
    db.execute(update(UserProgress).where(UserProgress.user_id == user_id).values(user_id=None))
    db.execute(update(HealthAssessmentScore).where(HealthAssessmentScore.user_id == user_id).values(user_id=None))
    db.execute(update(StrideEvent).where(StrideEvent.user_id == user_id).values(user_id=None))

    # ── Delete associated records that do not need retention ──────────────────
    from ..models.assignment import Assignment
    from ..models.user import FamilyLink
    from ..models.gamification import UserBadge
    from ..models.user import ProviderRole
    from ..models.calendar import CalendarConnection, CaregiverPlatformId
    from ..models.family_sharing import FamilyInviteLink
    from .physio import PhysioSheet

    db.query(Assignment).filter(
        (Assignment.client_id == user_id) | (Assignment.provider_id == user_id)
    ).delete(synchronize_session=False)
    db.query(FamilyLink).filter(
        (FamilyLink.client_id == user_id) | (FamilyLink.family_member_id == user_id)
    ).delete(synchronize_session=False)
    db.query(UserConsent).filter(UserConsent.user_id == user_id).delete(synchronize_session=False)
    db.query(UserBadge).filter(UserBadge.user_id == user_id).delete(synchronize_session=False)
    db.query(ProviderRole).filter(ProviderRole.user_id == user_id).delete(synchronize_session=False)
    # Live OAuth tokens, cached visit schedules, and third-party employee IDs — must not
    # survive anonymization since the users row itself is only scrubbed, never hard-deleted.
    db.query(CalendarConnection).filter(CalendarConnection.user_id == user_id).delete(synchronize_session=False)
    db.query(CaregiverPlatformId).filter(CaregiverPlatformId.user_id == user_id).delete(synchronize_session=False)
    db.query(FamilyInviteLink).filter(
        (FamilyInviteLink.created_by_user_id == user_id) | (FamilyInviteLink.linked_to_user_id == user_id)
    ).delete(synchronize_session=False)
    db.query(PhysioSheet).filter(PhysioSheet.user_id == user_id).delete(synchronize_session=False)

    # ── Anonymize the users row (retained for referential integrity) ──────────
    user.email = f"deleted_{user_id}@deleted.invalid"
    user.name = "[Deleted]"
    user.password_hash = ""
    user.otp_hash = None
    user.otp_expires_at = None
    user.avatar_url = None
    user.bio = None
    user.phone = None
    user.deleted_at = now
    user.status = UserStatus.DELETED

    # ── Final audit log entry ─────────────────────────────────────────────────
    db.add(AuditLog(
        actor_id=admin.id, actor_type=ActorType.ADMIN,
        action="account_anonymized", resource_type="user", resource_id=user_id,
        details={
            "records_retained": [
                "quiz_results", "user_progress", "strides",
                "health_assessment_scores", "stride_events",
            ]
        },
        created_at=now,
    ))
    db.commit()

    return {"message": f"User {user_id} has been anonymized", "confirmed": True}
