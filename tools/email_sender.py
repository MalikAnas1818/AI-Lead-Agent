"""
Email sending over SMTP. Credentials come from .env (Gmail: use an App Password).
"""
import re
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, make_msgid

import config

EMAIL_OK_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
PLACEHOLDER_RE = re.compile(r"\[[^\]\n]{2,60}\]")


def is_valid_email(addr):
    return bool(addr and EMAIL_OK_RE.match(addr.strip()))

def fill_placeholders(text):
    """Replace common sign-off placeholders with values from .env."""
    
    if config.SENDER_NAME:
        text = re.sub(
            r"\[\s*(?:your\s+name|sender(?:\s+name)?|name)\s*\]",
            config.SENDER_NAME,
            text,
            flags=re.I
        )

    if config.SENDER_COMPANY:
        text = re.sub(
            r"\[\s*(?:your\s+company(?:\s+name)?|company(?:\s+name)?)\s*\]",
            config.SENDER_COMPANY,
            text,
            flags=re.I
        )

    if config.FROM_EMAIL:
        text = re.sub(
            r"\[\s*(?:your\s+email|email|e-mail)\s*\]",
            config.FROM_EMAIL,
            text,
            flags=re.I
        )
    if config.SENDER_PHONE:
        text = re.sub(
            r"\[\s*(?:your\s+phone|phone|phone\s+number|mobile)\s*\]",
            config.SENDER_PHONE,
            text,
            flags=re.I
        )
# Remove common optional contact placeholders left by the AI.
    text = re.sub(
        r"\[\s*contact\s+email\s*\]",
        "",
        text,
        flags=re.I
    )

    text = re.sub(
        r"\[\s*phone\s*(?:\(\s*optional\s*\))?\s*\]",
        "",
        text,
        flags=re.I
    )

    return text


def find_placeholders(text):
    """Unfilled [Something] placeholders that must not be emailed to a real client."""
    return PLACEHOLDER_RE.findall(text or "")


def send_email(to_email, subject, body):
    """Send one plain-text email. Returns {"message_id": ..., "dry_run": bool}."""
    if not is_valid_email(to_email):
        raise ValueError(f"Invalid recipient address: {to_email!r}")

    if config.DRY_RUN:
        return {"message_id": None, "dry_run": True}

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr((config.FROM_NAME, config.FROM_EMAIL)) if config.FROM_NAME else config.FROM_EMAIL
    msg["To"] = to_email.strip()
    if config.REPLY_TO:
        msg["Reply-To"] = config.REPLY_TO
    msg["Message-ID"] = make_msgid(domain=(config.FROM_EMAIL.split("@")[-1] or None))
    msg.set_content(body)

    ctx = ssl.create_default_context()
    if config.SMTP_PORT == 465:
        with smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, context=ctx, timeout=30) as s:
            s.login(config.SMTP_USER, config.SMTP_PASSWORD)
            s.send_message(msg)
    else:
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=30) as s:
            s.ehlo()
            s.starttls(context=ctx)
            s.ehlo()
            s.login(config.SMTP_USER, config.SMTP_PASSWORD)
            s.send_message(msg)
    return {"message_id": msg["Message-ID"], "dry_run": False}
