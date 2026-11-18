"""Market regime — SPY/QQQ trend, VIX, sector breadth and relative strength.

CONTEXT, not a forecast: the label summarizes the tape so a swing trader
doesn't buy breakouts into a falling market. Whether it actually helps is
measured in M5 (`regime` as a filter on rule backtests), not assumed.

Inputs (all shown in the payload, not just the label):
  SPY, QQQ  close vs SMA50 / SMA200, 20d return
  ^VIX      level and 1-year percentile (rank of today vs trailing 252 closes)
  breadth   # of the 11 Select Sector SPDRs above their SMA50
  sectors   relative strength vs SPY over 20d and 60d, ranked

Classifier (documented thresholds):
  risk-off  SPY < SMA200, or VIX pct > 0.85, or breadth ≤ 3
  risk-on   SPY > SMA200 and SPY > SMA50 and VIX pct < 0.60 and breadth ≥ 7
  neutral   otherwise

`regime_series()` applies the SAME rules day by day on full history, using
only data up to each day (rolling windows), so backtests can filter on it
without look-ahead.
"""
from __future__ import annotations

import time
from datetime import datetime
from typing import Any, Optional

import numpy as np
import pandas as pd

SECTOR_ETFS = ("XLK", "XLF", "XLE", "XLV", "XLY", "XLP", "XLI", "XLU", "XLB", "XLRE", "XLC")
INDEXES = ("SPY", "QQQ")
VIX = "^VIX"
ALL = INDEXES + (VIX,) + SECTOR_ETFS

VIX_RISK_OFF_PCT = 0.85
VIX_RISK_ON_PCT = 0.60
BREADTH_ON, BREADTH_OFF = 7, 3

_CACHE: dict[str, tuple[float, dict]] = {}
CACHE_TTL_S = 30 * 60


def _closes(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    cols = {t: f["Close"] for t, f in frames.items() if f is not None and not f.empty and "Close" in f}
    return pd.DataFrame(cols).sort_index()


def regime_series(closes: pd.DataFrame) -> pd.DataFrame:
    """Per-date regime features + label from a wide close-price frame
    (columns = tickers). Rolling, causal; sectors missing early (XLRE <2015,
    XLC <2018) simply don't count toward breadth."""
    # Align to SPY's trading days (VIX/ETFs can carry a bar SPY doesn't yet
    # have — e.g. a live partial bar — which would leave NaN SPY rows).
    closes = closes[closes["SPY"].notna()].ffill(limit=3)
    spy = closes["SPY"]
    out = pd.DataFrame(index=closes.index)
    out["spy"] = spy
    out["spy_sma50"] = spy.rolling(50).mean()
    out["spy_sma200"] = spy.rolling(200).mean()
    if VIX in closes:
        vix = closes[VIX]
        out["vix"] = vix
        out["vix_pct"] = vix.rolling(252, min_periods=120).rank(pct=True)
    else:
        out["vix"] = np.nan
        out["vix_pct"] = np.nan
    secs = [s for s in SECTOR_ETFS if s in closes]
    above = pd.DataFrame({s: closes[s] > closes[s].rolling(50).mean() for s in secs})
    valid = pd.DataFrame({s: closes[s].rolling(50).mean().notna() for s in secs})
    out["breadth"] = above.where(valid).sum(axis=1)
    out["breadth_n"] = valid.sum(axis=1)

    off = (spy < out["spy_sma200"]) | (out["vix_pct"] > VIX_RISK_OFF_PCT) | (out["breadth"] <= BREADTH_OFF)
    on = ((spy > out["spy_sma200"]) & (spy > out["spy_sma50"]) &
          (out["vix_pct"].fillna(0.5) < VIX_RISK_ON_PCT) & (out["breadth"] >= BREADTH_ON))
    label = np.where(off, "risk-off", np.where(on, "risk-on", "neutral"))
    out["label"] = pd.Series(label, index=out.index).where(out["spy_sma200"].notna())
    return out


def _sector_rs(closes: pd.DataFrame) -> list[dict]:
    spy = closes["SPY"]
    rows = []
    for s in SECTOR_ETFS:
        if s not in closes or closes[s].dropna().shape[0] < 61:
            continue
        c = closes[s].dropna()
        r20 = c.iloc[-1] / c.iloc[-21] - 1
        r60 = c.iloc[-1] / c.iloc[-61] - 1
        s20 = spy.loc[c.index].iloc[-1] / spy.loc[c.index].iloc[-21] - 1
        s60 = spy.loc[c.index].iloc[-1] / spy.loc[c.index].iloc[-61] - 1
        rows.append({"etf": s, "ret_20d": float(r20), "ret_60d": float(r60),
                     "rs_20d": float(r20 - s20), "rs_60d": float(r60 - s60),
                     "above_sma50": bool(c.iloc[-1] > c.rolling(50).mean().iloc[-1])})
    for r in rows:
        r["score"] = 0.5 * r["rs_20d"] + 0.5 * r["rs_60d"]
    rows.sort(key=lambda r: -r["score"])
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    return rows


def _reasons(row: pd.Series) -> list[str]:
    rs = []
    if row["spy"] < row["spy_sma200"]:
        rs.append("SPY below its 200-day average")
    elif row["spy"] < row["spy_sma50"]:
        rs.append("SPY above 200-day but below 50-day average")
    else:
        rs.append("SPY above its 50- and 200-day averages")
    if pd.notna(row["vix_pct"]):
        rs.append(f"VIX {row['vix']:.1f} at the {row['vix_pct']:.0%} percentile of the last year")
    rs.append(f"{int(row['breadth'])}/{int(row['breadth_n'])} sector ETFs above their 50-day average")
    return rs


def current_regime(as_of: Optional[str] = None, force: bool = False) -> dict[str, Any]:
    """Regime payload for the header strip / brief / plan card (30-min cache)."""
    from argos.data.ohlcv_loader import load_many
    as_of = as_of or datetime.now().strftime("%Y-%m-%d")
    hit = _CACHE.get(as_of)
    if hit and not force and time.time() - hit[0] < CACHE_TTL_S:
        return hit[1]
    live = as_of >= datetime.now().strftime("%Y-%m-%d")
    wins = load_many(list(ALL), as_of, lookback_days=500, allow_today=live)
    frames = {}
    for t, w in wins.items():
        if w.get("ohlcv"):
            df = pd.DataFrame(w["ohlcv"]).set_index("date")
            df.index = pd.to_datetime(df.index)
            frames[t] = df.rename(columns={"close": "Close"})
    closes = _closes(frames)
    if "SPY" not in closes:
        return {"ok": False, "error": "SPY prices unavailable", "as_of": as_of}
    closes = closes[closes["SPY"].notna()].ffill(limit=3)
    ser = regime_series(closes)
    row = ser.dropna(subset=["spy_sma200"]).iloc[-1]
    prev = ser["label"].dropna()
    changed_on = None
    if len(prev) > 1:
        cur = prev.iloc[-1]
        diff = prev[prev != cur]
        changed_on = (prev.index[prev.index > diff.index[-1]][0].strftime("%Y-%m-%d")
                      if len(diff) else None)
    qqq = closes.get("QQQ")
    out = {
        "ok": True, "as_of": as_of, "bar_date": ser.index[-1].strftime("%Y-%m-%d"),
        "label": row["label"], "since": changed_on, "reasons": _reasons(row),
        "spy": {"close": float(row["spy"]), "sma50": float(row["spy_sma50"]), "sma200": float(row["spy_sma200"]),
                "ret_20d": float(closes["SPY"].iloc[-1] / closes["SPY"].iloc[-21] - 1)},
        "qqq": ({"close": float(qqq.iloc[-1]), "sma50": float(qqq.rolling(50).mean().iloc[-1]),
                 "sma200": float(qqq.rolling(200).mean().iloc[-1]),
                 "ret_20d": float(qqq.iloc[-1] / qqq.iloc[-21] - 1)} if qqq is not None else None),
        "vix": {"level": None if pd.isna(row["vix"]) else float(row["vix"]),
                "pct_1y": None if pd.isna(row["vix_pct"]) else float(row["vix_pct"])},
        "breadth": {"above_sma50": int(row["breadth"]), "of": int(row["breadth_n"])},
        "sectors": _sector_rs(closes),
        "thresholds": {"vix_risk_off_pct": VIX_RISK_OFF_PCT, "vix_risk_on_pct": VIX_RISK_ON_PCT,
                       "breadth_on": BREADTH_ON, "breadth_off": BREADTH_OFF},
        "note": "Context, not a forecast. Its value as a trade filter is tested in reports/rules.",
    }
    _CACHE[as_of] = (time.time(), out)
    return out


__all__ = ["current_regime", "regime_series", "SECTOR_ETFS", "ALL"]
