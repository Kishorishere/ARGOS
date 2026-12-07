"""Agent-output memo for LIVE runs — don't pay twice for the same inputs.

`argos.llm_cache` already caches by exact (prompt, model), but live prompts
carry the date, so a re-run tomorrow on identical evidence (same headlines,
same 10-Q) is a cache miss and a fresh bill. The memo keys on the
*evidence* instead:

  sentiment     ticker + the set of headline URLs/titles shown to the agent
  fundamentals  ticker + latest EDGAR quarter end + filing date
                (invalidated if price moved > MAX_PRICE_DRIFT since, because
                the prompt's P/E would be materially different)

Only used when `argos.market_calendar.is_live_as_of(as_of)` — backtests stay
on the deterministic llm_cache path so journals remain reproducible.
A memo hit is journalled as such (`memo: {hit, from_as_of, key}`) so a
reviewer can always tell a reused verdict from a fresh one.

Disable with AGENT_MEMO=0.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any, Optional

from argos.store import read_json, update_json

REPO_ROOT = Path(__file__).resolve().parents[1]
MEMO_DIR = REPO_ROOT / "data" / "cache" / "agent_memo"
MAX_AGE_S = 30 * 24 * 3600
MAX_ENTRIES = 400
MAX_PRICE_DRIFT = 0.10


def enabled() -> bool:
    return os.environ.get("AGENT_MEMO", "1").strip().lower() not in ("0", "false", "no", "off")


def key_of(*parts: Any) -> str:
    raw = json.dumps(parts, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:20]


def _path(agent: str) -> Path:
    return MEMO_DIR / f"{agent}.json"


def get(agent: str, key: str) -> Optional[dict]:
    if not enabled():
        return None
    row = (read_json(_path(agent), default={}) or {}).get(key)
    if not row or time.time() - float(row.get("ts", 0)) > MAX_AGE_S:
        return None
    return row


def put(agent: str, key: str, output: dict, as_of: str, extra: Optional[dict] = None) -> None:
    if not enabled():
        return
    MEMO_DIR.mkdir(parents=True, exist_ok=True)
    with update_json(_path(agent), dict) as d:
        d[key] = {"ts": time.time(), "as_of": as_of, "output": output, **(extra or {})}
        if len(d) > MAX_ENTRIES:
            for k in sorted(d, key=lambda k: d[k].get("ts", 0))[: len(d) - MAX_ENTRIES]:
                d.pop(k, None)


__all__ = ["enabled", "key_of", "get", "put", "MAX_PRICE_DRIFT"]
