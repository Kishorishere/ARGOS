"""News API.

  GET /api/news/{ticker}?days=7&limit=20&fresh=0 — Finnhub company-news
      fresh=1 bypasses the 5-minute cache (UI refresh button)
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

router = APIRouter(prefix="/api/news", tags=["news"])


@router.get("/{ticker}")
def ticker_news(
    ticker: str,
    days: int = Query(7, ge=1, le=30),
    limit: int = Query(20, ge=1, le=100),
    fresh: bool = Query(False),
) -> dict:
    if not ticker.strip():
        raise HTTPException(status_code=400, detail="ticker required")
    from argos.data.news import recent_news
    out = recent_news(ticker.upper(), days=days, limit=limit, fresh=fresh)
    # Mark (not drop) headlines that don't name the company, so the UI can dim them.
    from argos.data.news import relevant_items
    out["n_relevant"] = len(relevant_items(out.get("items") or [], ticker.upper()))
    return out
