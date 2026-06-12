"""Send the brief by email over Gmail SMTP (app password)."""
from __future__ import annotations

import logging
import os
import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

logger = logging.getLogger(__name__)


def send_email(subject: str, text_body: str, html_body: str) -> None:
    """Send via SMTP. Configured entirely through environment variables:

    SMTP_HOST (default smtp.gmail.com), SMTP_PORT (default 465, SSL),
    SMTP_USER, SMTP_PASS (Gmail App Password), EMAIL_FROM (default SMTP_USER),
    EMAIL_TO (comma-separated).
    """
    host = os.environ.get("SMTP_HOST", "smtp.gmail.com")
    port = int(os.environ.get("SMTP_PORT", "465"))
    user = os.environ["SMTP_USER"]
    password = os.environ["SMTP_PASS"]
    sender = os.environ.get("EMAIL_FROM", user)
    recipients = [r.strip() for r in os.environ["EMAIL_TO"].split(",") if r.strip()]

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
    logger.info("Email sent to %s", recipients)
