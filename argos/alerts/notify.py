"""Notification channels: Telegram Bot API and SMTP email.

Secrets live ONLY in `.env` and are never logged or returned:
  TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
  SMTP_HOST, SMTP_PORT (587 STARTTLS default; 465 → SSL), SMTP_USER, SMTP_PASS,
  SMTP_TO (comma-separated), SMTP_FROM (optional, defaults to SMTP_USER)

Every send returns "sent" | "failed: <reason>" | "skipped: <reason>" and never
raises — a dead channel must not stop the brief from being stored.
Telegram: ≤4096 chars per message (we chunk at 3900), ~1 msg/s per chat.
"""
from __future__ import annotations

import html
import logging
import os
import smtplib
import ssl
import time
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import requests

logger = logging.getLogger(__name__)
TG_CHUNK = 3900


def telegram_configured() -> bool:
    return bool(os.environ.get("TELEGRAM_BOT_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID"))


def email_configured() -> bool:
    return all(os.environ.get(k) for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASS", "SMTP_TO"))


def _redact(msg: str) -> str:
    for k in ("TELEGRAM_BOT_TOKEN", "SMTP_PASS"):
        v = os.environ.get(k)
        if v:
            msg = msg.replace(v, "***")
    return msg


def _chunks(text: str, n: int = TG_CHUNK) -> list[str]:
    parts, cur = [], ""
    for line in text.split("\n"):
        if len(cur) + len(line) + 1 > n:
            parts.append(cur)
            cur = ""
        cur += line + "\n"
    if cur.strip():
        parts.append(cur)
    return parts or [""]


def send_telegram(text_html: str, dry_run: bool = False) -> str:
    if not telegram_configured():
        return "skipped: TELEGRAM_BOT_TOKEN/TELEGRAM_CHAT_ID not set in .env"
    if dry_run:
        return "skipped: dry run"
    token, chat = os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        for i, part in enumerate(_chunks(text_html)):
            if i:
                time.sleep(1.1)
            r = requests.post(url, json={"chat_id": chat, "text": part, "parse_mode": "HTML",
                                         "disable_web_page_preview": True}, timeout=15)
            if r.status_code != 200:
                return _redact(f"failed: HTTP {r.status_code} {r.text[:160]}")
        return "sent"
    except Exception as e:  # noqa: BLE001
        return _redact(f"failed: {e}")


def send_email(subject: str, text: str, html_body: str | None = None, dry_run: bool = False) -> str:
    if not email_configured():
        return "skipped: SMTP_HOST/SMTP_USER/SMTP_PASS/SMTP_TO not set in .env"
    if dry_run:
        return "skipped: dry run"
    host = os.environ["SMTP_HOST"]
    port = int(os.environ.get("SMTP_PORT", "587"))
    user, pw = os.environ["SMTP_USER"], os.environ["SMTP_PASS"]
    to = [x.strip() for x in os.environ["SMTP_TO"].split(",") if x.strip()]
    msg = MIMEMultipart("alternative")
    msg["Subject"], msg["From"], msg["To"] = subject, os.environ.get("SMTP_FROM", user), ", ".join(to)
    msg.attach(MIMEText(text, "plain", "utf-8"))
    if html_body:
        msg.attach(MIMEText(html_body, "html", "utf-8"))
    try:
        ctx = ssl.create_default_context()
        if port == 465:
            with smtplib.SMTP_SSL(host, port, context=ctx, timeout=20) as s:
                s.login(user, pw)
                s.sendmail(msg["From"], to, msg.as_string())
        else:
            with smtplib.SMTP(host, port, timeout=20) as s:
                s.starttls(context=ctx)
                s.login(user, pw)
                s.sendmail(msg["From"], to, msg.as_string())
        return "sent"
    except Exception as e:  # noqa: BLE001
        return _redact(f"failed: {e}")


def esc(s: str) -> str:
    return html.escape(s or "", quote=False)


__all__ = ["send_telegram", "send_email", "telegram_configured", "email_configured", "esc"]
