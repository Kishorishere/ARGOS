"""Why is it moving? — deterministic move attribution (0 tokens) + an
optional one-call narrative.

  GET  /api/explain/market?as_of=          SPY/QQQ, VIX, sector leaders/laggards, regime
  GET  /api/explain/{ticker}?as_of=&analogs=0
                                           market / sector / stock-specific split over
                                           1/5/20 sessions, catalysts, direction context
                                           with measured skill, levels
  POST /api/explain/{ticker}/narrate?as_of=
                                           ONE flash-lite call over the compact JSON
                                           (memoized; refused up front when the daily
                                           budget can't cover it)
"""
from __future__ import annotations

import time
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

router = APIRouter(prefix="/api/explain", tags=["explain"])

_TTL_S = 300
_cache: dict[tuple, tuple[float, dict]] = {}

DATE = r"^\d{4}-\d{2}-\d{2}$"


def _cached(key: tuple, fn):
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < _TTL_S:
        return hit[1]
    val = fn()
    _cache[key] = (time.time(), val)
    return val


@router.get("/market")
def market(as_of: Optional[str] = Query(None, pattern=DATE)) -> dict:
    from argos.explain import explain_market
    return _cached(("market", as_of), lambda: explain_market(as_of))


@router.get("/{ticker}")
def ticker_explain(ticker: str, as_of: Optional[str] = Query(None, pattern=DATE),
                   analogs: bool = False) -> dict:
    if not ticker.strip():
        raise HTTPException(status_code=400, detail="ticker required")
    from argos.explain import explain, narrate_estimate
    out = _cached((ticker.upper(), as_of, analogs), lambda: explain(ticker.upper(), as_of, analogs))
    if out.get("ok"):
        out = {**out, "narrate_estimate_tokens": narrate_estimate(out)}
    return out


@router.post("/{ticker}/narrate")
def ticker_narrate(ticker: str, as_of: Optional[str] = Query(None, pattern=DATE)) -> dict:
    from argos.budget import BudgetExceeded, remaining_today
    from argos.explain import explain, narrate, narrate_estimate
    e = _cached((ticker.upper(), as_of, False), lambda: explain(ticker.upper(), as_of))
    if not e.get("ok"):
        raise HTTPException(status_code=400, detail=e.get("error") or "explain unavailable")
    est = narrate_estimate(e)
    rem = remaining_today()
    if rem is not None and rem < est:
        raise HTTPException(status_code=429, detail={
            "error": "budget_exceeded", "remaining_tokens": rem, "estimate_tokens": est,
            "message": f"Daily token budget: {rem} left, a narrative needs ~{est}."})
    try:
        return {"ticker": ticker.upper(), "as_of": e.get("as_of"), "estimate_tokens": est, **narrate(e)}
    except BudgetExceeded as ex:
        raise HTTPException(status_code=429, detail={"error": "budget_exceeded", "message": str(ex)}) from ex
    except Exception as ex:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"narrative failed: {ex}") from ex
