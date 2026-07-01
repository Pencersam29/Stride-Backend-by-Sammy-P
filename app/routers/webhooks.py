"""
Stripe webhook handler — updates subscription status only.
Never processes card data or stores payment credentials.
"""
import hmac
import hashlib
import json
from datetime import datetime, timezone
from fastapi import APIRouter, Request, HTTPException, Header
from sqlalchemy.orm import Session
from fastapi import Depends

from ..database import get_db
from ..config import settings
from ..models.user import User
from ..models.organization import Organization, SubscriptionStatus

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])


def _verify_stripe_signature(payload: bytes, sig_header: str, secret: str) -> bool:
    try:
        timestamp = None
        signatures = []
        for part in sig_header.split(","):
            k, v = part.strip().split("=", 1)
            if k == "t":
                timestamp = v
            elif k == "v1":
                signatures.append(v)
        if not timestamp or not signatures:
            return False
        signed = f"{timestamp}.{payload.decode()}"
        expected = hmac.new(secret.encode(), signed.encode(), hashlib.sha256).hexdigest()
        return any(hmac.compare_digest(expected, sig) for sig in signatures)
    except Exception:
        return False


@router.post("/stripe", summary="Stripe subscription webhook")
async def stripe_webhook(
    request: Request,
    stripe_signature: str = Header(None, alias="stripe-signature"),
    db: Session = Depends(get_db),
):
    payload = await request.body()

    if settings.STRIPE_WEBHOOK_SECRET:
        if not stripe_signature or not _verify_stripe_signature(payload, stripe_signature, settings.STRIPE_WEBHOOK_SECRET):
            raise HTTPException(status_code=400, detail="Invalid Stripe signature")

    try:
        event = json.loads(payload)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    event_type = event.get("type")
    data = event.get("data", {}).get("object", {})

    status_map = {
        "customer.subscription.created": SubscriptionStatus.ACTIVE,
        "customer.subscription.updated": None,  # read from data
        "customer.subscription.deleted": SubscriptionStatus.CANCELLED,
        "invoice.payment_failed": SubscriptionStatus.EXPIRED,
    }

    if event_type in status_map:
        stripe_customer_id = data.get("customer")
        if not stripe_customer_id:
            return {"received": True}

        new_status = status_map[event_type]
        if new_status is None:
            raw = data.get("status", "")
            stripe_to_internal = {
                "active": SubscriptionStatus.ACTIVE,
                "trialing": SubscriptionStatus.ACTIVE,
                "canceled": SubscriptionStatus.CANCELLED,
                "past_due": SubscriptionStatus.EXPIRED,
                "unpaid": SubscriptionStatus.EXPIRED,
                "incomplete": SubscriptionStatus.EXPIRED,
                "incomplete_expired": SubscriptionStatus.EXPIRED,
                "paused": SubscriptionStatus.EXPIRED,
            }
            # Unknown/unmapped statuses default to the least-privileged state rather than ACTIVE.
            new_status = stripe_to_internal.get(raw, SubscriptionStatus.EXPIRED)

        end_ts = data.get("current_period_end")
        end_date = datetime.fromtimestamp(end_ts, tz=timezone.utc) if end_ts else None

        org = db.query(Organization).filter(
            Organization.stripe_customer_id == stripe_customer_id
        ).first()
        if org:
            org.subscription_status = new_status
            if end_date:
                org.subscription_end_date = end_date
            db.commit()

    return {"received": True}
