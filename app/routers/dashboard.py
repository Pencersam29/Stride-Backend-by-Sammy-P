"""B2B dashboard data endpoints for managers and org admins."""
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func

from ..database import get_db
from ..dependencies import get_current_user, require_org_admin_or_manager
from ..models.user import User, UserType, ProviderRoleEnum
from ..models.stride import UserProgress, Stride
from ..models.assignment import Assignment, AssignmentStatus
from ..models.division import Division

router = APIRouter(prefix="/dashboard", tags=["B2B Dashboard"])


@router.get("/org/{org_id}/stats", summary="Org-level engagement stats")
def org_stats(
    org_id: uuid.UUID,
    current_user=Depends(require_org_admin_or_manager),
    db: Session = Depends(get_db),
):
    if str(current_user.organization_id) != str(org_id):
        raise HTTPException(status_code=403, detail="Access denied")

    total_clients = db.query(User).filter(
        User.organization_id == org_id,
        User.user_type == UserType.CLIENT,
        User.deleted_at.is_(None),
    ).count()

    active_clients = (
        db.query(func.count(func.distinct(Stride.user_id)))
        .join(User, Stride.user_id == User.id)
        .filter(User.organization_id == org_id)
        .scalar() or 0
    )

    avg_streak = (
        db.query(func.avg(UserProgress.current_streak))
        .join(User, UserProgress.user_id == User.id)
        .filter(User.organization_id == org_id)
        .scalar() or 0
    )

    total_strides = (
        db.query(func.count(Stride.id))
        .join(User, Stride.user_id == User.id)
        .filter(User.organization_id == org_id)
        .scalar() or 0
    )

    return {
        "organization_id": str(org_id),
        "total_clients": total_clients,
        "active_clients": active_clients,
        "avg_streak": round(float(avg_streak), 1),
        "total_strides": total_strides,
        "completion_rate": round(active_clients / total_clients, 2) if total_clients > 0 else 0,
    }


@router.get("/division/{division_id}/stats", summary="Division-level engagement stats")
def division_stats(
    division_id: uuid.UUID,
    current_user=Depends(require_org_admin_or_manager),
    db: Session = Depends(get_db),
):
    division = db.query(Division).filter(Division.id == division_id).first()
    if not division:
        raise HTTPException(status_code=404, detail="Division not found")
    if str(division.organization_id) != str(current_user.organization_id):
        raise HTTPException(status_code=403, detail="Access denied")

    total_clients = db.query(User).filter(
        User.division_id == division_id,
        User.user_type == UserType.CLIENT,
        User.deleted_at.is_(None),
    ).count()

    avg_streak = (
        db.query(func.avg(UserProgress.current_streak))
        .join(User, UserProgress.user_id == User.id)
        .filter(User.division_id == division_id)
        .scalar() or 0
    )

    total_strides = (
        db.query(func.count(Stride.id))
        .join(User, Stride.user_id == User.id)
        .filter(User.division_id == division_id)
        .scalar() or 0
    )

    return {
        "division_id": str(division_id),
        "division_name": division.name,
        "total_clients": total_clients,
        "avg_streak": round(float(avg_streak), 1),
        "total_strides": total_strides,
    }


@router.get("/clients/{client_id}/activity", summary="Individual client activity")
def client_activity(
    client_id: uuid.UUID,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = {pr.role for pr in current_user.provider_roles}
    is_manager_or_admin = roles.intersection({ProviderRoleEnum.ADMIN, ProviderRoleEnum.MANAGER})
    is_psw = roles.intersection({ProviderRoleEnum.PSW, ProviderRoleEnum.LW})

    if not is_manager_or_admin and not is_psw:
        raise HTTPException(status_code=403, detail="Access denied")

    if is_psw and not is_manager_or_admin:
        assigned = db.query(Assignment).filter(
            Assignment.provider_id == current_user.id,
            Assignment.client_id == client_id,
            Assignment.status == AssignmentStatus.ACTIVE,
        ).first()
        if not assigned:
            raise HTTPException(status_code=403, detail="Not assigned to this client")

    client = db.query(User).filter(User.id == client_id, User.deleted_at.is_(None)).first()
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    if str(client.organization_id) != str(current_user.organization_id):
        raise HTTPException(status_code=403, detail="Access denied")

    progress = db.query(UserProgress).filter(UserProgress.user_id == client_id).first()
    recent_strides = (
        db.query(Stride)
        .filter(Stride.user_id == client_id)
        .order_by(Stride.completed_at.desc())
        .limit(10)
        .all()
    )

    activity = {
        "client_id": str(client_id),
        "name": client.name,
        "current_streak": progress.current_streak if progress else 0,
        "total_strides": progress.total_strides if progress else 0,
        "current_level": progress.current_level if progress else 1,
        "total_points": progress.total_points if progress else 0,
        "recent_strides": [
            {"id": str(s.id), "completed_at": s.completed_at.isoformat(), "total_points": s.total_points}
            for s in recent_strides
        ],
    }

    return activity


@router.get("/recommendations/{user_id}", summary="Personalized recommendations stub (AI hook)")
def get_recommendations(
    user_id: uuid.UUID,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Stub endpoint — returns placeholder recommendations.
    Wire to an external AI API when the personalization engine is ready.
    """
    return {
        "user_id": str(user_id),
        "recommendations": [],
        "message": "Personalization engine not yet connected. This endpoint is ready to wire to an AI API.",
        "status": "stub",
    }


@router.post("/notifications/send", summary="Push notification stub")
def send_notification(
    current_user=Depends(require_org_admin_or_manager),
):
    """
    Stub endpoint — push notifications not yet implemented.
    Wire to Firebase FCM, APNs, or a service like OneSignal when ready.
    """
    return {
        "message": "Push notification service not yet configured. Stub ready for integration.",
        "status": "stub",
    }
