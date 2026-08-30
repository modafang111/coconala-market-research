"""Shared plain-text notification mail helper.

Other local tools can call send_notification() with SMTP settings.
This module does not read .env; the caller supplies values.
"""

from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage

logger = logging.getLogger(__name__)


class MailNotConfiguredError(ValueError):
    """SMTP host/from/to (and password when a user is set) are incomplete."""


def is_mail_configured(
    *,
    smtp_host: str,
    mail_from: str,
    mail_to: str,
    smtp_user: str = "",
    smtp_password: str = "",
) -> bool:
    if not (smtp_host.strip() and mail_from.strip() and mail_to.strip()):
        return False
    if smtp_user.strip() and not smtp_password:
        return False
    return True


def send_notification(
    *,
    smtp_host: str,
    smtp_port: int,
    mail_from: str,
    mail_to: str,
    subject: str,
    body: str,
    smtp_user: str = "",
    smtp_password: str = "",
    timeout: int = 30,
) -> None:
    """Send one UTF-8 text mail. Raises MailNotConfiguredError or SMTP errors."""
    host = smtp_host.strip()
    sender = mail_from.strip()
    recipient = mail_to.strip()
    user = smtp_user.strip()
    if not is_mail_configured(
        smtp_host=host,
        mail_from=sender,
        mail_to=recipient,
        smtp_user=user,
        smtp_password=smtp_password,
    ):
        raise MailNotConfiguredError(
            "SMTP_HOST, MAIL_FROM, MAIL_TO are required. "
            "If SMTP_USER is set, SMTP_PASSWORD is also required."
        )

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = recipient
    message.set_content(body)

    port = int(smtp_port)
    if port == 465:
        context = ssl.create_default_context()
        with smtplib.SMTP_SSL(host, port, context=context, timeout=timeout) as smtp:
            if user:
                smtp.login(user, smtp_password)
            smtp.send_message(message)
        return

    with smtplib.SMTP(host, port, timeout=timeout) as smtp:
        smtp.ehlo()
        try:
            smtp.starttls(context=ssl.create_default_context())
            smtp.ehlo()
        except smtplib.SMTPException:
            logger.info("STARTTLS was not available; sending without TLS.")
        if user:
            smtp.login(user, smtp_password)
        smtp.send_message(message)
