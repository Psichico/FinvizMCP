"""Send the brief by email.

Two transports:
  - "brevo" (default): Brevo transactional email HTTP API over port 443. Works on
    hosts that block SMTP (e.g. Render free tier). Free tier ~300 emails/day.
  - "smtp": Gmail (or any) SMTP. Use this where outbound SMTP is allowed
    (e.g. GitHub Actions, a paid Render instance, local).

Select with EMAIL_PROVIDER=brevo|smtp (defaults to brevo if BREVO_API_KEY is set,
otherwise smtp).
"""
from __future__ import annotations

import logging
import os
import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import requests

logger = logging.getLogger(__name__)


def send_email(subject: str, text_body: str, html_body: str) -> None:
    provider = os.environ.get("EMAIL_PROVIDER", "").lower()
    if not provider:
        provider = "brevo" if os.environ.get("BREVO_API_KEY") else "smtp"
    if provider == "brevo":
        _send_via_brevo(subject, text_body, html_body)
    else:
        _send_via_smtp(subject, text_body, html_body)


def _recipients() -> list[str]:
    return [r.strip() for r in os.environ["EMAIL_TO"].split(",") if r.strip()]


def _send_via_brevo(subject: str, text_body: str, html_body: str) -> None:
    """POST to Brevo's transactional email API (HTTPS)."""
    api_key = os.environ["BREVO_API_KEY"]
    sender = os.environ.get("EMAIL_FROM") or os.environ.get("SMTP_USER")
    if not sender:
        raise RuntimeError("EMAIL_FROM (a verified Brevo sender) is required for Brevo.")
    payload = {
        "sender": {"email": sender, "name": "Pre-market Brief"},
        "to": [{"email": r} for r in _recipients()],
        "subject": subject,
        "htmlContent": html_body,
        "textContent": text_body,
    }
    resp = requests.post(
        "https://api.brevo.com/v3/smtp/email",
        headers={"api-key": api_key, "content-type": "application/json",
                 "accept": "application/json"},
        json=payload,
        timeout=30,
    )
    if resp.status_code >= 300:
        raise RuntimeError(f"Brevo send failed: {resp.status_code} {resp.text}")
    logger.info("Email sent via Brevo to %s (message id: %s)",
                _recipients(), resp.json().get("messageId"))


def _send_via_smtp(subject: str, text_body: str, html_body: str) -> None:
    host = os.environ.get("SMTP_HOST", "smtp.gmail.com")
    port = int(os.environ.get("SMTP_PORT", "465"))
    user = os.environ["SMTP_USER"]
    password = os.environ["SMTP_PASS"]
    sender = os.environ.get("EMAIL_FROM", user)
    recipients = _recipients()

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = ", ".join(recipients)
    msg.attach(MIMEText(text_body, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    context = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(host, port, context=context, timeout=30) as server:
            server.login(user, password)
            server.sendmail(sender, recipients, msg.as_string())
    else:  # 587 STARTTLS
        with smtplib.SMTP(host, port, timeout=30) as server:
            server.starttls(context=context)
            server.login(user, password)
            server.sendmail(sender, recipients, msg.as_string())
    logger.info("Email sent via SMTP to %s", recipients)
