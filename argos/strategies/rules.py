"""Simple, published rule strategies — parameters FIXED from the literature
(no tuning anywhere, so the out-of-sample test is honest).

Each rule maps a daily OHLC frame to a signal frame decided at the CLOSE of
day t (columns: `want` ∈ {0,1} desired exposure; optional `stop_atr` for a
protective stop distance in ATRs). The backtester fills at the next OPEN.

  buy_hold     always long (the null every rule must beat)
  faber_10m    Faber (2007): at each month-end, long if month-end close >
               10-month SMA of month-end closes, else cash; held for the month
  trend_50_200 long while SMA50 > SMA200 ("golden cross" regime)
  rsi2         Connors & Alvarez (2008): close > SMA200 and RSI(2) < 10 → buy;
               exit when close > SMA5; plus a 2×ATR protective stop
Each can be gated by the market regime (`argos.regime`): no NEW entries
while the regime is risk-off (existing positions follow their own exits).
"""
from __future__ import annotations

from typing import Callable, Optional

import numpy as np
import pandas as pd


def _rsi_wilder(close: pd.Series, n: int) -> pd.Series:
    d = close.diff()
    gain = d.clip(lower=0)
    loss = -d.clip(upper=0)
    ag = gain.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    al = loss.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    rs = ag / al.replace(0, np.nan)
    return (100 - 100 / (1 + rs)).where(al > 0, 100.0).where(ag.notna())


def buy_hold(df: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({"want": 1}, index=df.index)


def faber_10m(df: pd.DataFrame) -> pd.DataFrame:
    c = df["Close"]
    month_end = c.groupby(c.index.to_period("M")).tail(1)
    # The last bar of an UNFINISHED month is not a month-end decision point
    # (otherwise the rule flips mid-month on today's partial information).
    if len(month_end):
        from argos.market_calendar import next_session
        last = month_end.index[-1]
        if last == c.index[-1] and next_session(last.date()).month == last.month:
            month_end = month_end.iloc[:-1]
    sma10 = month_end.rolling(10).mean()
    decision = (month_end > sma10).astype(float).where(sma10.notna())
    # decision made at a month-end close applies from the next session on
    want = decision.reindex(c.index).ffill().fillna(0)
    return pd.DataFrame({"want": want.astype(int)}, index=df.index)


def trend_50_200(df: pd.DataFrame) -> pd.DataFrame:
    c = df["Close"]
    s50, s200 = c.rolling(50).mean(), c.rolling(200).mean()
    want = ((s50 > s200) & s200.notna()).astype(int)
    return pd.DataFrame({"want": want}, index=df.index)


def rsi2(df: pd.DataFrame, entry_below: float = 10.0, stop_atr: float = 2.0) -> pd.DataFrame:
    c = df["Close"]
    s200, s5 = c.rolling(200).mean(), c.rolling(5).mean()
    r2 = _rsi_wilder(c, 2)
    want = np.zeros(len(c), dtype=int)
    pos = 0
    for i in range(len(c)):
        if np.isnan(s200.iloc[i]) or np.isnan(r2.iloc[i]):
            pos = 0
        elif pos == 0 and c.iloc[i] > s200.iloc[i] and r2.iloc[i] < entry_below:
            pos = 1
        elif pos == 1 and c.iloc[i] > s5.iloc[i]:
            pos = 0
        want[i] = pos
    return pd.DataFrame({"want": want, "stop_atr": stop_atr}, index=df.index)


RULES: dict[str, Callable[[pd.DataFrame], pd.DataFrame]] = {
    "buy_hold": buy_hold,
    "faber_10m": faber_10m,
    "trend_50_200": trend_50_200,
    "rsi2": rsi2,
}


def gate_by_regime(sig: pd.DataFrame, regime_label: Optional[pd.Series]) -> pd.DataFrame:
    """Block NEW entries on risk-off days (label decided at the same close)."""
    if regime_label is None:
        return sig
    lab = regime_label.reindex(sig.index).ffill()
    out = sig.copy()
    want = out["want"].to_numpy().copy()
    risk_off = (lab == "risk-off").to_numpy()
    prev = 0
    for i in range(len(want)):
        if want[i] == 1 and prev == 0 and risk_off[i]:
            want[i] = 0
        prev = want[i]
    out["want"] = want
    return out


def today_signal(df: pd.DataFrame, rule: str) -> dict:
    """Latest decision of a rule on the last bar (for the Rules page)."""
    sig = RULES[rule](df)
    w = int(sig["want"].iloc[-1])
    prev = int(sig["want"].iloc[-2]) if len(sig) > 1 else 0
    state = {(0, 1): "entry", (1, 1): "hold", (1, 0): "exit", (0, 0): "flat"}[(prev, w)]
    return {"rule": rule, "date": df.index[-1].strftime("%Y-%m-%d"), "want": w, "state": state}


__all__ = ["RULES", "buy_hold", "faber_10m", "trend_50_200", "rsi2", "gate_by_regime", "today_signal"]
