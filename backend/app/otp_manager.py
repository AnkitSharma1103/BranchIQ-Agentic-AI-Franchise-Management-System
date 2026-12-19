
from fastapi import HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from .config import settings
from .models import EmailOTP
from .email_service import send_otp_email
from .otp_service import (
    utc_now,
    normalize_email,
    generate_otp,
    hash_otp,
    verify_otp_hash,
    generate_token,
    hash_token,
    otp_expiry,
    token_expiry,
)


# Lock OTP scope to prevent concurrent requests
def lock_scope(db, email, purpose, account_scope):
    key = f"{email}:{purpose}:{account_scope}"

    db.execute(
        select(
            func.pg_advisory_xact_lock(
                func.hashtextextended(key, 0)
            )
        )
    )


# Generate, store and send OTP
def issue_otp(
    db: Session,
    email: str,
    purpose: str,
    account_scope: str = "registration",
    business_id=None,
    user_id=None,
):
    email = normalize_email(email)

    lock_scope(db, email, purpose, account_scope)

    record = db.scalar(
        select(EmailOTP).where(
            EmailOTP.email == email,
            EmailOTP.purpose == purpose,
            EmailOTP.account_scope == account_scope,
        ).with_for_update()
    )

    current_time = utc_now()

    if record:
        elapsed = (
            current_time - record.created_at
        ).total_seconds()

        if elapsed < settings.otp_resend_seconds:
            raise HTTPException(
                status_code=429,
                detail=(
                    f"Please wait {settings.otp_resend_seconds} "
                    "seconds before requesting another OTP."
                ),
            )

        if (
            record.attempts >= settings.otp_max_attempts
            and record.expires_at > current_time
        ):
            raise HTTPException(
                status_code=429,
                detail="Too many attempts. Wait until the OTP expires.",
            )

    otp = generate_otp()

    if not record:
        record = EmailOTP(
            email=email,
            purpose=purpose,
            account_scope=account_scope,
        )
        db.add(record)

    record.business_id = business_id
    record.user_id = user_id

    record.attempts = 0
    record.expires_at = otp_expiry()
    record.created_at = current_time
    record.verified_at = None
    record.token_hash = None
    record.token_expires_at = None
    record.consumed_at = None

    try:
        record.otp_hash = hash_otp(
            email,
            purpose,
            account_scope,
            otp,
        )

        db.flush()

        send_otp_email(
            email,
            otp,
            purpose,
        )

        db.commit()

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=503,
            detail="Unable to send OTP. Please try again.",
        )

    return {
        "sent": True,
        "expiresIn": settings.otp_expire_minutes * 60,
        "resendAfter": settings.otp_resend_seconds,
    }


# Verify the OTP entered by the user
def verify_otp(
    db: Session,
    email: str,
    otp: str,
    purpose: str,
    account_scope: str = "registration",
):
    email = normalize_email(email)

    lock_scope(db, email, purpose, account_scope)

    record = db.scalar(
        select(EmailOTP).where(
            EmailOTP.email == email,
            EmailOTP.purpose == purpose,
            EmailOTP.account_scope == account_scope,
        ).with_for_update()
    )

    if not record:
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired OTP.",
        )

    if record.expires_at <= utc_now():
        raise HTTPException(
            status_code=400,
            detail="OTP expired. Request a new OTP.",
        )

    if record.verified_at or record.consumed_at:
        raise HTTPException(
            status_code=400,
            detail="OTP has already been used.",
        )

    if record.attempts >= settings.otp_max_attempts:
        raise HTTPException(
            status_code=429,
            detail="Maximum OTP attempts exceeded.",
        )

    if not verify_otp_hash(
        email,
        purpose,
        account_scope,
        otp,
        record.otp_hash,
    ):
        record.attempts += 1
        db.commit()

        raise HTTPException(
            status_code=400,
            detail="Incorrect OTP.",
        )

    token = generate_token()

    record.verified_at = utc_now()
    record.token_hash = hash_token(token)
    record.token_expires_at = token_expiry()

    db.commit()

    return {
        "verified": True,
        "token": token,
    }


# Validate and consume a single-use verification token
def consume_token(
    db: Session,
    email: str,
    token: str,
    purpose: str,
    account_scope: str = "registration",
):
    email = normalize_email(email)

    lock_scope(db, email, purpose, account_scope)

    record = db.scalar(
        select(EmailOTP).where(
            EmailOTP.email == email,
            EmailOTP.purpose == purpose,
            EmailOTP.account_scope == account_scope,
            EmailOTP.token_hash == hash_token(token),
        ).with_for_update()
    )

    if (
        not record
        or not record.verified_at
        or record.consumed_at
        or not record.token_expires_at
        or record.token_expires_at <= utc_now()
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired verification token.",
        )

    record.consumed_at = utc_now()

    # The calling API must commit this together
    # with registration or password reset changes.

    return record
