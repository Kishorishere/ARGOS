"""Trade plan — entry zone, stop, target, size in shares/$ for THIS account.

Pure risk management, zero LLM, and deliberately NOT built on
`argos.portfolio.sizing.compute_size`: that sizer scales by a Kelly cap and
a conviction multiplier driven by committee "edge", and the audit measured
no directional skill in that edge. A plan must be sized only by things that
are true regardless of forecasts: equity, risk per trade, stop distance, the
open-risk (heat) cap, cash, and the sector cap.

    stop    = entry − stop_atr_mult × ATR14        (user can override)
    1R      = entry − stop
    target  = entry + target_r × R                (user can override)
    shares  = floor( min(equity·risk_pct, remaining_heat_budget) / R )
              capped by cash on hand and by the sector exposure cap

Warnings (each with severity): earnings inside the planned hold, nearest
resistance below the target, stop sitting just above support, no ATR,
already holding, risk budget exhausted, regime risk-off (M4).
"""
from __future__ import annotations

import hashlib
import math
from datetime import datetime
from typing import Any, Optional

from argos.positions.models import Settings

EDGE_NOTE = ("This plan is risk management, not a forecast: it sizes the trade so a stop-out "
             "costs ~{risk_pct:.1%} of equity. Nothing here predicts direction.")


def _today() -> str:
    """Live as_of = the NY session (never the local Nepal date)."""
    from argos.market_calendar import live_as_of
    return live_as_of()


def next_earnings_date(ticker: str, as_of: str) -> Optional[str]:
    """Next earnings date on/after as_of. Live: yfinance calendar; history:
    EDGAR 8-K Item 2.02 filing dates (argos.triggers.scheduled)."""
    from argos.triggers import scheduled
    try:
        hist_mode = (datetime.now() - datetime.strptime(as_of, "%Y-%m-%d")).days > 7
    except ValueError:
        return None
    try:
        if not hist_mode:
            cal = scheduled._calendar(ticker)
            if cal:
                raw = cal.get("Earnings Date") or cal.get("earningsDate") or cal.get("Earnings")
                dt = scheduled._as_date(raw)
                if dt is not None and dt.strftime("%Y-%m-%d") >= as_of:
                    return dt.strftime("%Y-%m-%d")
        ref = datetime.strptime(as_of, "%Y-%m-%d")
        nxt = [d for d in scheduled._historical_earnings_dates(ticker) if d >= ref]
        return nxt[0].strftime("%Y-%m-%d") if nxt else None
    except Exception:  # noqa: BLE001
        return None


def _regime() -> Optional[dict]:
    try:
        from argos.regime import current_regime  # M4
        return current_regime()
    except Exception:  # noqa: BLE001
        return None


def size_shares(equity: float, risk_pct: float, entry: float, stop: float,
                remaining_heat: float, cash: float,
                sector_room: Optional[float] = None) -> dict:
    """Pure sizing. Returns shares and which constraint bound."""
    if stop >= entry:
        raise ValueError("stop must be below entry for a long plan")
    r = entry - stop
    per_trade = equity * risk_pct
    risk_allow = max(0.0, min(per_trade, remaining_heat))
    caps = {"risk": math.floor(risk_allow / r),
            "cash": math.floor(max(cash, 0.0) / entry)}
    if sector_room is not None:
        caps["sector"] = math.floor(max(sector_room, 0.0) / entry)
    shares = max(0, min(caps.values()))
    binding = min(caps, key=caps.get)
    if shares and binding == "risk" and per_trade > remaining_heat:
        binding = "heat_cap"
    return {"shares": shares, "binding": binding, "caps": caps,
            "risk_per_share": r, "per_trade_risk": per_trade,
            "risk_allowed": risk_allow, "risk_dollars": shares * r,
            "notional": shares * entry}


def build_plan(ticker: str, settings: Settings, as_of: Optional[str] = None,
               entry: Optional[float] = None, stop: Optional[float] = None,
               target: Optional[float] = None, book: Optional[dict] = None,
               open_positions: Optional[list[dict]] = None) -> dict[str, Any]:
    from argos.data.ohlcv_loader import load_ohlcv
    from argos.indicators.engine import compute_snapshot
    from argos.market_calendar import add_sessions, sessions_between

    ticker = ticker.upper()
    as_of = as_of or _today()
    live = as_of >= _today()
    w = load_ohlcv(ticker, as_of, allow_today=live)
    bars = w["ohlcv"]
    snap = compute_snapshot(bars, ticker=ticker, as_of_date=as_of).model_dump()
    vol, st = snap.get("volatility") or {}, snap.get("structure") or {}
    atr = vol.get("atr_14")
    last_close = float(bars[-1]["close"])
    last_date = bars[-1]["date"]
    warnings: list[dict] = []

    def warn(sev: str, code: str, msg: str) -> None:
        warnings.append({"severity": sev, "code": code, "message": msg})

    entry = float(entry) if entry else last_close
    if not atr:
        warn("high", "no_atr", "ATR unavailable — stop defaults to 8% below entry; check it manually.")
    stop_src = "user" if stop else (f"{settings.stop_atr_mult}×ATR" if atr else "8% fallback")
    stop = float(stop) if stop else (entry - settings.stop_atr_mult * atr if atr else entry * 0.92)
    if stop >= entry:
        raise ValueError("stop must be below entry")
    r = entry - stop
    target_src = "user" if target else f"{settings.target_r}R"
    target = float(target) if target else entry + settings.target_r * r

    support = st.get("nearest_support")
    # Overhead = real swing / 20d / 50d highs above entry (classic pivots R1/R2
    # are almost always within 1R, so warning on them is pure noise).
    overhead = [x for x in (st.get("swing_high"), st.get("high_20d"), st.get("high_50d"))
                if x and x > entry]
    resistance = min(overhead) if overhead else None
    zone_low = entry - 0.5 * atr if atr else entry * 0.99
    if support and support < entry:
        zone_low = max(zone_low, support)
    zone = [round(zone_low, 2), round(entry, 2)]

    if resistance and resistance < entry + r:
        warn("medium", "resistance_within_1r",
             f"Overhead resistance {resistance:.2f} is only {(resistance - entry) / r:.1f}R above entry "
             f"(target {target:.2f}) — price may stall there.")
    elif resistance and resistance < target:
        warn("low", "resistance_below_target",
             f"Overhead resistance {resistance:.2f} ({(resistance - entry) / r:.1f}R) sits below the "
             f"{target:.2f} target.")
    if support and atr and stop > support and (stop - support) < 0.25 * atr:
        warn("low", "stop_above_support",
             f"Stop {stop:.2f} sits just above support {support:.2f}; a stop just below "
             f"{support:.2f} is less likely to be hit by noise (wider R → fewer shares).")

    # Portfolio context
    if book is None or open_positions is None:
        from argos.positions.marking import mark_portfolio
        from argos.positions.service import list_positions
        m = mark_portfolio(settings, list_positions(), persist=False)
        book = book or m["books"]["real"]
        open_positions = open_positions if open_positions is not None else m["positions"]
    eq = float(book.get("sizing_equity") or settings.equity)
    remaining_heat = float(book.get("remaining_risk_budget", settings.max_open_risk_pct * eq))
    cash = float(book.get("cash_estimate", eq))

    sector = None
    try:
        from argos.positions.sectors import sector_of
        sector = sector_of(ticker)
    except Exception:  # noqa: BLE001
        pass
    sector_room = None
    if sector and sector != "Unknown":
        used = (book.get("sector_exposure_pct") or {}).get(sector, 0.0) * eq
        sector_room = settings.max_sector_pct * eq - used

    sz = size_shares(eq, settings.risk_pct, entry, stop, remaining_heat, cash, sector_room)
    if sz["shares"] == 0:
        why = {"heat_cap": "the open-risk cap is used up", "risk": "1R is wider than this trade's risk budget",
               "cash": "not enough cash", "sector": f"the {sector} sector cap is reached"}.get(sz["binding"], sz["binding"])
        warn("high", "zero_shares", f"Plan sizes to 0 shares: {why}.")
    elif sz["binding"] != "risk":
        warn("medium", f"capped_by_{sz['binding']}",
             f"Size capped by {sz['binding'].replace('_', ' ')} (risk rule alone allows {sz['caps']['risk']} shares).")

    held = [p for p in (open_positions or []) if p.get("ticker") == ticker and p.get("kind") == "real"]
    if held:
        warn("medium", "already_held", f"Already holding {sum(p['qty'] for p in held):g} {ticker} (real book).")

    # Earnings inside the planned hold
    hold_bars = settings.time_stop_bars
    hold_end = add_sessions(last_date, hold_bars).isoformat()
    ed = next_earnings_date(ticker, as_of)
    earnings = None
    if ed:
        n = sessions_between(last_date, ed)
        inside = ed <= hold_end
        earnings = {"date": ed, "sessions_away": n, "inside_hold": inside}
        if inside:
            warn("high", "earnings_inside_hold",
                 f"Earnings on {ed} ({n} sessions away) fall inside the planned {hold_bars}-session hold — "
                 "gaps can jump the stop. Wait for the print, or halve the size.")

    regime = _regime()
    if regime and regime.get("label") == "risk-off":
        warn("medium", "regime_risk_off", "Market regime is risk-off — long setups fail more often in this state (context, not a forecast).")

    pid = hashlib.sha1(f"{ticker}|{as_of}|{entry:.4f}|{stop:.4f}".encode()).hexdigest()[:12]
    return {
        "plan_id": pid, "ticker": ticker, "as_of": as_of, "bar_date": last_date,
        "entry": round(entry, 4), "entry_zone": zone, "stop": round(stop, 4), "stop_source": stop_src,
        "target": round(target, 4), "target_source": target_src,
        "risk_per_share": round(r, 4), "r_multiple_target": round((target - entry) / r, 2),
        "r_to_resistance": round((resistance - entry) / r, 2) if resistance and resistance > entry else None,
        "stop_pct": round(r / entry, 4), "target_pct": round((target - entry) / entry, 4),
        "atr": atr, "atr_pct": vol.get("atr_pct"),
        "support": support, "resistance": resistance,
        "shares": sz["shares"], "risk_dollars": round(sz["risk_dollars"], 2),
        "notional": round(sz["notional"], 2), "sizing": sz,
        "account": {"equity": eq, "risk_pct": settings.risk_pct, "remaining_heat": round(remaining_heat, 2),
                    "heat_after_pct": (float(book.get("heat", 0.0)) + sz["risk_dollars"]) / eq if eq else None,
                    "heat_cap_pct": settings.max_open_risk_pct, "cash": round(cash, 2)},
        "sector": sector, "trail_atr_mult": settings.trail_atr_mult, "time_stop_bars": hold_bars,
        "hold_end": hold_end, "earnings": earnings, "regime": regime,
        "warnings": sorted(warnings, key=lambda x: {"high": 0, "medium": 1, "low": 2}[x["severity"]]),
        "edge_note": EDGE_NOTE.format(risk_pct=settings.risk_pct),
    }


__all__ = ["build_plan", "size_shares", "next_earnings_date"]
