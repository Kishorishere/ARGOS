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

import threading
import time
from concurrent.futures import ThreadPoolExecutor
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
    """Live as_of = the NY session (never the local Nepal date)."""
    from argos.market_calendar import live_as_of
    return live_as_of()


_refreshing: set[tuple[str, str]] = set()
_refresh_lock = threading.Lock()
_pool = ThreadPoolExecutor(max_workers=6, thread_name_prefix="triggers")


def _compute(ticker: str, as_of: str) -> list[dict]:
    key = (ticker.upper(), as_of)
    fires = [t.to_dict() for t in check_all(ticker, as_of)]
    _cache[key] = (time.time() + TRIGGER_TTL_SECONDS, list(fires))
    return fires


def _refresh_in_background(ticker: str, as_of: str) -> None:
    key = (ticker.upper(), as_of)
    with _refresh_lock:
        if key in _refreshing:
            return
        _refreshing.add(key)

    def job():
        try:
            _compute(ticker, as_of)
        except Exception:  # noqa: BLE001
            pass
        finally:
            with _refresh_lock:
                _refreshing.discard(key)
    _pool.submit(job)


def _check_cached(ticker: str, as_of: str, force: bool) -> tuple[list[dict], bool]:
    """Return (fires, from_cache).

    Stale-while-revalidate: an expired entry is returned immediately (marked
    cached) while a background refresh recomputes it, so the dashboard never
    blocks on EDGAR/yfinance. Only a cold miss (or force) computes inline.
    """
    key = (ticker.upper(), as_of)
    now = time.time()
    hit = _cache.get(key)
    if not force and hit:
        if hit[0] <= now:
            _refresh_in_background(ticker, as_of)
        return list(hit[1]), True
    return _compute(ticker, as_of), False


@router.get("")
def list_triggers(
    as_of: str | None = Query(None),
    force: bool = Query(False, description="skip the 15-min cache"),
) -> dict:
    """Scan the watchlist for fired triggers — tickers in PARALLEL (was a
    serial loop: 6 tickers × up to 40s of EDGAR fetches ≈ 200s)."""
    as_of = as_of or _today_iso()
    tickers = list(list_watchlist())

    def one(ticker: str) -> dict:
        try:
            fires, cached = _check_cached(ticker, as_of, force)
        except Exception as e:  # noqa: BLE001
            return {"ticker": ticker, "error": str(e), "triggers": []}
        return {"ticker": ticker, "n": len(fires), "triggers": fires, "cached": cached}

    out = list(_pool.map(one, tickers)) if tickers else []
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
