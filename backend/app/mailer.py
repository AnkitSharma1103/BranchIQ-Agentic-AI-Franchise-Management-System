"""SMTP delivery for account verification and password reset codes."""
import smtplib
import ssl
from email.message import EmailMessage

from .config import settings


def send_code(email: str, code: str, purpose: str) -> None:
    if not settings.smtp_host or not settings.smtp_from_email:
        raise RuntimeError("SMTP email delivery is not configured")
    reset = purpose == "password_reset"
    subject = "Reset your FranchiseAI password" if reset else "Verify your FranchiseAI email"
    action = "reset your password" if reset else "finish creating your FranchiseAI account"
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = f"{settings.smtp_from_name} <{settings.smtp_from_email}>"
    message["To"] = email
    message.set_content(
        f"Your FranchiseAI verification code is {code}.\n\n"
        f"Enter this code to {action}. It expires in 10 minutes. "
        "If you did not request this code, you can ignore this email."
    )
    context = ssl.create_default_context()
    if settings.smtp_ssl:
        with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=15, context=context) as smtp:
            if settings.smtp_username:
                smtp.login(settings.smtp_username, settings.smtp_password)
            smtp.send_message(message)
    else:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
            smtp.ehlo()
            if settings.smtp_starttls:
                smtp.starttls(context=context)
                smtp.ehlo()
            if settings.smtp_username:
                smtp.login(settings.smtp_username, settings.smtp_password)
            smtp.send_message(message)
