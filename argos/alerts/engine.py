"""Alert/brief run: mark → evaluate rules → dedupe → deliver → persist.

`when`:
  auto       decide from the NY clock which brief is due (for a scheduled task
             that fires every 30 minutes): preopen window 08:30–09:29 ET,
             postclose window 16:15–23:59 ET, on NYSE sessions only; each
             (session, kind) is delivered at most once
  preopen | postclose | weekly   force that kind now
  now        ad-hoc run (UI "run now"); still deduped per alert
Non-session days are skipped unless `force=True`.
"""
from __future__ import annotations

import logging
from datetime import datetime, time as dtime
from typing import Any, Optional

logger = logging.getLogger(__name__)

PREOPEN = (dtime(8, 30), dtime(9, 30))
POSTCLOSE = (dtime(16, 15), dtime(23, 59, 59))


def due_kind(now_ny: Optional[datetime] = None) -> Optional[str]:
    from argos.alerts.store import brief_sent
    from argos.market_calendar import is_session, now_ny as _now_ny
    now = now_ny or _now_ny()
    if not is_session(now.date()):
        return None
    t, session = now.time(), now.date().isoformat()
    if PREOPEN[0] <= t < PREOPEN[1] and not brief_sent(session, "preopen"):
        return "preopen"
    if POSTCLOSE[0] <= t <= POSTCLOSE[1] and not brief_sent(session, "postclose"):
        return "postclose"
    return None


def run(when: str = "now", dry_run: bool = False, force: bool = False,
        channels: Optional[list[str]] = None) -> dict[str, Any]:
    from argos.alerts import notify, store
    from argos.brief import build_brief, render
    from argos.market_calendar import is_session, now_ny, session_date
    from argos.positions.service import get_settings

    now = now_ny()
    kind = when
    if when == "auto":
        kind = due_kind(now)
        if kind is None:
            return {"ran": False, "reason": "no brief due now", "now_ny": now.isoformat(timespec="minutes")}
    if not force and kind != "now" and not is_session(now.date()):
        return {"ran": False, "reason": "not an NYSE session", "now_ny": now.isoformat(timespec="minutes")}

    settings = get_settings()
    brief = build_brief(persist_marks=not dry_run)
    new = store.filter_new(brief["alerts"])
    title = {"preopen": "Argos pre-open brief", "postclose": "Argos post-close brief",
             "weekly": "Argos weekly review"}.get(kind, "Argos update")
    msg = render(brief, new_alerts=new, title=title)

    want = channels or [c for c, on in settings.alert_channels.model_dump().items() if on and c != "dashboard"]
    results: dict[str, str] = {}
    send_needed = bool(new) or kind in ("preopen", "postclose", "weekly")
    if send_needed:
        if "telegram" in want:
            results["telegram"] = notify.send_telegram(msg["html"], dry_run=dry_run)
        if "email" in want:
            results["email"] = notify.send_email(f"{title} — {brief['session_date']}", msg["text"],
                                                 "<pre style='font-family:monospace'>" + msg["html"] + "</pre>",
                                                 dry_run=dry_run)
    stored: list[dict] = []
    rule_fw: dict | None = None
    if not dry_run:
        stored = store.append_alerts(new)
        if results:
            store.record_channels([s["id"] for s in stored], results)
        if kind in ("preopen", "postclose", "weekly"):
            store.mark_brief_sent(session_date(now).isoformat(), kind, results)
        if kind == "postclose":
            # forward test: record today's rule positions for the ledger
            try:
                from argos.brief import watchlist
                from argos.strategies.forward import record_rule_signals
                rule_fw = record_rule_signals(watchlist())
            except Exception as e:  # noqa: BLE001
                rule_fw = {"error": str(e)}
    return {"ran": True, "kind": kind, "dry_run": dry_run, "session_date": brief["session_date"],
            "n_alerts": len(brief["alerts"]), "n_new": len(new), "stored": len(stored),
            "channels": results, "message": msg["text"], "rule_forward": rule_fw, "brief": brief}


__all__ = ["run", "due_kind"]
