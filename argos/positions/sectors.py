"""Ticker → sector (Yahoo classification, GICS-compatible) + SPDR ETF map.

yfinance `Ticker.info` is slow (~1 s) and rate-limited, so results are
cached for 30 days in `data/cache/sectors.json`. Unknown → "Unknown"
(never blocks a position from being added).
"""
from __future__ import annotations

import logging
import time
from pathlib import Path

from argos.store import read_json, update_json

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[2]
CACHE = REPO_ROOT / "data" / "cache" / "sectors.json"
TTL_S = 30 * 24 * 3600

# Yahoo sector name → Select Sector SPDR ETF (GICS sector)
SECTOR_ETF: dict[str, str] = {
    "Technology": "XLK",
    "Financial Services": "XLF",
    "Consumer Cyclical": "XLY",
    "Consumer Defensive": "XLP",
    "Healthcare": "XLV",
    "Communication Services": "XLC",
    "Industrials": "XLI",
    "Energy": "XLE",
    "Utilities": "XLU",
    "Real Estate": "XLRE",
    "Basic Materials": "XLB",
}
ETF_SECTOR = {v: k for k, v in SECTOR_ETF.items()}


def _fetch(ticker: str) -> str:
    if ticker.upper() in ETF_SECTOR:
        return ETF_SECTOR[ticker.upper()]
    try:
        import yfinance as yf
        info = yf.Ticker(ticker).info or {}
        s = info.get("sector")
        if not s and (info.get("quoteType") or "").upper() == "ETF":
            return "ETF"
        return s or "Unknown"
    except Exception as e:  # noqa: BLE001
        logger.debug("sector lookup failed for %s: %s", ticker, e)
        return "Unknown"


def sector_of(ticker: str) -> str:
    t = ticker.upper()
    data = read_json(CACHE, default={}) or {}
    hit = data.get(t)
    if hit and time.time() - float(hit.get("ts", 0)) < TTL_S:
        return hit["sector"]
    s = _fetch(t)
    if s != "Unknown" or not hit:
        with update_json(CACHE, dict) as d:
            d[t] = {"sector": s, "ts": time.time()}
    return s if s != "Unknown" or not hit else hit["sector"]


def etf_for(sector: str | None) -> str | None:
    return SECTOR_ETF.get(sector or "")


__all__ = ["sector_of", "etf_for", "SECTOR_ETF", "ETF_SECTOR"]
