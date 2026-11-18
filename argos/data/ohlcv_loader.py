"""
OHLCV Data Loader — wraps yfinance with a no-lookahead guard.

§6.2 of the build spec:
"A single data-loading function is the only place in the codebase allowed to
read from raw/. It takes an explicit as_of date and hard-fails if any request
would return data timestamped after it."

This module is that single chokepoint.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

import pandas as pd
import yfinance as yf

logger = logging.getLogger(__name__)

# How many CALENDAR days of history to fetch before as_of_date. 600 ≈ 410
# trading bars, enough for a warmed-up 200-day SMA/EMA and 52-week levels.
# (90 used to give ~63 bars → "EMA200" was really a 63-bar average and
# sma_200 / high_200d were always None.) Prompts use the indicator
# snapshot, not raw bars, so this costs no LLM tokens.
DEFAULT_LOOKBACK_DAYS = 600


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
    as_of = datetime.strptime(as_of_date, "%Y-%m-%d")

    # No-lookahead guard: future dates always fail; today fails unless allow_today.
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if as_of > today or (as_of == today and not allow_today):
        raise ValueError(
            f"as_of_date ({as_of_date}) must be strictly in the past "
            f"(set allow_today=True for live mode). "
            f"This prevents data leakage in backtesting."
        )

    start_date = as_of - timedelta(days=lookback_days)
    end_date = as_of + timedelta(days=1)  # yfinance end is exclusive

    logger.info(
        "Loading OHLCV for %s from %s to %s",
        ticker,
        start_date.strftime("%Y-%m-%d"),
        end_date.strftime("%Y-%m-%d"),
    )

    df = yf.download(
        ticker,
        start=start_date.strftime("%Y-%m-%d"),
        end=end_date.strftime("%Y-%m-%d"),
        progress=False,
        auto_adjust=True,
    )

    if df.empty:
        raise ValueError(
            f"No OHLCV data found for {ticker} in range "
            f"{start_date.date()} to {as_of.date()}"
        )

    # Flatten MultiIndex columns if present (yfinance sometimes adds them)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    # Final no-lookahead check: no row should have a date after as_of_date
    # (equal is allowed in live mode — the last bar is today's partial bar).
    last_row_date = df.index[-1].to_pydatetime().replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    if last_row_date > as_of:
        raise ValueError(
            f"Data leakage detected! Last row date {last_row_date.date()} "
            f"is after as_of_date {as_of.date()}"
        )

    # Convert to list of dicts for easy serialization
    ohlcv_records = []
    for date, row in df.iterrows():
        ohlcv_records.append({
            "date": date.strftime("%Y-%m-%d"),
            "open": float(row["Open"]),
            "high": float(row["High"]),
            "low": float(row["Low"]),
            "close": float(row["Close"]),
            "volume": int(row["Volume"]),
        })

    logger.info("Loaded %d OHLCV rows for %s", len(ohlcv_records), ticker)

    return {
        "ticker": ticker,
        "as_of_date": as_of_date,
        "ohlcv": ohlcv_records,
        "rows": len(ohlcv_records),
        "date_range": f"{ohlcv_records[0]['date']} to {ohlcv_records[-1]['date']}",
    }
