"""Evidence card of measured base rates: "the last N times this happened" (zero LLM tokens).

For a stock and a decision date, every named condition that is true today
(RSI oversold, above the 200-day average, earnings due this week, ...) is
listed with what followed it in the past, on this stock and on all stocks,
next to the plain base rate. Only weeks whose outcome was already known on
the decision date are counted, so the card is causal in a backtest.

Why: the debaters used to receive a dump of indicator values and argue from
them. Measured on 13,901 stock-weeks the technical verdict built from those
values had no relation to the next week (rank correlation -0.016). A debater
who sees "above the 200-day average: rose 55% of the time; any week: 56%"
cannot present that condition as a reason to buy.

The history is the research panel, a batch job like the move-size table:
    python scripts/diagnostics/signal_panel_build.py --prices --events --panel
A stock or date outside the panel has no card (callers fall back).
"""
from __future__ import annotations

import hashlib
import math
import os
import pickle
from functools import lru_cache
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

DEFAULT_PANEL = Path(__file__).resolve().parents[2] / "data" / "cache" / "signal_panel" / "panel.pkl"
LAG_DAYS = {"1w": 8, "1m": 32}          # calendar days until a row's forward return is known
MAX_AGE_DAYS = 6                        # the panel is weekly: use the row of the decision's week
MIN_CASES = 5                           # below this a rate is not shown at all
MARKET_SETUPS = ("VIX above 30", "VIX below 14", "SPY below its 200-day average", "SPY down 5%+ in the last week")
BASE = "every week (base rate)"
MIN_LEAN_PTS = 5.0      # CARD_LEAN=band: smallest lean that counts; fixed on 2026-12-11 before any band arm was run
OVERLAP = {"1w": 1, "1m": 4}   # one-month outcomes of weekly rows overlap about four weeks: variance x4


def add_event_columns(P: pd.DataFrame) -> pd.DataFrame:
    P["sur_clip"] = P["last_surprise"].clip(-100, 100)
    recent = P["bars_since_earn"].between(0, 5)
    P["ear_recent"] = P["last_ear"].where(recent)
    P["sur_recent"] = P["sur_clip"].where(recent)
    return P


def setups(P: pd.DataFrame) -> dict[str, np.ndarray]:
    """Named conditions, one boolean per panel row. Fixed before any outcome was looked at."""
    up_day, dn_day = P.r1 > 0, P.r1 < 0
    mom_rank = P.groupby("date")["mom_12_1"].rank(pct=True)
    S = {
        "RSI(14) below 30 (oversold)": P.rsi14 < 30,
        "RSI(14) above 70 (overbought)": P.rsi14 > 70,
        "RSI(2) below 10": P.rsi2 < 10,
        "RSI(2) above 90": P.rsi2 > 90,
        "Close below lower Bollinger band": P.bb_pctb < 0,
        "Close above upper Bollinger band": P.bb_pctb > 1,
        "2 sd below 20-day mean": P.z20 <= -2,
        "2 sd above 20-day mean": P.z20 >= 2,
        "Oversold in an uptrend (RSI<35, above 200d)": (P.rsi14 < 35) & (P.d_sma200 > 0),
        "Overbought in a downtrend (RSI>65, below 200d)": (P.rsi14 > 65) & (P.d_sma200 < 0),
        "Down 10%+ in the last week": P.r5 <= -10,
        "Up 10%+ in the last week": P.r5 >= 10,
        "Down 20%+ in the last month": P.r21 <= -20,
        "Up 20%+ in the last month": P.r21 >= 20,
        "Above 200-day average": P.d_sma200 > 0,
        "Below 200-day average": P.d_sma200 < 0,
        "Golden-cross state (50d above 200d)": P.gc > 0,
        "Death-cross state (50d below 200d)": P.gc < 0,
        "New 20-day high today": P.hi20 == 1,
        "New 20-day low today": P.lo20 == 1,
        "Within 2% of 52-week high": P.d_52wh >= -2,
        "30%+ below 52-week high": P.d_52wh <= -30,
        "MACD histogram positive": P.macd_hist > 0,
        "Stochastic above 80": P.stoch_k > 80,
        "Stochastic below 20": P.stoch_k < 20,
        "Volume spike (z>2) on an up day": (P.vol_z20 > 2) & up_day,
        "Volume spike (z>2) on a down day": (P.vol_z20 > 2) & dn_day,
        "Volatility in its lowest 10% of the year": P.rv_pct252 <= 0.10,
        "Volatility in its highest 10% of the year": P.rv_pct252 >= 0.90,
        "Top 12-1 momentum fifth of the universe": mom_rank >= 0.8,
        "Bottom 12-1 momentum fifth of the universe": mom_rank <= 0.2,
        "Earnings due within 5 sessions": P.bars_to_earn <= 5,
        "Earnings reaction +5% or more, last 5 sessions": P.ear_recent >= 5,
        "Earnings reaction -5% or worse, last 5 sessions": P.ear_recent <= -5,
        "Positive EPS surprise, last 5 sessions": P.sur_recent > 0,
        "Negative EPS surprise, last 5 sessions": P.sur_recent < 0,
        "Net analyst upgrade, last 5 sessions": P.grade_net5 > 0,
        "Net analyst downgrade, last 5 sessions": P.grade_net5 < 0,
        "Price targets raised 5%+ on average, last 21 sessions": P.pt_rev21 >= 5,
        "Price targets cut 5%+ on average, last 21 sessions": P.pt_rev21 <= -5,
        "VIX above 30": P.vix > 30, "VIX below 14": P.vix < 14, "SPY below its 200-day average": P.spy_d_sma200 < 0,
        "SPY down 5%+ in the last week": P.spy_r5 <= -5,
    }
    return {k: v.fillna(False).to_numpy(bool) for k, v in S.items()}


def _bands(horizon: str) -> tuple[float, float]:
    from argos.eval.desk_metric import bands, load_profile
    b = bands(load_profile("default_swing"))[horizon]
    return b.hold_band_pct, b.critical_pct


def _today(P: pd.DataFrame, ticker: str, as_of: str) -> Optional[int]:
    """Position of the stock's panel row for the decision's week."""
    d = np.datetime64(pd.Timestamp(as_of))
    dates = P["date"].to_numpy()
    week = np.flatnonzero((P["ticker"] == ticker.upper()).to_numpy() & (dates <= d) & (dates >= d - np.timedelta64(MAX_AGE_DAYS, "D")))
    return int(week[np.argmax(dates[week])]) if len(week) else None


def card_rows(P: pd.DataFrame, S: dict[str, np.ndarray], ticker: str, as_of: str, horizon: str = "1w") -> Optional[list[dict]]:
    """One row for the base rate and one per condition true today, each for the stock and for all stocks."""
    today = _today(P, ticker, as_of)
    if today is None:
        return None
    d = np.datetime64(pd.Timestamp(as_of))
    dates, own = P["date"].to_numpy(), (P["ticker"] == ticker.upper()).to_numpy()
    y = P[f"fwd_{horizon}"].to_numpy(dtype=float)
    known = (dates <= d - np.timedelta64(LAG_DAYS[horizon], "D")) & np.isfinite(y)
    b, c = _bands(horizon)
    week = pd.factorize(P["date"])[0]
    rows: list[dict] = []

    def add(condition: str, where: str, m: np.ndarray) -> None:
        r = y[m]
        ok = len(r) >= MIN_CASES
        x = (r >= b).astype(float) - (r <= -b).astype(float)      # +1 past the band up, -1 past it down
        rows.append({"id": f"E{len(rows) + 1}", "condition": condition, "where": where, "n": int(len(r)),
                     "up": float((r > 0).mean()) if ok else None, "mean": float(r.mean()) if ok else None,
                     "rose_past_band": float((r >= b).mean()) if ok else None,
                     "fell_past_band": float((r <= -b).mean()) if ok else None,
                     "big": float((np.abs(r) >= c).mean()) if ok else None,
                     "band_var": _clustered_var(x, week[m]) * OVERLAP[horizon] if ok else None})

    for name, mask in [(BASE, np.ones(len(P), dtype=bool))] + [(k, m) for k, m in S.items() if m[today]]:
        add(name, ticker.upper(), known & own & mask)
        add(name, "all stocks", known & mask)
    return rows


def _clustered_var(x: np.ndarray, week: np.ndarray) -> float:
    """Variance of the mean of x with weeks as clusters: stocks move together within a week."""
    s = np.bincount(week, weights=x - x.mean())
    return float((s ** 2).sum() / len(x) ** 2)


def band_lean(r: dict, base: dict) -> Optional[dict]:
    """A line's lean in points: its share of weeks past the band up minus past it down, less the same
    on the base-rate line of its place, with a 95% margin. The margin adds both variances, which is
    conservative because the line's weeks are among the base's. It counts only beyond its margin and
    at least MIN_LEAN_PTS (BRAIN_V3_INVESTIGATION.md 4.0b, fixes 1 and 2)."""
    if r.get("band_var") is None or base.get("band_var") is None:
        return None
    lean = 100 * ((r["rose_past_band"] - r["fell_past_band"]) - (base["rose_past_band"] - base["fell_past_band"]))
    margin = 196 * math.sqrt(r["band_var"] + base["band_var"])
    verdict = "within noise" if abs(lean) <= margin else "too small" if abs(lean) < MIN_LEAN_PTS else "counts"
    return {"lean_pts": lean, "margin_pts": margin, "verdict": verdict}


def cited_support(ids: list[str], side: str, card: Optional[dict], move_size: Optional[dict], text: str,
                  lean: str = "rose") -> dict:
    """Which cited ids exist in the prompt, and how far each scorable line leans toward the side's
    position: a condition line against the base-rate line of the same place, in points of the share
    of weeks that rose; M1 as P(rise past the band) minus P(fall past it). Checkable after the fact.
    lean="band": condition lines lean on the bands with a margin (band_lean); M1 is the starting
    point and is not scored; `counting` lists the lines that count toward the side."""
    sign = 1 if side == "bull" else -1
    clean = [str(i).strip().strip("[]").strip().upper() for i in ids or []]
    valid = [i for i in clean if f"{i} |" in text or f"[{i}]" in text]
    rows = {r["id"]: r for r in (card or {}).get("rows", [])}
    base = {r["where"]: r for r in rows.values() if r["condition"] == BASE}
    scored = []
    for i in valid:
        r = rows.get(i)
        if lean == "band":
            bl = band_lean(r, base.get(r["where"]) or {}) if r is not None and r["condition"] != BASE else None
            if bl is not None:
                scored.append({"id": i, "lean_pts": round(sign * bl["lean_pts"], 1), "margin_pts": round(bl["margin_pts"], 1),
                               "n": r["n"], "verdict": bl["verdict"]})
            continue
        if r is not None and r["condition"] != BASE and r.get("up") is not None and (base.get(r["where"]) or {}).get("up") is not None:
            scored.append({"id": i, "lean_pts": round(sign * 100 * (r["up"] - base[r["where"]]["up"]), 1), "n": r["n"]})
        elif i == "M1" and move_size:
            scored.append({"id": i, "lean_pts": round(sign * 100 * (move_size["p_up"] - move_size["p_dn"]), 1), "n": None})
    leans = [s["lean_pts"] for s in scored]
    out = {"cited": clean, "valid": valid, "unknown": [i for i in clean if i not in valid], "scored": scored,
           "mean_lean_pts": round(sum(leans) / len(leans), 1) if leans else None, "unsupported": not valid}
    if lean == "band":
        out.update(lean="band", counting=[s["id"] for s in scored if s["verdict"] == "counts" and s["lean_pts"] > 0])
    return out


def render(rows: list[dict], ticker: str, horizon: str = "1w", lean: str = "rose") -> str:
    b, c = _bands(horizon)
    span = {"1w": "week", "1m": "month"}[horizon]
    head = (f"What followed each condition that is true for {ticker.upper()} today, over the next {span}, in the past "
            f"(outcomes known by today only). A move counts when it passes +/-{b:g}%; a big move passes +/-{c:g}%.")
    if lean == "band":
        return _render_band(rows, head, b)
    out = [head,
           f"id | condition true today | where | times seen | rose | mean move | rose past +{b:g}% | fell past -{b:g}% | big move"]
    for r in rows:
        stats = (f"{r['up']:.0%} | {r['mean']:+.1f}% | {r['rose_past_band']:.0%} | {r['fell_past_band']:.0%} | {r['big']:.0%}"
                 if r["up"] is not None else "too few to say | | | |")
        out.append(f"{r['id']} | {r['condition']} | {r['where']} | {r['n']:,} | {stats}")
    out.append("How to read it: a condition is evidence only where its line differs from the base rate line above it "
               "by several points on a few hundred cases or more. A line on fewer than 30 cases is noise.")
    return "\n".join(out)


@lru_cache(maxsize=1)
def _panel() -> Optional[tuple[pd.DataFrame, dict, str]]:
    path = Path(os.environ.get("BASE_RATE_PANEL") or DEFAULT_PANEL)
    if not path.exists():
        return None
    raw = path.read_bytes()
    P = add_event_columns(pickle.loads(raw)).reset_index(drop=True)   # local cache written by signal_panel_build.py on this machine
    return P, setups(P), f"{path.name}:{hashlib.sha256(raw).hexdigest()[:12]}"


# ── Slow evidence: shown on 1-month and longer decisions only (change 4.7) ─────────

# Past-only own-history valuation over all stocks (reports/signal_census/valuation.md): next 3 months,
# cheapest fifth minus dearest fifth of earnings yield ranked against the stock's own earlier weeks.
VALUATION_RECORD = (("2010-01-01", "2019-12-31", 2.143), ("2020-01-01", "2026-12-31", 2.134))
VALUATION_POOLED = (2.259, 0.484, 3.947)     # 2010-2026, 95% CI with dates resampled in blocks
OUTCOME_DAYS = 92                         # a window's last 3-month outcome is known this long after it ends
MIN_OWN_WEEKS = 104


def earnings_yield(g: pd.DataFrame, e: pd.DataFrame) -> np.ndarray:
    """Trailing-twelve-month street EPS known at each row's close, over the close, in percent."""
    e = e[~e.index.duplicated(keep="first")].sort_index()
    e = e[e["Reported EPS"].notna()]
    if not len(e):
        return np.full(len(g), np.nan)
    when = pd.DatetimeIndex(e.index.tz_convert("America/New_York").tz_localize(None).normalize()) + pd.Timedelta(days=1)   # usable from the next session
    ttm = pd.Series(e["Reported EPS"].to_numpy(), index=when).rolling(4).sum()
    pos = np.clip(ttm.index.searchsorted(g["date"].to_numpy(), side="right") - 1, 0, None)
    ok = (ttm.index[0] <= g["date"]).to_numpy()
    return np.where(ok, ttm.to_numpy()[pos] / g["close"].to_numpy() * 100, np.nan)


def own_valuation(g: pd.DataFrame, e: pd.DataFrame, as_of: str) -> Optional[dict]:
    """Earnings yield of the decision's week ranked against this stock's own earlier weeks only."""
    g = g.sort_values("date").reset_index(drop=True)
    i = _today(g, str(g["ticker"].iloc[0]), as_of) if len(g) else None
    if i is None:
        return None
    ey = pd.Series(earnings_yield(g, e)[: i + 1])
    pct = ey.expanding(min_periods=MIN_OWN_WEEKS).rank(pct=True).iloc[-1]
    if not np.isfinite(pct):
        return None
    now = float(ey.iloc[-1])
    return {"ey": now, "pe": 100 / now if now > 0 else None, "pct": float(pct),
            "fifth": "cheap" if pct >= 0.8 else "dear" if pct <= 0.2 else "middle"}


def valuation_text(v: Optional[dict], as_of: str) -> str:
    if v is None:
        return "V1 | Valuation against this stock's own past: not available for this date"
    from datetime import date, timedelta
    known = [w for w in VALUATION_RECORD if date.fromisoformat(as_of) >= date.fromisoformat(w[1]) + timedelta(days=OUTCOME_DAYS)]
    rec = [f"- {d:+.1f} points in {a[:4]}-{b[:4]}" for a, b, d in known]
    if len(known) == len(VALUATION_RECORD):
        d, lo, hi = VALUATION_POOLED
        rec.append(f"- pooled {VALUATION_RECORD[0][0][:4]}-{VALUATION_RECORD[-1][1][:4]}: {d:+.1f} points [95% CI {lo:+.1f}, {hi:+.1f}]")
    where = {"cheap": "the cheapest fifth", "dear": "the dearest fifth", "middle": "the middle three fifths"}[v["fifth"]]
    pe = f"P/E {v['pe']:.1f}" if v["pe"] else "negative trailing earnings"
    return "\n".join([
        f"V1 | Earnings yield (1 / P/E) against this stock's own earlier weeks: percentile {100 * v['pct']:.0f}, {where} ({pe})",
        "Measured record as known on this date (all stocks, own past only, next 3 months, cheapest fifth minus dearest fifth):",
        *(rec or ["- no measured record before this date"]),
        "A slow signal: no one-week reading; a lower hit rate with a higher mean."])


def insider_text(a: Optional[dict]) -> str:
    if a is None:
        return "I1 | Insider filings not available for this date"
    def who(n: int) -> str:
        return f"{n} insider" + ("" if n == 1 else "s")
    v = a["purchase_value_usd"]
    value = (f" (${v / 1e6:.1f}M)" if v >= 1e6 else f" (${v / 1e3:.0f}K)") if a["purchases"] else ""
    return "\n".join([
        f"I1 | Insider filings (SEC Form 4) filed in the {a['window_days']} days before this date: "
        f"{a['purchases']} open-market purchases by {who(a['buyers'])}{value}; {a['sales']} open-market sales by {who(a['sellers'])}"
        + (f" ({a['unreadable']} of {a['form4_filings']} filings could not be read: the counts are a lower bound)" if a.get("unreadable") else ""),
        "Published record: opportunistic open-market purchases were followed by about +0.8% a month (value-weighted, 1986-2007; "
        "Cohen, Malloy & Pomorski 2012), about a sixth of it in the first week; sales carry no information; "
        "no evidence after 2007 was found; not tested on this desk's data."])


@lru_cache(maxsize=1)
def _earnings() -> Optional[tuple[dict, str]]:
    path = Path(os.environ.get("BASE_RATE_EVENTS") or DEFAULT_PANEL.with_name("events.pkl"))
    if not path.exists():
        return None
    raw = path.read_bytes()
    return pickle.loads(raw)["earnings"], f"{path.name}:{hashlib.sha256(raw).hexdigest()[:12]}"   # local cache written by signal_panel_build.py


def slow_evidence(ticker: str, as_of: str) -> dict:
    """Valuation against the stock's own past and insider buying, for 1-month and longer decisions."""
    loaded, earn, t = _panel(), _earnings(), ticker.upper()
    v = None
    if loaded is not None and earn is not None and t in earn[0]:
        P = loaded[0]
        v = own_valuation(P[P["ticker"] == t], earn[0][t], as_of)
    try:
        from argos.data.edgar import insider_activity
        a = insider_activity(t, as_of)
    except Exception:  # noqa: BLE001  network or parse failure: the card says "not available"
        a = None
    return {"valuation": v, "insiders": a, "events": earn[1] if earn else None,
            "text": "\n".join([valuation_text(v, as_of), insider_text(a)])}


def _render_band(rows: list[dict], head: str, b: float) -> str:
    out = [head, f"id | condition true today | where | times seen | rose past +{b:g}% | fell past -{b:g}% | big move | "
                 "lean for a buy | lean for a sell | 95% margin | reads as"]
    base = {r["where"]: r for r in rows if r["condition"] == BASE}
    for r in rows:
        if r["up"] is None:
            stats = "too few to say" + " |" * 6
        else:
            stats = f"{r['rose_past_band']:.0%} | {r['fell_past_band']:.0%} | {r['big']:.0%} | "
            bl = None if r["condition"] == BASE else band_lean(r, base.get(r["where"]) or {})
            stats += ("base | base | | base" if r["condition"] == BASE else
                      f"{bl['lean_pts']:+.1f} | {-bl['lean_pts']:+.1f} | ±{bl['margin_pts']:.1f} | {bl['verdict']}" if bl else
                      "n/a | n/a | | no base rate")
        out.append(f"{r['id']} | {r['condition']} | {r['where']} | {r['n']:,} | {stats}")
    out.append(f"How to read it: 'lean for a buy' is the line's share of weeks that ended past +{b:g}% minus its share "
               f"past -{b:g}%, less the same on the base-rate line of the same place, in points; 'lean for a sell' is the "
               "same number seen from a sell. The 95% margin allows for chance and for stocks moving together in the same "
               f"week. A line counts only when its lean is larger than its margin and at least {MIN_LEAN_PTS:g} points; a "
               "line that is 'within noise' or 'too small' is not a reason to move the probabilities.")
    return "\n".join(out)


def card(ticker: str, as_of: str, horizon: str = "1w") -> Optional[dict]:
    """The evidence card for one decision, or None when the stock, date or horizon is not covered."""
    from argos.desk_arms import card_lean
    lean = card_lean()
    loaded = _panel() if horizon in LAG_DAYS else None
    if loaded is None:
        return None
    P, S, panel_id = loaded
    rows = card_rows(P, S, ticker, as_of, horizon)
    if rows is None:
        return None
    to_earn = P["bars_to_earn"].iloc[_today(P, ticker, as_of)] if "bars_to_earn" in P else None
    out = {"horizon": horizon, "rows": rows, "text": render(rows, ticker, horizon, lean), "panel": panel_id, "lean": lean,
           "sessions_to_earnings": int(to_earn) if to_earn is not None and np.isfinite(to_earn) else None}
    if horizon == "1m":       # slow evidence is routed to slow decisions only
        out["slow"] = slow_evidence(ticker, as_of)
        out["text"] += "\n" + out["slow"]["text"]
    return out
