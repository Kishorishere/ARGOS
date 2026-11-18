"""Watchlist CRUD — the Dashboard's source of truth.

  GET    /api/watchlist         — current list
  POST   /api/watchlist         — body {ticker: "AAPL"} → appends if valid+new
  DELETE /api/watchlist/{t}     — drops the ticker

Storage is a file on disk (see services/watchlist.py); zero auth.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from server.services.watchlist import add_ticker, list_watchlist, remove_ticker

router = APIRouter(prefix="/api/watchlist", tags=["watchlist"])


class AddRequest(BaseModel):
    ticker: str = Field(..., min_length=1, max_length=10)


@router.get("")
def get_watchlist() -> dict:
    return {"tickers": list_watchlist()}


@router.post("")
def post_watchlist(req: AddRequest) -> dict:
    try:
        tickers = add_ticker(req.ticker)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return {"tickers": tickers}


@router.delete("/{ticker}")
def delete_watchlist(ticker: str) -> dict:
    tickers = remove_ticker(ticker)
    return {"tickers": tickers}
