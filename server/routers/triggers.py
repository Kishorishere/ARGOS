"""Triggers API.

  GET /api/triggers/{ticker}?as_of=YYYY-MM-DD  — fired triggers for one ticker
  GET /api/triggers                            — scan every watchlist ticker

The dashboard polls the batch route every few minutes. yfinance / Finnhub
calls are slow (~0.5–2s per ticker) and rate-limited, so we cache the
per-ticker result for TRIGGER_TTL_SECONDS (default 15 min). Pass
`?force=1` to bypass the cache for a specific refresh.

Both endpoints are read-only and zero LLM calls.
"""
from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query

from argos.triggers import check_all
from server.services.watchlist import list_watchlist

REPO_ROOT = Path(__file__).resolve().parents[2]

TRIGGER_TTL_SECONDS = 15 * 60  # 15 min — plenty fresh for a human-watched desk

router = APIRouter(prefix="/api/triggers", tags=["triggers"])

# Simple in-process cache: (ticker, as_of) → (expires_at_epoch, payload[])
_cache: dict[tuple[str, str], tuple[float, list[dict]]] = {}


def _today_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _check_cached(ticker: str, as_of: str, force: bool) -> tuple[list[dict], bool]:
    """Return (fires, from_cache). Populates the cache on miss."""
    key = (ticker.upper(), as_of)
    now = time.time()
    if not force:
        hit = _cache.get(key)
        if hit and hit[0] > now:
            return list(hit[1]), True
    fires = [t.to_dict() for t in check_all(ticker, as_of)]
    _cache[key] = (now + TRIGGER_TTL_SECONDS, list(fires))
    return fires, False


@router.get("")
def list_triggers(
    as_of: str | None = Query(None),
    force: bool = Query(False, description="skip the 15-min cache"),
) -> dict:
    """Scan the watchlist for fired triggers. Returns one entry per ticker
    with its fired triggers (empty list when nothing fires)."""
    as_of = as_of or _today_iso()
    out: list[dict] = []
    for ticker in list_watchlist():
        try:
            fires, cached = _check_cached(ticker, as_of, force)
        except Exception as e:  # noqa: BLE001
            out.append({"ticker": ticker, "error": str(e), "triggers": []})
            continue
        out.append({
            "ticker": ticker, "n": len(fires),
            "triggers": fires, "cached": cached,
        })
    return {
        "as_of": as_of,
        "n_tickers": len(out),
        "cache_ttl_seconds": TRIGGER_TTL_SECONDS,
        "tickers": out,
    }


@router.get("/{ticker}")
def ticker_triggers(
    ticker: str,
    as_of: str | None = Query(None),
    force: bool = Query(False),
) -> dict:
    if not ticker.strip():
        raise HTTPException(status_code=400, detail="ticker required")
    as_of = as_of or _today_iso()
    try:
        fires, cached = _check_cached(ticker, as_of, force)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(e)) from e
    return {
        "ticker": ticker.upper(), "as_of": as_of,
        "n": len(fires), "triggers": fires, "cached": cached,
    }
