"""Bar-loop backtester with honest mechanics.

  * decision at CLOSE t (signal frame) → order fills at OPEN t+1
  * protective stop (if the rule sets `stop_atr`): stop = fill − k×ATR14(t);
    checked from the fill bar on: if a bar's LOW ≤ stop, exit at
    min(open, stop) — a gap through the stop fills at the open, not the stop
  * cost `cost_bps` per side (spread + slippage), charged on every fill
  * full-allocation sizing (exposure 0 or 100%) — the standard way these
    rules are published; sizing is a separate concern (see argos.plan)
  * daily NAV marked at the close → daily returns, √252 annualization
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd


def atr14(df: pd.DataFrame) -> pd.Series:
    h, l, c = df["High"], df["Low"], df["Close"]
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()


@dataclass
class BTResult:
    nav: pd.Series
    trades: list[dict] = field(default_factory=list)
    exposure: float = 0.0
    fills: int = 0


def run_backtest(df: pd.DataFrame, sig: pd.DataFrame, cost_bps: float = 5.0,
                 start: Optional[str] = None, end: Optional[str] = None) -> BTResult:
    """`df` must be the FULL history (indicators warm up before `start`);
    trading and NAV are restricted to [start, end]."""
    cost = cost_bps / 10_000
    idx = df.index
    o, h, l, c = (df[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    want = sig["want"].reindex(idx).fillna(0).to_numpy(int)
    stop_k = sig["stop_atr"].reindex(idx).to_numpy(float) if "stop_atr" in sig else np.full(len(idx), np.nan)
    atr = atr14(df).to_numpy(float)
    lo = 0 if start is None else int(idx.searchsorted(pd.Timestamp(start)))
    hi = len(idx) if end is None else int(idx.searchsorted(pd.Timestamp(end), side="right"))

    cash, shares = 1.0, 0.0
    stop = np.nan
    entry_px, entry_date = None, None
    nav = np.empty(hi - lo)
    trades: list[dict] = []
    days_in, fills = 0, 0
    blocked_until_flat = False   # after a stop-out, wait for the rule to go flat before re-entering

    for k, i in enumerate(range(lo, hi)):
        prev = i - 1
        # 1) act at today's OPEN on yesterday's close decision
        if prev >= lo - 1 and prev >= 0:
            w = want[prev]
            if w == 0:
                blocked_until_flat = False
            if w == 1 and shares == 0 and not blocked_until_flat and i > lo - 1:
                px = o[i] * (1 + cost)
                shares, cash = cash / px, 0.0
                entry_px, entry_date = o[i], idx[i]
                fills += 1
                k_atr = stop_k[prev]
                stop = (o[i] - k_atr * atr[prev]) if (not np.isnan(k_atr) and not np.isnan(atr[prev])) else np.nan
            elif w == 0 and shares > 0:
                px = o[i] * (1 - cost)
                cash, shares = shares * px, 0.0
                trades.append({"entry": entry_date.strftime("%Y-%m-%d"), "exit": idx[i].strftime("%Y-%m-%d"),
                               "ret": o[i] * (1 - cost) / (entry_px * (1 + cost)) - 1, "reason": "signal"})
                fills += 1
                stop = np.nan
        # 2) protective stop during the bar
        if shares > 0 and not np.isnan(stop) and l[i] <= stop:
            fill = min(o[i], stop) * (1 - cost)
            cash, shares = shares * fill, 0.0
            trades.append({"entry": entry_date.strftime("%Y-%m-%d"), "exit": idx[i].strftime("%Y-%m-%d"),
                           "ret": fill / (entry_px * (1 + cost)) - 1, "reason": "stop"})
            fills += 1
            stop = np.nan
            blocked_until_flat = True
        if shares > 0:
            days_in += 1
        nav[k] = cash + shares * c[i]

    if shares > 0:   # mark open trade at the end (no exit cost — still open)
        trades.append({"entry": entry_date.strftime("%Y-%m-%d"), "exit": None,
                       "ret": c[hi - 1] / (entry_px * (1 + cost)) - 1, "reason": "open"})
    s = pd.Series(nav, index=idx[lo:hi])
    return BTResult(nav=s, trades=trades, exposure=days_in / max(len(s), 1), fills=fills)


__all__ = ["run_backtest", "BTResult", "atr14"]
