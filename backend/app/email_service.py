	
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr

from .config import settings


def send_email(to_email: str, subject: str, body: str):
    if not settings.smtp_username or not settings.smtp_password:
        raise RuntimeError("SMTP credentials are not configured.")

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = formataddr((
        settings.smtp_from_name,
        settings.smtp_from_email or settings.smtp_username,
    ))
    message["To"] = to_email
    message.set_content(body)

    context = ssl.create_default_context()

    with smtplib.SMTP(
        settings.smtp_host,
        settings.smtp_port,
        timeout=20,
    ) as server:
        server.ehlo()
        server.starttls(context=context)
        server.ehlo()

        server.login(
            settings.smtp_username,
            settings.smtp_password.replace(" ", ""),
        )

        server.send_message(message)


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
