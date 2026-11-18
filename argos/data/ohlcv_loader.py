"""
OHLCV Data Loader — wraps yfinance with a no-lookahead guard.

§6.2 of the build spec:
"A single data-loading function is the only place in the codebase allowed to
read from raw/. It takes an explicit as_of date and hard-fails if any request
would return data timestamped after it."

This module is that single chokepoint.

Caching (trader-desk M0): every request is served from ONE full-history
frame per ticker, fetched once per completed NY session and kept in memory
plus `data/cache/ohlcv/{TICKER}_{session}.pkl`. Today's partial bar (live
mode) is fetched separately with a 5-minute TTL. Slicing to `as_of_date`
happens after the cache, so the no-lookahead guarantee is unchanged.
`load_many()` batches cache misses into a single `yf.download` call —
yfinance rate-limits aggressively since 2025.
"""

from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import yfinance as yf

logger = logging.getLogger(__name__)

# How many CALENDAR days of history to fetch before as_of_date. 600 ≈ 410
# trading bars, enough for a warmed-up 200-day SMA/EMA and 52-week levels.
# (90 used to give ~63 bars → "EMA200" was really a 63-bar average and
# sma_200 / high_200d were always None.) Prompts use the indicator
# snapshot, not raw bars, so this costs no LLM tokens.
DEFAULT_LOOKBACK_DAYS = 600

REPO_ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = REPO_ROOT / "data" / "cache" / "ohlcv"
HISTORY_START = "2004-01-01"
LIVE_TTL_S = 5 * 60
_RETRIES = 3

_mem: dict[str, tuple[str, pd.DataFrame]] = {}     # ticker → (session, full frame)
_live: dict[str, tuple[float, pd.DataFrame]] = {}  # ticker → (fetched_at, recent bars)
_lock = threading.Lock()


def _normalize(df: pd.DataFrame | None) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(columns=["Open", "High", "Low", "Close", "Volume"])
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df[[c for c in ("Open", "High", "Low", "Close", "Volume") if c in df.columns]]
    df = df.dropna(subset=["Close"])
    if getattr(df.index, "tz", None) is not None:
        df.index = df.index.tz_localize(None)
    return df.sort_index()


def _download(tickers: list[str] | str, start: str, end: str) -> pd.DataFrame:
    """yf.download with retry + backoff (rate limits / transient errors)."""
    last: Exception | None = None
    for attempt in range(_RETRIES):
        try:
            df = yf.download(tickers, start=start, end=end, progress=False,
                             auto_adjust=True, group_by="ticker" if isinstance(tickers, list) else "column",
                             threads=True)
            if df is not None and not df.empty:
                return df
            last = ValueError("empty download")
        except Exception as e:  # noqa: BLE001
            last = e
        time.sleep(1.5 * (attempt + 1))
    logger.warning("yfinance download failed for %s: %s", tickers, last)
    return pd.DataFrame()


def _session_key() -> str:
    from argos.market_calendar import last_completed_session
    return last_completed_session().isoformat()


def _disk_path(ticker: str, session: str) -> Path:
    return CACHE_DIR / f"{ticker.upper()}_{session}.pkl"


def _store(ticker: str, session: str, df: pd.DataFrame) -> None:
    _mem[ticker] = (session, df)
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        df.to_pickle(_disk_path(ticker, session))
        for old in CACHE_DIR.glob(f"{ticker.upper()}_*.pkl"):
            if old.name != _disk_path(ticker, session).name:
                old.unlink(missing_ok=True)
    except OSError as e:
        logger.debug("ohlcv disk cache write failed for %s: %s", ticker, e)


def _cached(ticker: str, session: str) -> pd.DataFrame | None:
    hit = _mem.get(ticker)
    if hit and hit[0] == session:
        return hit[1]
    p = _disk_path(ticker, session)
    if p.exists():
        try:
            df = pd.read_pickle(p)
            _mem[ticker] = (session, df)
            return df
        except Exception:  # noqa: BLE001
            return None
    return None


def _history_frames(tickers: list[str]) -> dict[str, pd.DataFrame]:
    """Full history through the last completed session, batched on misses."""
    from argos.market_calendar import last_completed_session
    session = _session_key()
    end = (last_completed_session() + timedelta(days=1)).isoformat()
    out: dict[str, pd.DataFrame] = {}
    with _lock:
        missing = []
        for t in tickers:
            df = _cached(t, session)
            if df is None:
                missing.append(t)
            else:
                out[t] = df
        if missing:
            raw = _download(missing if len(missing) > 1 else missing[0], HISTORY_START, end)
            for t in missing:
                if len(missing) > 1:
                    try:
                        sub = raw[t] if (not raw.empty and t in raw.columns.get_level_values(0)) else None
                    except Exception:  # noqa: BLE001
                        sub = None
                else:
                    sub = raw
                df = _normalize(sub)
                if not df.empty:
                    _store(t, session, df)
                out[t] = df
    return out


def _live_bars(ticker: str) -> pd.DataFrame:
    """Recent bars incl. today's partial one (5-min TTL)."""
    now = time.time()
    hit = _live.get(ticker)
    if hit and now - hit[0] < LIVE_TTL_S:
        return hit[1]
    start = (datetime.now() - timedelta(days=10)).strftime("%Y-%m-%d")
    end = (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%d")
    df = _normalize(_download(ticker, start, end))
    _live[ticker] = (now, df)
    return df


def _prefetch_live(tickers: list[str]) -> None:
    """Batch-refresh the live (recent bars) cache for tickers whose entry is
    older than LIVE_TTL_S — one download instead of one per ticker."""
    now = time.time()
    stale = [t for t in tickers if not (_live.get(t) and now - _live[t][0] < LIVE_TTL_S)]
    if len(stale) < 2:
        return
    start = (datetime.now() - timedelta(days=10)).strftime("%Y-%m-%d")
    end = (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%d")
    raw = _download(stale, start, end)
    for t in stale:
        try:
            sub = raw[t] if (not raw.empty and t in raw.columns.get_level_values(0)) else None
        except Exception:  # noqa: BLE001
            sub = None
        _live[t] = (now, _normalize(sub))


def _frame_for(ticker: str, as_of: datetime, allow_today: bool) -> pd.DataFrame:
    hist = _history_frames([ticker]).get(ticker)
    df = hist if hist is not None else pd.DataFrame()
    if allow_today:
        recent = _live_bars(ticker)
        if not recent.empty:
            df = pd.concat([df, recent[~recent.index.isin(df.index)]]).sort_index()
    return df


def _window(ticker: str, df: pd.DataFrame, as_of_date: str, as_of: datetime,
            lookback_days: int) -> dict:
    start_date = as_of - timedelta(days=lookback_days)
    if df is None or df.empty:
        raise ValueError(f"No OHLCV data found for {ticker} in range "
                         f"{start_date.date()} to {as_of.date()}")
    sl = df[(df.index >= pd.Timestamp(start_date)) & (df.index <= pd.Timestamp(as_of))]
    if sl.empty:
        raise ValueError(f"No OHLCV data found for {ticker} in range "
                         f"{start_date.date()} to {as_of.date()}")

    # Final no-lookahead check (belt and braces after slicing).
    last_row_date = sl.index[-1].to_pydatetime().replace(hour=0, minute=0, second=0, microsecond=0)
    if last_row_date > as_of:
        raise ValueError(f"Data leakage detected! Last row date {last_row_date.date()} "
                         f"is after as_of_date {as_of.date()}")

    records = [{
        "date": d.strftime("%Y-%m-%d"),
        "open": float(r["Open"]), "high": float(r["High"]),
        "low": float(r["Low"]), "close": float(r["Close"]),
        "volume": int(r["Volume"]) if pd.notna(r.get("Volume")) else 0,
    } for d, r in sl.iterrows()]
    logger.info("Loaded %d OHLCV rows for %s", len(records), ticker)
    return {
        "ticker": ticker,
        "as_of_date": as_of_date,
        "ohlcv": records,
        "rows": len(records),
        "date_range": f"{records[0]['date']} to {records[-1]['date']}",
    }


def _guard(as_of_date: str, allow_today: bool) -> datetime:
    as_of = datetime.strptime(as_of_date, "%Y-%m-%d")
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if as_of > today or (as_of == today and not allow_today):
        raise ValueError(
            f"as_of_date ({as_of_date}) must be strictly in the past "
            f"(set allow_today=True for live mode). "
            f"This prevents data leakage in backtesting."
        )
    return as_of


def load_ohlcv(
    ticker: str,
    as_of_date: str,
    lookback_days: int = DEFAULT_LOOKBACK_DAYS,
    allow_today: bool = False,
) -> dict:
    """Load OHLCV data for a ticker, strictly limited to data up to as_of_date.

    Args:
        ticker: Stock ticker symbol (e.g., "AAPL").
        as_of_date: The evaluation date in "YYYY-MM-DD" format. No data after this date.
        lookback_days: How many calendar days of history to fetch before as_of_date.
        allow_today: Live-mode escape hatch. When True, as_of_date may equal today
            (so live snapshots/analyzes can run on partial intraday data). The
            no-lookahead guard still rejects *future* dates in either mode;
            backtest callers leave this False to preserve the leakage guarantee.

    Returns:
        Dict with keys: ticker, as_of_date, ohlcv (list of dicts), and metadata.

    Raises:
        ValueError: If as_of_date is strictly in the future (always), or equals
            today when allow_today is False, or data is empty.
    """
    as_of = _guard(as_of_date, allow_today)
    df = _frame_for(ticker, as_of, allow_today)
    return _window(ticker, df, as_of_date, as_of, lookback_days)


def load_many(tickers: list[str], as_of_date: str,
              lookback_days: int = DEFAULT_LOOKBACK_DAYS,
              allow_today: bool = False) -> dict[str, dict]:
    """Batch version of load_ohlcv: one yfinance call for all cache misses.
    Returns {ticker: window | {"error": str}} — never raises per ticker."""
    as_of = _guard(as_of_date, allow_today)
    tickers = [t.upper() for t in tickers]
    frames = _history_frames(tickers)
    if allow_today:
        _prefetch_live(tickers)
    out: dict[str, dict] = {}
    for t in tickers:
        try:
            df = frames.get(t)
            if allow_today:
                recent = _live_bars(t)
                if not recent.empty:
                    base = df if df is not None else pd.DataFrame()
                    df = pd.concat([base, recent[~recent.index.isin(base.index)]]).sort_index()
            out[t] = _window(t, df, as_of_date, as_of, lookback_days)
        except Exception as e:  # noqa: BLE001
            out[t] = {"ticker": t, "error": str(e)}
    return out


def clear_cache() -> None:
    """Drop the in-memory caches (tests / manual refresh)."""
    _mem.clear()
    _live.clear()


__all__ = ["load_ohlcv", "load_many", "clear_cache", "DEFAULT_LOOKBACK_DAYS"]
