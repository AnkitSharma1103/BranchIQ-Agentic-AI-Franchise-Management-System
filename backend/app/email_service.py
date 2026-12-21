	
import logging

import httpx

from .config import settings

logger = logging.getLogger(__name__)

BREVO_API_URL = "https://api.brevo.com/v3/smtp/email"


def send_email(to_email: str, subject: str, body: str):
    if not settings.brevo_api_key or not settings.brevo_from_email:
        raise RuntimeError("Brevo email credentials are not configured.")

    payload = {
        "sender": {
            "name": settings.brevo_from_name,
            "email": settings.brevo_from_email,
        },
        "to": [{"email": to_email}],
        "subject": subject,
        "textContent": body,
    }

    headers = {
        "accept": "application/json",
        "content-type": "application/json",
        "api-key": settings.brevo_api_key,
    }

    response = httpx.post(
        BREVO_API_URL,
        json=payload,
        headers=headers,
        timeout=20,
    )

    if response.status_code >= 400:
        # Log status and Brevo's error text only; never log the API key.
        logger.error(
            "Brevo email API error %s: %s",
            response.status_code,
            response.text[:300],
        )
        raise RuntimeError(
            f"Brevo email API request failed with status {response.status_code}."
        )


def send_otp_email(to_email: str, otp: str, purpose: str):

    if purpose == "email_verification":
        subject = "BranchIQ - Verify your email"
        action = "verify your email address"

    elif purpose == "password_reset":
        subject = "BranchIQ - Password Reset OTP"
        action = "reset your password"

    else:
        raise ValueError("Invalid OTP purpose")

    body = f"""
Hello,

Your BranchIQ verification code is:

{otp}

Use this code to {action}.

This code expires in {settings.otp_expire_minutes} minutes.

Do not share this code with anyone.

If you did not request this code, ignore this email.

Regards,
BranchIQ Team
"""

    send_email(to_email, subject, body)
