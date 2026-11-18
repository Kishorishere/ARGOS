"""Persistent user watchlist — the Dashboard reads/writes through this.

Storage: `data/watchlist.json`, shape `{"tickers": ["NVDA", "TSLA", ...]}`.

On first access we seed from `data/universe/nasdaq_focus.json` so a fresh
checkout still boots with the reference universe. From then on the file is
the source of truth — the frontend adds/removes without re-seeding.
"""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
WATCHLIST_PATH = REPO_ROOT / "data" / "watchlist.json"
UNIVERSE_SEED = REPO_ROOT / "data" / "universe" / "nasdaq_focus.json"

_TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.\-]{0,9}$")  # NVDA, BRK.B, RDS-A
_lock = threading.Lock()


def _seed_tickers() -> list[str]:
    try:
        if UNIVERSE_SEED.exists():
            data = json.loads(UNIVERSE_SEED.read_text(encoding="utf-8"))
            tickers = data.get("tickers") or []
            return [str(t).upper() for t in tickers if isinstance(t, str)]
    except Exception:  # noqa: BLE001
        pass
    return []


def _read_raw() -> dict:
    if not WATCHLIST_PATH.exists():
        return {"tickers": _seed_tickers()}
    try:
        data = json.loads(WATCHLIST_PATH.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {"tickers": _seed_tickers()}
        tickers = data.get("tickers") or []
        return {"tickers": [str(t).upper() for t in tickers if isinstance(t, str)]}
    except Exception:  # noqa: BLE001
        return {"tickers": _seed_tickers()}


def _write(data: dict) -> None:
    WATCHLIST_PATH.parent.mkdir(parents=True, exist_ok=True)
    WATCHLIST_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


def list_watchlist() -> list[str]:
    with _lock:
        data = _read_raw()
        # Persist the seed on first read so subsequent writes have a target.
        if not WATCHLIST_PATH.exists():
            _write(data)
        return list(data["tickers"])


def add_ticker(ticker: str) -> list[str]:
    ticker = (ticker or "").strip().upper()
    if not _TICKER_RE.match(ticker):
        raise ValueError(f"invalid ticker: {ticker!r}")
    with _lock:
        data = _read_raw()
        tickers = list(data["tickers"])
        if ticker in tickers:
            return tickers
        tickers.append(ticker)
        _write({"tickers": tickers})
        return tickers


def remove_ticker(ticker: str) -> list[str]:
    ticker = (ticker or "").strip().upper()
    with _lock:
        data = _read_raw()
        tickers = [t for t in data["tickers"] if t != ticker]
        _write({"tickers": tickers})
        return tickers
