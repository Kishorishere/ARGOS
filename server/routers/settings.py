"""Account settings API (risk per trade, caps, stop/target/trail defaults,
alert channel toggles). Secrets are never stored or returned here.

  GET /api/settings
  PUT /api/settings
"""
from __future__ import annotations

import os

from fastapi import APIRouter, HTTPException

from argos.positions.models import Settings
from argos.positions.service import get_settings, save_settings

router = APIRouter(prefix="/api/settings", tags=["settings"])


def _channels_configured() -> dict:
    return {
        "telegram": bool(os.environ.get("TELEGRAM_BOT_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID")),
        "email": bool(os.environ.get("SMTP_HOST") and os.environ.get("SMTP_USER")
                      and os.environ.get("SMTP_PASS") and os.environ.get("SMTP_TO")),
    }


@router.get("")
def read_settings() -> dict:
    return {"settings": get_settings().model_dump(), "channels_configured": _channels_configured()}


@router.put("")
def write_settings(s: Settings) -> dict:
    try:
        save_settings(s)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(e)) from e
    return {"settings": s.model_dump(), "channels_configured": _channels_configured()}
