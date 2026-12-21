
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from .config import settings


def utc_now():
    return datetime.now(timezone.utc)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def generate_otp() -> str:
    return f"{secrets.randbelow(1000000):06d}"


def hash_otp(
    email: str,
    purpose: str,
    account_scope: str,
    otp: str,
) -> str:

    if len(settings.otp_secret) < 32:
        raise RuntimeError("OTP_SECRET is not configured securely")

    message = (
        f"{normalize_email(email)}:"
        f"{purpose}:{account_scope}:{otp}"
    )

    return hmac.new(
        settings.otp_secret.encode(),
        message.encode(),
        hashlib.sha256,
    ).hexdigest()


def verify_otp_hash(
    email: str,
    purpose: str,
    account_scope: str,
    otp: str,
    stored_hash: str,
) -> bool:

    calculated_hash = hash_otp(
        email,
        purpose,
        account_scope,
        otp,
    )

    return hmac.compare_digest(
        calculated_hash,
        stored_hash,
    )


def generate_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def otp_expiry():
    return utc_now() + timedelta(
        minutes=settings.otp_expire_minutes
    )


def token_expiry():
    return utc_now() + timedelta(
        minutes=settings.otp_token_expire_minutes
    )
