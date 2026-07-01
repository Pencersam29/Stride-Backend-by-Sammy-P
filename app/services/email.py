from __future__ import annotations
import logging
from datetime import date

import resend

from ..config import settings

logger = logging.getLogger(__name__)


def _send(params: dict) -> None:
    if not settings.RESEND_API_KEY:
        logger.warning("RESEND_API_KEY not set — skipping email to %s", params.get("to"))
        return
    resend.api_key = settings.RESEND_API_KEY
    resend.Emails.send(params)


def send_otp(email: str, code: str) -> None:
    _send({
        "from": settings.EMAIL_FROM,
        "to": email,
        "subject": "Your Stride sign-in code",
        "text": (
            f"Your Stride sign-in code is: {code}\n\n"
            "This code expires in 10 minutes. "
            "If you didn't request this, you can safely ignore this message."
        ),
    })


def send_admin_otp(email: str, code: str) -> None:
    _send({
        "from": settings.EMAIL_FROM,
        "to": email,
        "subject": "Your Stride admin verification code",
        "text": (
            f"Your Stride admin sign-in code is: {code}\n\n"
            "This code expires in 10 minutes. "
            "If you didn't attempt to sign in to the Stride admin panel, "
            "contact your system administrator immediately."
        ),
    })


def send_password_reset(email: str, token: str) -> None:
    _send({
        "from": settings.EMAIL_FROM,
        "to": email,
        "subject": "Reset your Stride password",
        "text": (
            f"Use this token to reset your Stride password:\n\n{token}\n\n"
            "This token expires in 1 hour. "
            "If you didn't request a password reset, you can safely ignore this message."
        ),
    })


def send_renewal_notice(email: str, renewal_date: date, amount: str) -> None:
    formatted_date = renewal_date.strftime("%B %d, %Y")
    _send({
        "from": settings.EMAIL_FROM,
        "to": email,
        "subject": "Your Stride subscription renews soon",
        "text": (
            f"Your Stride subscription will renew on {formatted_date} for {amount}.\n\n"
            "If you have any questions, reply to this email or contact us at support@getstride.ca."
        ),
    })
