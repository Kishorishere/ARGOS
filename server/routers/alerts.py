"""Alerts + brief + regime APIs (zero LLM unless BRIEF_LLM_SUMMARY=1).

  GET  /api/brief                       deterministic brief (marks NOT persisted)
  GET  /api/alerts?since=&unacked=      stored alerts, newest first
  POST /api/alerts/{id}/ack
  POST /api/alerts/ack-all
  POST /api/alerts/run?dry_run=true     run rules now (+deliver unless dry run)
  POST /api/alerts/test/{channel}       send a short test message (telegram|email)
  GET  /api/regime                      market regime (30-min cache)
"""
from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Query

router = APIRouter(tags=["alerts"])


@router.get("/api/brief")
def brief() -> dict:
    from argos.alerts.store import filter_new
    from argos.brief import build_brief, render
    b = build_brief(persist_marks=False)
    b["new_alert_keys"] = [a["dedupe_key"] for a in filter_new(b["alerts"])]
    b["text"] = render(b)["text"]
    return b


@router.get("/api/alerts")
def alerts(since: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
           unacked: bool = False, limit: int = Query(200, ge=1, le=5000)) -> dict:
    from argos.alerts.store import read_alerts
    rows = read_alerts(since=since, limit=limit)
    if unacked:
        rows = [r for r in rows if not r.get("ack_at")]
    return {"alerts": rows, "n_unacked": sum(1 for r in rows if not r.get("ack_at"))}


@router.post("/api/alerts/ack-all")
def ack_all() -> dict:
    from argos.alerts.store import ack_all as _ack_all
    return {"acked": _ack_all()}


@router.post("/api/alerts/{alert_id}/ack")
def ack(alert_id: str) -> dict:
    from argos.alerts.store import ack as _ack
    _ack(alert_id)
    return {"acked": alert_id}


@router.post("/api/alerts/run")
def run_now(dry_run: bool = True) -> dict:
    from argos.alerts.engine import run
    res = run(when="now", dry_run=dry_run)
    res.pop("brief", None)
    return res


@router.post("/api/alerts/test/{channel}")
def test_channel(channel: Literal["telegram", "email"]) -> dict:
    from argos.alerts import notify
    text = "Argos test message — if you can read this, alerts are wired up."
    if channel == "telegram":
        status = notify.send_telegram(f"<b>Argos</b>\n{text}")
    else:
        status = notify.send_email("Argos test", text)
    if status.startswith("failed"):
        raise HTTPException(status_code=502, detail=status)
    return {"channel": channel, "status": status}


@router.get("/api/regime")
def regime(force: bool = False) -> dict:
    from argos.regime import current_regime
    return current_regime(force=force)
