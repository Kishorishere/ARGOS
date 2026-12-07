"""Historical-analog engine — "what happened the last K times this stock
looked like today?" No LLM, no model training, fully point-in-time.

Method
------
1. Daily features over the ticker's full history (yfinance, split/div
   adjusted): RSI(14) Wilder, distance from SMA20/50/200, 5d and 20d
   returns, 20d realized-vol percentile (vs trailing 252d), volume z(20),
   Bollinger %B(20, 2σ).
2. Standardize every feature with median / MAD computed ONLY on days before
   `as_of` (robust to fat tails, no look-ahead in the scaling).
3. Candidates = past days whose 20-day forward outcome was already known on
   `as_of` (candidate index ≤ as_of index − 20). Today's own recent bars can
   never be their own analogs.
4. Euclidean distance on standardized features → greedily take the nearest
   days, skipping any within ±DECLUSTER_BARS of an already-picked day (so
   one 2-week episode doesn't count as 10 "independent" analogs).
5. Report forward 1/5/20-day returns of the analogs (median, mean, share up,
   worst, best) next to the unconditional base rate over the same history —
   the analog only says something if it differs from the base rate.

Honest caveat (surfaced in the API payload): analog statistics describe
history; with K≈30 and overlapping regimes the uncertainty is large.
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta
from typing import Any, Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

HISTORY_YEARS = 20
HORIZONS = (1, 5, 20)
DECLUSTER_BARS = 5
FEATURES = ("rsi_14", "dist_sma20", "dist_sma50", "dist_sma200",
            "ret_5", "ret_20", "vol_pctile", "volume_z", "bb_pct_b")

_HIST_CACHE: dict[tuple[str, str], tuple[float, pd.DataFrame]] = {}
_HIST_TTL_S = 6 * 60 * 60


def _wilder(x: pd.Series, n: int) -> pd.Series:
    vals = x.to_numpy(dtype=float)
    out = np.full(len(vals), np.nan)
    if len(vals) > n:
        seed = vals[1:n + 1]
        if not np.isnan(seed).any():
            avg = seed.mean()
            out[n] = avg
            for i in range(n + 1, len(vals)):
                avg = (avg * (n - 1) + vals[i]) / n
                out[i] = avg
    return pd.Series(out, index=x.index)


def _history(ticker: str, as_of: str) -> pd.DataFrame:
    """Daily OHLCV up to and including as_of (cached per ticker+as_of)."""
    key = (ticker.upper(), as_of)
    hit = _HIST_CACHE.get(key)
    if hit and time.time() - hit[0] < _HIST_TTL_S:
        return hit[1]
    import yfinance as yf
    end = datetime.strptime(as_of, "%Y-%m-%d") + timedelta(days=1)
    start = end - timedelta(days=365 * HISTORY_YEARS)
    df = yf.download(ticker.upper(), start=start.strftime("%Y-%m-%d"),
                     end=end.strftime("%Y-%m-%d"), progress=False, auto_adjust=True)
    if df is None or df.empty:
        raise ValueError(f"no price history for {ticker}")
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna()
    df = df[df.index <= pd.Timestamp(as_of)]
    _HIST_CACHE[key] = (time.time(), df)
    return df


def compute_features(df: pd.DataFrame) -> pd.DataFrame:
    c, v = df["close"], df["volume"].astype(float)
    d = c.diff()
    ag, al = _wilder(d.clip(lower=0), 14), _wilder(-d.clip(upper=0), 14)
    rs = ag / al.replace(0, np.nan)
    rsi = (100 - 100 / (1 + rs)).where(al > 0, 100.0).where(ag.notna())
    f = pd.DataFrame(index=df.index)
    f["rsi_14"] = rsi
    for n in (20, 50, 200):
        f[f"dist_sma{n}"] = c / c.rolling(n).mean() - 1
    f["ret_5"] = c.pct_change(5)
    f["ret_20"] = c.pct_change(20)
    rv = np.log(c).diff().rolling(20).std() * np.sqrt(252)
    f["vol_pctile"] = rv.rolling(252, min_periods=120).rank(pct=True)
    f["volume_z"] = (v - v.rolling(20).mean()) / v.rolling(20).std().replace(0, np.nan)
    m, s = c.rolling(20).mean(), c.rolling(20).std(ddof=0)
    f["bb_pct_b"] = (c - (m - 2 * s)) / (4 * s).replace(0, np.nan)
    for h in HORIZONS:
        f[f"fwd_{h}"] = c.shift(-h) / c - 1
    return f


def _stats(x: pd.Series) -> dict[str, Any]:
    x = x.dropna()
    if x.empty:
        return {"n": 0, "median": None, "mean": None, "p_up": None, "worst": None, "best": None}
    return {"n": int(len(x)), "median": float(x.median()), "mean": float(x.mean()),
            "p_up": float((x > 0).mean()), "worst": float(x.min()), "best": float(x.max())}


def analogs_at(feats: pd.DataFrame, q_idx: int, k: int = 30):
    """Core search on a precomputed feature frame (features are causal, so
    one frame serves every as_of). Returns (query, candidates, distances,
    picked_timestamps). Raises ValueError when history is insufficient."""
    query = feats.iloc[q_idx][list(FEATURES)]
    if query.isna().any():
        missing = [c for c in FEATURES if pd.isna(query[c])]
        raise ValueError(f"today's features incomplete: {missing}")

    # Candidates: full features AND 20d outcome realised by as_of.
    max_h = max(HORIZONS)
    cand = feats.iloc[: max(0, q_idx - max_h + 1)].dropna(subset=list(FEATURES))
    if len(cand) < k * 3:
        raise ValueError(f"too few complete historical days ({len(cand)})")

    # Robust scaling on pre-as_of data only.
    hist_x = cand[list(FEATURES)]
    med = hist_x.median()
    mad = (hist_x - med).abs().median().replace(0, np.nan) * 1.4826
    z = (hist_x - med) / mad
    zq = (query - med) / mad
    dist = np.sqrt(((z - zq) ** 2).sum(axis=1))
    order = dist.sort_values().index

    pos = {ts: i for i, ts in enumerate(feats.index)}
    picked: list[pd.Timestamp] = []
    taken: list[int] = []
    for ts in order:
        i = pos[ts]
        if any(abs(i - j) <= DECLUSTER_BARS for j in taken):
            continue
        picked.append(ts)
        taken.append(i)
        if len(picked) >= k:
            break
    return query, cand, dist, picked


def find_analogs(ticker: str, as_of: Optional[str] = None, k: int = 30,
                 history: Optional[pd.DataFrame] = None) -> dict[str, Any]:
    """Return the analog payload (see module docstring). `history` lets
    callers/tests inject a price frame instead of downloading."""
    from argos.market_calendar import live_as_of
    as_of = as_of or live_as_of()
    df = history if history is not None else _history(ticker, as_of)
    df = df[df.index <= pd.Timestamp(as_of)]
    if len(df) < 300:
        raise ValueError(f"need ≥300 bars of history for analogs, have {len(df)}")
    feats = compute_features(df)
    q_idx = len(feats) - 1
    query, cand, dist, picked = analogs_at(feats, q_idx, k)
    an = feats.loc[picked]
    horizons = {str(h): _stats(an[f"fwd_{h}"]) for h in HORIZONS}
    base = {str(h): _stats(cand[f"fwd_{h}"]) for h in HORIZONS}
    matches = [{
        "date": ts.strftime("%Y-%m-%d"),
        "distance": round(float(dist[ts]), 3),
        **{f"fwd_{h}": (None if pd.isna(an.at[ts, f"fwd_{h}"]) else round(float(an.at[ts, f"fwd_{h}"]), 4))
           for h in HORIZONS},
    } for ts in picked]

    h5, b5 = horizons["5"], base["5"]
    headline = None
    if h5["n"]:
        headline = (f"Last {h5['n']} similar setups: 5-day median {h5['median'] * 100:+.1f}%, "
                    f"up {h5['p_up'] * 100:.0f}% of the time vs {b5['p_up'] * 100:.0f}% base rate, "
                    f"worst {h5['worst'] * 100:+.1f}%.")
    return {
        "ticker": ticker.upper(),
        "as_of": df.index[-1].strftime("%Y-%m-%d"),
        "k": len(picked),
        "n_history": int(len(cand)),
        "history_start": cand.index[0].strftime("%Y-%m-%d"),
        "features": {c: round(float(query[c]), 4) for c in FEATURES},
        "horizons": horizons,
        "base_rate": {h: base[h]["p_up"] for h in base},
        "base": base,
        "matches": matches,
        "headline": headline,
        "method": "kNN on median/MAD-scaled daily features; declustered ±5 bars; "
                  "candidates restricted to outcomes known at as_of",
        "caveat": "Describes history, not a forecast. K≈30 overlapping episodes → wide uncertainty.",
    }


def prompt_line(a: dict | None) -> str:
    """One compact evidence line for the committee prompts."""
    if not a or not a.get("horizons"):
        return ""
    h, b = a["horizons"], a.get("base_rate") or {}
    def s(x):
        return "n/a" if x is None else f"{x * 100:+.1f}%"
    def p(x):
        return "n/a" if x is None else f"{x * 100:.0f}%"
    return (f"Historical analogs (k={a.get('k')} nearest past setups for this ticker, "
            f"since {a.get('history_start')}): "
            f"1d median {s(h['1']['median'])} (up {p(h['1']['p_up'])} vs base {p(b.get('1'))}); "
            f"5d median {s(h['5']['median'])} (up {p(h['5']['p_up'])} vs base {p(b.get('5'))}, worst {s(h['5']['worst'])}); "
            f"20d median {s(h['20']['median'])} (up {p(h['20']['p_up'])} vs base {p(b.get('20'))}). "
            f"Treat as weak prior: describes history, not a forecast.")


__all__ = ["find_analogs", "compute_features", "prompt_line", "FEATURES", "HORIZONS"]
