"""
Stripe Checkout + Customer Portal endpoints.

POST /billing/checkout-session  → returns Stripe-hosted checkout URL for a 7-day trial
POST /billing/portal            → returns Customer Portal URL for subscription management

All card data lives on Stripe — we never touch PANs. Subscription state syncs back
through /webhooks/stripe (see routers/webhooks.py).
"""
import os
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

import stripe

from ..database import get_db
from ..dependencies import get_current_user
from ..models.user import User
from ..models.organization import Organization

stripe.api_key = os.getenv("STRIPE_SECRET_KEY", "")
PRICE_ANNUAL = os.getenv("STRIPE_PRICE_ANNUAL", "")
PRICE_MONTHLY = os.getenv("STRIPE_PRICE_MONTHLY", "")
APP_URL = os.getenv("APP_PUBLIC_URL", "http://localhost:3000")

router = APIRouter(prefix="/billing", tags=["Billing"])


class CheckoutRequest(BaseModel):
    plan: str  # "annual" | "monthly"


@router.post("/checkout-session", summary="Create a Stripe Checkout Session (7-day trial)")
def create_checkout_session(
    body: CheckoutRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not stripe.api_key:
        raise HTTPException(500, "Stripe is not configured")
    price = PRICE_ANNUAL if body.plan == "annual" else PRICE_MONTHLY
    if not price:
        raise HTTPException(500, f"No Stripe price configured for plan '{body.plan}'")

    org = current_user.organization if current_user.organization_id else None

    customer_id = org.stripe_customer_id if org and org.stripe_customer_id else None
    if not customer_id:
        customer = stripe.Customer.create(
            email=current_user.email,
            name=current_user.name,
            metadata={"user_id": str(current_user.id)},
        )
        customer_id = customer.id
        if org:
            org.stripe_customer_id = customer_id
            db.commit()

    session = stripe.checkout.Session.create(
        mode="subscription",
        customer=customer_id,
        line_items=[{"price": price, "quantity": 1}],
        subscription_data={
            "trial_period_days": 7,
            "metadata": {"user_id": str(current_user.id)},
        },
        payment_method_types=["card"],
        allow_promotion_codes=True,
        success_url=f"{APP_URL}/trial-active?session_id={{CHECKOUT_SESSION_ID}}",
        cancel_url=f"{APP_URL}/plan",
        automatic_tax={"enabled": False},
    )
    return {"url": session.url, "sessionId": session.id}


@router.post("/portal", summary="Create a Stripe Customer Portal session")
def create_portal_session(
    current_user: User = Depends(get_current_user),
):
    if not stripe.api_key:
        raise HTTPException(500, "Stripe is not configured")
    org = current_user.organization if current_user.organization_id else None
    if not org or not org.stripe_customer_id:
        raise HTTPException(400, "No subscription on file")
    session = stripe.billing_portal.Session.create(
        customer=org.stripe_customer_id,
        return_url=f"{APP_URL}/profile",
    )
    return {"url": session.url}
