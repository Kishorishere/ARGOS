"""Live analyze endpoint — run the committee on today's data.

  POST /api/analyze/{ticker}         → kicks off a live run, returns {run_id}
  GET  /api/analyze/{run_id}/stream  → SSE live event stream (identical to /api/runs/{id}/stream)

A wrapper around server.services.runner.start_run that fills in sensible
live-mode defaults (as_of=today, live=True) and routes the journal to
logs/decisions/live/{market}/{ticker}/. The actual SSE stream is already
served by /api/runs/{id}/stream — the analyze endpoint reuses the same hub.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from server.services.runner import start_run

router = APIRouter(prefix="/api/analyze", tags=["analyze"])


def _today_iso(market: str = "nasdaq") -> str:
    """Live as_of: the NY session for US tickers (not the local Nepal date)."""
    from argos.market_calendar import live_as_of
    return live_as_of(market)


def _is_live(as_of: str, market: str) -> bool:
    from argos.market_calendar import is_live_as_of
    return is_live_as_of(as_of, market)


class AnalyzeRequest(BaseModel):
    market: str = Field("nasdaq", pattern="^(nasdaq|nepse)$")
    as_of: str | None = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    max_debate_rounds: int | None = Field(None, ge=1, le=10)
    persist: bool = True
    # Trader intent. holding_mode="entry" (default) asks the committee
    # for a BUY/HOLD call for the given horizon. "manage" asks SELL/HOLD
    # on an existing position; horizon is ignored.
    holding_mode: str | None = Field("entry", pattern="^(entry|manage)$")
    horizon_days: int | None = Field(None, ge=1, le=3650)
    # Convene the committee even if the rule-based pre-gate would skip.
    force: bool = False


@router.get("/estimate/{ticker}")
def estimate(ticker: str) -> dict:
    """Expected tokens for one convened decision + today's remaining budget.
    (A pre-gate skip costs 0 tokens; this is the cost if the committee runs.)"""
    from argos.budget import daily_budget, estimate_decision_tokens, remaining_today
    est = estimate_decision_tokens()
    b = daily_budget()
    return {"ticker": ticker.upper(), **est,
            "budget_tokens": b if b > 0 else None,
            "remaining_tokens": remaining_today()}


@router.post("/{ticker}")
def start_analyze(ticker: str, req: AnalyzeRequest | None = None) -> dict:
    if not ticker.strip():
        raise HTTPException(status_code=400, detail="ticker required")
    req = req or AnalyzeRequest()
    as_of = req.as_of or _today_iso(req.market)

    from argos.budget import estimate_decision_tokens, remaining_today
    remaining = remaining_today()
    est = estimate_decision_tokens()["estimate_tokens"]
    if remaining is not None and remaining < est:
        raise HTTPException(status_code=429, detail={
            "error": "budget_exceeded", "remaining_tokens": remaining,
            "estimate_tokens": est,
            "message": f"Daily token budget: {remaining} left, a committee run needs ~{est}.",
        })
    try:
        run_id = start_run({
            "market": req.market,
            "ticker": ticker.upper(),
            "date": as_of,
            "max_debate_rounds": req.max_debate_rounds,
            "persist": req.persist,
            "live": _is_live(as_of, req.market),
            "holding_mode": req.holding_mode or "entry",
            "horizon_days": req.horizon_days,
            "force": req.force,
        })
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(e)) from e
    return {
        "run_id": run_id,
        "ticker": ticker.upper(),
        "as_of": as_of,
        "live": _is_live(as_of, req.market),
        "stream_url": f"/api/runs/{run_id}/stream",
    }
