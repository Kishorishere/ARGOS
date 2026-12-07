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


def _fetch_info(ticker: str) -> tuple[str, str | None]:
    """(sector, short company name) from one yfinance `info` call."""
    if ticker.upper() in ETF_SECTOR:
        return ETF_SECTOR[ticker.upper()], None
    try:
        import yfinance as yf
        info = yf.Ticker(ticker).info or {}
        s = info.get("sector")
        name = info.get("shortName") or info.get("longName")
        if not s and (info.get("quoteType") or "").upper() == "ETF":
            return "ETF", name
        return s or "Unknown", name
    except Exception as e:  # noqa: BLE001
        logger.debug("sector lookup failed for %s: %s", ticker, e)
        return "Unknown", None


def _fetch(ticker: str) -> str:
    return _fetch_info(ticker)[0]


def _lookup(ticker: str, need_name: bool = False) -> dict:
    t = ticker.upper()
    data = read_json(CACHE, default={}) or {}
    hit = data.get(t)
    fresh = hit and time.time() - float(hit.get("ts", 0)) < TTL_S
    if fresh and (not need_name or "name" in hit):
        return hit
    s, name = _fetch_info(t)
    if s == "Unknown" and hit:
        s = hit["sector"]
    row = {"sector": s, "name": name or (hit or {}).get("name"), "ts": time.time()}
    with update_json(CACHE, dict) as d:
        d[t] = row
    return row


def sector_of(ticker: str) -> str:
    return _lookup(ticker)["sector"]


_NAME_NOISE = {"inc", "inc.", "corp", "corp.", "corporation", "co", "co.", "company", "the",
               "ltd", "ltd.", "plc", "holdings", "group", "class", "a", "b", "&", "and", "n.v.", "s.a."}


def company_name(ticker: str) -> str | None:
    """Short company name ('Coca-Cola', 'Oracle', 'NVIDIA') for headline
    relevance matching; cached with the sector for 30 days."""
    try:
        name = _lookup(ticker, need_name=True).get("name")
    except Exception:  # noqa: BLE001
        return None
    if not name:
        return None
    import re
    clean = re.sub(r"\([^)]*\)", " ", str(name)).replace(",", " ")      # "Coca-Cola (The)"
    words = [w for w in clean.split() if w.lower() not in _NAME_NOISE]
    return " ".join(words[:2]) if words else None


def etf_for(sector: str | None) -> str | None:
    return SECTOR_ETF.get(sector or "")


__all__ = ["sector_of", "company_name", "etf_for", "SECTOR_ETF", "ETF_SECTOR"]
