"""
Email service for sending registration and notification emails.
"""

import secrets
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings


def generate_password() -> str:
    """Generate a secure random password for new users."""
    return secrets.token_urlsafe(9)


def send_email(to: str, subject: str, body: str) -> None:
    """
    Send an email using SMTP configuration from settings.

    Raises:
        RuntimeError: If SMTP_HOST is not configured.
        smtplib.SMTPException: If sending fails.
    """
    settings = get_settings()
    if not settings.smtp_host:
        raise RuntimeError("SMTP not configured")

    msg = EmailMessage()
    msg["From"] = settings.smtp_from
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
        if settings.smtp_tls:
            server.starttls()
        if settings.smtp_user and settings.smtp_password:
            server.login(settings.smtp_user, settings.smtp_password)
        server.send_message(msg)
