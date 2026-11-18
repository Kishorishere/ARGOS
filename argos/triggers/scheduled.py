"""Scheduled-event triggers — things we know are coming on the calendar.

Phase B implements earnings proximity via yfinance's `.calendar` attribute
(the lightest-weight way to get a next-earnings date without a paid feed).
Ex-dividend proximity uses the same source. Fed / CPI / OPEX calendars are
deferred to a later phase — they belong to a different kind of trigger
(market-wide, not per-ticker) and need their own pinned JSON.

Every rule in this module is defensive: if yfinance returns nothing (new
ticker, rate-limited, free-tier flake), the module returns [] silently
rather than raising. A trader would rather see "no scheduled triggers"
than a stack trace in the dashboard.
"""

from __future__ import annotations

import logging
from datetime import datetime

from argos.triggers.base import Trigger

logger = logging.getLogger(__name__)

EARNINGS_WINDOW_DAYS = 5         # fire when earnings are within this many calendar days
EXDIV_WINDOW_DAYS = 3


def _as_date(x) -> datetime | None:
    """yfinance.calendar returns a mix of datetime / pandas Timestamp /
    list[Timestamp] depending on version. Normalize to a plain datetime
    (or None if nothing usable)."""
    if x is None:
        return None
    if isinstance(x, list):
        x = x[0] if x else None
        if x is None:
            return None
    # pandas Timestamp has `to_pydatetime`; datetime passes through.
    to_py = getattr(x, "to_pydatetime", None)
    if callable(to_py):
        return to_py()
    if isinstance(x, datetime):
        return x
    # Last resort: try to parse ISO strings.
    try:
        return datetime.fromisoformat(str(x))
    except Exception:  # noqa: BLE001
        return None


def _calendar(ticker: str) -> dict | None:
    try:
        import yfinance as yf
        cal = yf.Ticker(ticker).calendar
    except Exception as e:  # noqa: BLE001
        logger.debug("yfinance.calendar(%s) failed: %s", ticker, e)
        return None
    # Older yfinance returns a DataFrame; newer returns a dict.
    if cal is None:
        return None
    if hasattr(cal, "to_dict"):
        try:
            return cal.to_dict()
        except Exception:  # noqa: BLE001
            return None
    if isinstance(cal, dict):
        return cal
    return None


EARNINGS_HIGH_DAYS = 2   # ≤2 calendar days → "high" (gap risk on the hold)
_EARN_HIST: dict[str, list] = {}


def _historical_earnings_dates(ticker: str) -> list[datetime]:
    """Past earnings-release dates from SEC EDGAR: 8-K filings carrying
    Item 2.02 ("Results of Operations and Financial Condition") are filed
    on the release day. The yfinance calendar only knows the NEXT date,
    which made this trigger blind for every backtest as_of."""
    t = ticker.upper()
    if t not in _EARN_HIST:
        out: list[datetime] = []
        try:
            from argos.data.edgar import _submissions, ticker_to_cik
            cik = ticker_to_cik(t)
            sub = _submissions(cik) if cik else None
            recent = ((sub or {}).get("filings") or {}).get("recent") or {}
            forms = recent.get("form") or []
            dates = recent.get("filingDate") or []
            items = recent.get("items") or [""] * len(forms)
            for f, d, it in zip(forms, dates, items):
                if f == "8-K" and "2.02" in (it or ""):
                    out.append(datetime.strptime(d, "%Y-%m-%d"))
        except Exception as e:  # noqa: BLE001
            logger.debug("EDGAR earnings dates failed for %s: %s", t, e)
        _EARN_HIST[t] = sorted(set(out))
    return _EARN_HIST[t]


def _earnings_trigger(ticker: str, as_of: str, dt: datetime) -> list[Trigger]:
    as_of_dt = datetime.strptime(as_of, "%Y-%m-%d")
    days = (dt - as_of_dt).days
    if 0 <= days <= EARNINGS_WINDOW_DAYS:
        sev = "high" if days <= EARNINGS_HIGH_DAYS else "medium"
        when = "today" if days == 0 else f"in {days}d"
        return [Trigger(
            ticker=ticker, as_of=as_of, kind="earnings_within_window",
            direction="neutral", magnitude=float(days),
            detail=f"Earnings {when} ({dt.date().isoformat()}) — expect gap risk",
            source="scheduled", severity=sev,
        )]
    return []


def _earnings_proximity(ticker: str, as_of: str, cal: dict) -> list[Trigger]:
    # Keys yfinance has used across versions: "Earnings Date", "earningsDate",
    # also sometimes a tuple of (next_estimate, next_confirmed).
    raw = cal.get("Earnings Date") or cal.get("earningsDate") or cal.get("Earnings")
    dt = _as_date(raw)
    if dt is None:
        return []
    return _earnings_trigger(ticker, as_of, dt)


def _exdiv_proximity(ticker: str, as_of: str, cal: dict) -> list[Trigger]:
    raw = cal.get("Ex-Dividend Date") or cal.get("exDividendDate")
    dt = _as_date(raw)
    if dt is None:
        return []
    as_of_dt = datetime.strptime(as_of, "%Y-%m-%d")
    days = (dt - as_of_dt).days
    if 0 <= days <= EXDIV_WINDOW_DAYS:
        return [Trigger(
            ticker=ticker, as_of=as_of, kind="exdiv_within_window",
            direction="neutral", magnitude=float(days),
            detail=f"Ex-dividend in {days}d ({dt.date().isoformat()})",
            source="scheduled",
        )]
    return []


def check(ticker: str, as_of: str) -> list[Trigger]:
    # Historical as_of (backtests): the live calendar only holds the NEXT
    # event, so use the earnings-date history instead.
    try:
        hist_mode = (datetime.now() - datetime.strptime(as_of, "%Y-%m-%d")).days > 7
    except ValueError:
        hist_mode = False
    if hist_mode:
        as_of_dt = datetime.strptime(as_of, "%Y-%m-%d")
        upcoming = [d for d in _historical_earnings_dates(ticker) if d >= as_of_dt]
        return _earnings_trigger(ticker, as_of, upcoming[0]) if upcoming else []
    cal = _calendar(ticker)
    if not cal:
        return []
    out: list[Trigger] = []
    for fn in (_earnings_proximity, _exdiv_proximity):
        try:
            out.extend(fn(ticker, as_of, cal))
        except Exception as e:  # noqa: BLE001
            logger.debug("trigger.scheduled.%s(%s@%s) failed: %s", fn.__name__, ticker, as_of, e)
    return out
