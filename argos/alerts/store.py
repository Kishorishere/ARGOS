"""Alert persistence: append-only `logs/alerts.jsonl` + acks + brief-run markers.

Idempotency: an alert whose `dedupe_key` is already in the log is never
stored or sent again. `data/alert_state.json` keeps acks and which
(session, brief kind) runs have already been delivered, so a scheduled task
firing every 30 minutes sends each brief exactly once.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from argos.store import read_json, update_json

REPO_ROOT = Path(__file__).resolve().parents[2]
ALERTS_LOG = REPO_ROOT / "logs" / "alerts.jsonl"
STATE_PATH = REPO_ROOT / "data" / "alert_state.json"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read_alerts(since: Optional[str] = None, limit: int = 500) -> list[dict]:
    if not ALERTS_LOG.exists():
        return []
    rows = []
    for line in ALERTS_LOG.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if since and (r.get("session_date") or "") < since:
            continue
        rows.append(r)
    acks = (read_json(STATE_PATH, default={}) or {}).get("acks", {})
    for r in rows:
        r["ack_at"] = acks.get(r["id"])
    return rows[-limit:][::-1]


def known_keys() -> set[str]:
    if not ALERTS_LOG.exists():
        return set()
    keys = set()
    for line in ALERTS_LOG.read_text(encoding="utf-8").splitlines():
        try:
            keys.add(json.loads(line)["dedupe_key"])
        except (json.JSONDecodeError, KeyError):
            continue
    return keys


def append_alerts(alerts: list[dict]) -> list[dict]:
    """Persist new alerts (dedupe on key). Returns the stored rows."""
    keys = known_keys()
    stored = []
    ALERTS_LOG.parent.mkdir(parents=True, exist_ok=True)
    with update_json(STATE_PATH, dict):          # same lock serializes writers
        with open(ALERTS_LOG, "a", encoding="utf-8") as f:
            for a in alerts:
                if a["dedupe_key"] in keys:
                    continue
                row = {"id": uuid.uuid4().hex[:12], "created_at": _now(), "channels": {}, **a}
                f.write(json.dumps(row, default=str) + "\n")
                keys.add(a["dedupe_key"])
                stored.append(row)
    return stored


def filter_new(alerts: list[dict]) -> list[dict]:
    keys = known_keys()
    return [a for a in alerts if a["dedupe_key"] not in keys]


def ack(alert_id: str) -> bool:
    with update_json(STATE_PATH, dict) as s:
        s.setdefault("acks", {})[alert_id] = _now()
    return True


def ack_all() -> int:
    rows = read_alerts(limit=100_000)
    with update_json(STATE_PATH, dict) as s:
        acks = s.setdefault("acks", {})
        n = 0
        for r in rows:
            if r["id"] not in acks:
                acks[r["id"]] = _now()
                n += 1
    return n


def record_channels(ids: list[str], channels: dict[str, str]) -> None:
    with update_json(STATE_PATH, dict) as s:
        d = s.setdefault("deliveries", {})
        for i in ids:
            d.setdefault(i, {}).update(channels)


def brief_sent(session: str, when: str) -> bool:
    s = read_json(STATE_PATH, default={}) or {}
    return f"{session}:{when}" in (s.get("briefs_sent") or {})


def mark_brief_sent(session: str, when: str, channels: dict[str, str]) -> None:
    with update_json(STATE_PATH, dict) as s:
        s.setdefault("briefs_sent", {})[f"{session}:{when}"] = {"at": _now(), "channels": channels}


__all__ = ["read_alerts", "append_alerts", "filter_new", "ack", "ack_all", "record_channels",
           "brief_sent", "mark_brief_sent", "ALERTS_LOG", "STATE_PATH"]
