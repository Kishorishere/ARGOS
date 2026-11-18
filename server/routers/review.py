"""Weekly review API (zero LLM).

  GET  /api/review?as_of=YYYY-MM-DD    review of the Mon–Fri week containing that session
  POST /api/review/send?dry_run=true   deliver the review (Telegram/email per settings)
"""
from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Query

router = APIRouter(prefix="/api/review", tags=["review"])


@router.get("")
def review(as_of: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$")) -> dict:
    from argos.review import build_review, render_review
    rv = build_review(date.fromisoformat(as_of) if as_of else None)
    rv["text"] = render_review(rv)["text"]
    return rv


@router.post("/send")
def send(dry_run: bool = True) -> dict:
    from argos.review import send_weekly
    return send_weekly(dry_run=dry_run)
