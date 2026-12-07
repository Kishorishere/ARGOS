"""Mark positions to market and derive everything a swing trader checks.

Per open position:
  mark / mark_asof / stale      last bar close (live partial bar allowed),
                                stale = older than the last completed session
  unrealized $ and R            R from initial_stop (never the trailed stop)
  dist_to_stop in R and ATR     how much room is left
  trail                         Chandelier: highest close since entry − k·ATR,
                                active once +1 ATR in profit; the working stop
                                only ever RATCHETS UP (persisted on refresh)
  bars_held / time_stop_due     NY sessions since entry vs time_stop_bars
  stop/target touched today     daily-bar check (low ≤ stop / high ≥ target):
                                "level touched", NOT "order filled"
  gap_atr                       today's open vs prior close in ATRs
  splits                        yfinance splits after entry are applied once
                                (qty ×f, prices ÷f) and recorded

Portfolio (separately for real and paper books):
  sizing_equity = settings.equity + realized P&L since equity_asof
  heat          = Σ qty·max(entry − stop, 0)   (capital at risk vs entry; cap 6%)
  pnl_if_stops  = Σ qty·(stop − entry) − fees  (worst case if every stop hits)
  giveback      = Σ qty·max(mark − stop, 0)    (open profit+capital exposed)
  sector exposure % of sizing equity, remaining risk budget for new trades
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Optional

import pandas as pd

from argos.positions.models import Position, Settings

logger = logging.getLogger(__name__)

_SPLITS: dict[str, Any] = {}


def atr_from_bars(bars: list[dict], n: int = 14) -> Optional[float]:
    if len(bars) < n + 1:
        return None
    from argos.indicators.engine import _atr
    df = pd.DataFrame(bars)
    v = _atr(df["high"], df["low"], df["close"], n).iloc[-1]
    return float(v) if pd.notna(v) else None


def _splits_after(ticker: str, after: str) -> list[tuple[str, float]]:
    t = ticker.upper()
    if t not in _SPLITS:
        try:
            import yfinance as yf
            _SPLITS[t] = yf.Ticker(t).splits
        except Exception as e:  # noqa: BLE001
            logger.debug("splits lookup failed for %s: %s", t, e)
            _SPLITS[t] = None
    sp = _SPLITS[t]
    if sp is None or len(sp) == 0:
        return []
    out = []
    for ts, ratio in sp.items():
        d = ts.date().isoformat() if hasattr(ts, "date") else str(ts)[:10]
        if d > after and ratio and float(ratio) > 0 and float(ratio) != 1.0:
            out.append((d, float(ratio)))
    return sorted(out)


def _today() -> str:
    """Live as_of = the NY session (never the local Nepal date)."""
    from argos.market_calendar import live_as_of
    return live_as_of()


def mark_one(p: Position, bars: list[dict], settings: Settings) -> tuple[dict, dict]:
    """Return (marked_view, persist_updates) for one OPEN position."""
    from argos.market_calendar import last_completed_session, sessions_between

    upd: dict[str, Any] = {}
    view = p.model_dump()
    view.update({"error": None})

    # Splits since entry (apply once; yfinance bars are split-adjusted)
    pending = [(d, r) for d, r in _splits_after(p.ticker, p.entry_date) if d not in p.splits_applied]
    qty, entry, stop, init_stop, target = p.qty, p.entry_price, p.stop, p.initial_stop, p.target
    high_c = p.highest_close
    if pending:
        f = 1.0
        for d, r in pending:
            f *= r
            upd.setdefault("_splits", []).append(d)
        qty, entry, stop, init_stop = qty * f, entry / f, stop / f, init_stop / f
        target = target / f if target else None
        high_c = high_c / f if high_c else None
        upd.update({"qty": qty, "entry_price": entry, "stop": stop, "initial_stop": init_stop,
                    "target": target, "highest_close": high_c,
                    "split_factor_applied": p.split_factor_applied * f})

    if not bars:
        view.update({"mark": entry, "mark_asof": None, "stale": True,
                     "error": "no price data"})
        return view, upd

    last = bars[-1]
    mark = float(last["close"])
    mark_asof = last["date"]
    stale = mark_asof < last_completed_session().isoformat()
    atr = atr_from_bars(bars)

    since = [b for b in bars if b["date"] >= p.entry_date]
    hc = max([float(b["close"]) for b in since] + ([high_c] if high_c else []) + [entry])
    if high_c is None or hc > high_c + 1e-9:
        upd["highest_close"] = hc

    # Chandelier trail — ratchet only
    k = p.trail_atr_mult
    trail = None
    new_stop = stop
    if k and atr and hc >= entry + atr:
        trail = hc - k * atr
        if trail > stop + 1e-9:
            new_stop = round(trail, 4)
            upd["stop"] = new_stop
            upd["stop_history_append"] = {"at": mark_asof, "stop": new_stop, "from": round(stop, 4),
                                          "why": f"trail {k}×ATR from high close {hc:.2f}"}

    rps = max(entry - init_stop, 1e-9)
    prev_close = float(bars[-2]["close"]) if len(bars) >= 2 else None
    gap_atr = ((float(last["open"]) - prev_close) / atr) if (atr and prev_close) else None
    bars_held = sessions_between(p.entry_date, mark_asof)

    view.update({
        "qty": qty, "entry_price": entry, "initial_stop": init_stop, "target": target,
        "stop": new_stop, "stop_before_refresh": stop, "stop_raised": new_stop > stop + 1e-9,
        "trail_level": round(trail, 4) if trail else None,
        "mark": mark, "mark_asof": mark_asof, "stale": stale, "atr": atr,
        "highest_close": hc,
        "notional": qty * mark,
        "unrealized_pnl": (mark - entry) * qty - p.fees,
        "unrealized_r": (mark - entry) / rps,
        "dist_to_stop_r": (mark - new_stop) / rps,
        "dist_to_stop_atr": ((mark - new_stop) / atr) if atr else None,
        "dist_to_target_r": ((target - mark) / rps) if target else None,
        "bars_held": bars_held,
        "time_stop_due": bool(p.time_stop_bars and bars_held >= p.time_stop_bars),
        "stop_touched": float(last["low"]) <= new_stop,
        "target_touched": bool(target and float(last["high"]) >= target),
        "gap_atr": gap_atr,
        "below_stop": mark < new_stop,
    })
    return view, upd


def _book(views: list[dict], closed: list[Position], settings: Settings) -> dict:
    asof = settings.equity_asof
    realized = sum((c.realized_pnl() or 0.0) for c in closed
                   if asof is None or (c.exit_date or "") >= asof)
    eq = settings.equity + realized
    heat = sum(v["qty"] * max(v["entry_price"] - v["stop"], 0.0) for v in views)
    pnl_if_stops = sum(v["qty"] * (v["stop"] - v["entry_price"]) - (v.get("fees") or 0) for v in views)
    giveback = sum(v["qty"] * max(v.get("mark", v["entry_price"]) - v["stop"], 0.0) for v in views)
    notional = sum(v.get("notional") or v["qty"] * v["entry_price"] for v in views)
    unreal = sum(v.get("unrealized_pnl") or 0.0 for v in views)
    sectors: dict[str, float] = {}
    for v in views:
        s = v.get("sector") or "Unknown"
        sectors[s] = sectors.get(s, 0.0) + (v.get("notional") or 0.0)
    cap = settings.max_open_risk_pct * eq
    return {
        "sizing_equity": eq,
        "realized_pnl": realized,
        "unrealized_pnl": unreal,
        "n_open": len(views),
        "heat": heat, "heat_pct": heat / eq if eq else None,
        "heat_cap_pct": settings.max_open_risk_pct,
        "remaining_risk_budget": max(0.0, cap - heat),
        "pnl_if_all_stops_hit": pnl_if_stops,
        "giveback_if_all_stops_hit": giveback,
        "notional": notional, "exposure_pct": notional / eq if eq else None,
        "cash_estimate": eq - sum(v["qty"] * v["entry_price"] for v in views),
        "sector_exposure_pct": {k: v / eq for k, v in sorted(sectors.items(), key=lambda kv: -kv[1])} if eq else {},
        "sector_cap_pct": settings.max_sector_pct,
        "over_sector_cap": [k for k, v in sectors.items() if eq and v / eq > settings.max_sector_pct and k != "Unknown"],
        "over_heat_cap": heat > cap,
    }


def mark_portfolio(settings: Settings, positions: list[Position], as_of: Optional[str] = None,
                   persist: bool = False) -> dict:
    """Mark every open position (batched price load) and aggregate per book."""
    from argos.data.ohlcv_loader import load_many
    from argos.market_calendar import last_completed_session, session_date
    from argos.positions.service import apply_updates

    as_of = as_of or _today()
    live = as_of >= _today()
    open_ps = [p for p in positions if p.status == "open"]
    tickers = sorted({p.ticker for p in open_ps})
    windows = load_many(tickers, as_of, lookback_days=400, allow_today=live) if tickers else {}

    views, updates = [], {}
    for p in open_ps:
        w = windows.get(p.ticker) or {}
        try:
            v, u = mark_one(p, w.get("ohlcv") or [], settings)
            if w.get("error"):
                v["error"] = w["error"]
        except Exception as e:  # noqa: BLE001
            v, u = {**p.model_dump(), "error": f"mark failed: {e}"}, {}
        views.append(v)
        if u:
            splits = u.pop("_splits", [])
            if splits:
                u["splits_applied_extend"] = splits
            updates.setdefault(p.id, {}).update(u)
    if persist and updates:
        apply_updates(updates)

    closed = [p for p in positions if p.status == "closed"]
    books = {kind: _book([v for v in views if v["kind"] == kind],
                         [c for c in closed if c.kind == kind], settings)
             for kind in ("real", "paper")}
    total_eq = books["real"]["sizing_equity"] or 1.0
    for v in views:
        v["weight_pct"] = (v.get("notional") or 0.0) / (books[v["kind"]]["sizing_equity"] or total_eq)
    return {
        "as_of": as_of,
        "session_date": session_date().isoformat(),
        "last_completed_session": last_completed_session().isoformat(),
        "positions": views,
        "closed": [c.model_dump() | {"realized_pnl": c.realized_pnl(), "realized_r": c.realized_r()}
                   for c in closed],
        "books": books,
        "persisted_updates": len(updates) if persist else 0,
        "pending_updates": len(updates),
    }


__all__ = ["mark_portfolio", "mark_one", "atr_from_bars"]
