"""Why is it moving, and which way? — deterministic, causal, 0 tokens.

The research question this module serves: *how much of a stock's move is
the market, how much is its sector, how much is the stock itself — and is
there a dated catalyst that coincides with the stock-specific part?* That is
a measurement, not a forecast, and it is what a trader actually asks before
acting.

Move attribution (per window w ∈ {1, 5, 20} sessions ending at as_of):

    daily log returns, fitted by OLS on the FIT_N sessions BEFORE the
    20-session window (strictly causal — nothing in the window informs β):
        r_stock = α + β_m · r_SPY + β_s · (r_sectorETF − r_SPY) + ε
    over the window:  total  = Σ r_stock
                      market = β_m · Σ r_SPY
                      sector = β_s · Σ (r_ETF − r_SPY)
                      own    = total − market − sector   (includes α·w)
    own_z = own / (σ_ε · √w) — |own_z| ≥ 2 → "unusual" stock-specific move.
    Values are log returns ×100 (≈ % for moves of this size).

Catalysts: relevant Finnhub headlines (argos.data.news.relevant_items,
`is_material` flagged), assigned to the NY session they belong to (stamps
after 16:00 ET belong to the next session); past earnings releases from
EDGAR 8-K Item 2.02 dates; the next scheduled earnings date.

Direction context (labelled with measured skill — none has shown
out-of-sample edge, see reports/rules and reports/analog):
    trend state vs SMA20/50/200, market regime, published-rule states with
    their OOS verdict, the analog base rate with its walk-forward IC.

Optional narrative: `narrate()` — ONE flash-lite call over the compact JSON,
output-capped, memoized by input hash, journalled under logs/explain/.
"""
from __future__ import annotations

import json
import logging
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[1]
EXPLAIN_LOG_DIR = REPO_ROOT / "logs" / "explain"
WINDOWS = (1, 5, 20)
FIT_N = 252
MIN_FIT = 120
UNUSUAL_Z = 2.0

SKILL_BANNER = ("No direction signal shown here has demonstrated out-of-sample skill "
                "(reports/rules: 0 of 36 rule×ticker cases beat buy-and-hold; reports/analog: "
                "pooled rank-IC 0.031, 95% CI [−0.011, 0.075]). Read it as context, not a forecast.")


# ── data ────────────────────────────────────────────────────────────────────

def _frame(window: dict) -> pd.DataFrame:
    rows = (window or {}).get("ohlcv") or []
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows).set_index("date")
    df.index = pd.to_datetime(df.index)
    return df.rename(columns={"open": "Open", "high": "High", "low": "Low",
                              "close": "Close", "volume": "Volume"})


def _load(tickers: list[str], as_of: str) -> dict[str, pd.DataFrame]:
    from argos.data.ohlcv_loader import load_many
    from argos.market_calendar import is_live_as_of
    wins = load_many(tickers, as_of, lookback_days=500, allow_today=is_live_as_of(as_of))
    return {t: _frame(w) for t, w in wins.items() if w and not w.get("error")}


# ── attribution ─────────────────────────────────────────────────────────────

def attribute(stock: pd.Series, spy: pd.Series, etf: Optional[pd.Series] = None,
              windows: tuple[int, ...] = WINDOWS, fit_n: int = FIT_N) -> dict[str, Any]:
    """Pure function on close series (aligned by date). See module docstring."""
    cols = {"s": stock, "m": spy}
    if etf is not None and len(etf):
        cols["e"] = etf
    px = pd.concat(cols, axis=1).dropna()
    r = np.log(px).diff().dropna()
    wmax = max(windows)
    if len(r) < wmax + MIN_FIT:
        return {"ok": False, "error": f"need ≥{wmax + MIN_FIT} aligned sessions, have {len(r)}"}
    fit = r.iloc[-(wmax + fit_n):-wmax] if len(r) >= wmax + fit_n else r.iloc[:-wmax]
    has_sector = "e" in r.columns
    X = [np.ones(len(fit)), fit["m"].values]
    if has_sector:
        X.append((fit["e"] - fit["m"]).values)
    X = np.column_stack(X)
    coef, *_ = np.linalg.lstsq(X, fit["s"].values, rcond=None)
    resid = fit["s"].values - X @ coef
    sigma = float(np.std(resid, ddof=X.shape[1]))
    alpha, beta_m = float(coef[0]), float(coef[1])
    beta_s = float(coef[2]) if has_sector else 0.0
    out_w = {}
    for w in windows:
        seg = r.iloc[-w:]
        total = float(seg["s"].sum())
        market = beta_m * float(seg["m"].sum())
        sector = beta_s * float((seg["e"] - seg["m"]).sum()) if has_sector else 0.0
        own = total - market - sector
        z = own / (sigma * math.sqrt(w)) if sigma > 0 else None
        out_w[str(w)] = {
            "sessions": w, "start": seg.index[0].strftime("%Y-%m-%d"), "end": seg.index[-1].strftime("%Y-%m-%d"),
            "total_pct": round(100 * total, 2), "market_pct": round(100 * market, 2),
            "sector_pct": round(100 * sector, 2), "own_pct": round(100 * own, 2),
            "own_z": None if z is None else round(z, 2),
            "own_label": None if z is None else ("unusual" if abs(z) >= UNUSUAL_Z else "normal"),
            "market_raw_pct": round(100 * float(seg["m"].sum()), 2),
        }
    return {"ok": True, "model": {"alpha_daily": round(alpha, 6), "beta_market": round(beta_m, 3),
                                  "beta_sector": round(beta_s, 3) if has_sector else None,
                                  "resid_sigma_daily_pct": round(100 * sigma, 3),
                                  "fit_sessions": int(len(fit)),
                                  "fit_start": fit.index[0].strftime("%Y-%m-%d"),
                                  "fit_end": fit.index[-1].strftime("%Y-%m-%d")},
            "windows": out_w}


def activity(df: pd.DataFrame) -> dict[str, Any]:
    if len(df) < 22:
        return {}
    h, l, c = df["High"], df["Low"], df["Close"]
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    atr = float(tr.iloc[-15:-1].mean())
    vol20 = float(df["Volume"].iloc[-21:-1].mean()) if "Volume" in df else 0.0
    last = df.iloc[-1]
    prev_close = float(df["Close"].iloc[-2])
    return {
        "volume_vs_20d": round(float(last["Volume"]) / vol20, 2) if vol20 else None,
        "gap_atr": round((float(last["Open"]) - prev_close) / atr, 2) if atr else None,
        "range_atr": round((float(last["High"]) - float(last["Low"])) / atr, 2) if atr else None,
        "atr": round(atr, 4), "last_close": round(float(last["Close"]), 4),
        "bar_date": df.index[-1].strftime("%Y-%m-%d"),
    }


# ── catalysts ───────────────────────────────────────────────────────────────

def _session_of(ts_iso: str) -> Optional[str]:
    """NY session a UTC timestamp belongs to (after 16:00 ET → next session)."""
    from argos.market_calendar import NY, CLOSE_T, is_session, next_session
    try:
        dt = datetime.fromisoformat(ts_iso.replace("Z", "+00:00")).astimezone(NY)
    except ValueError:
        return None
    d = dt.date()
    if not is_session(d) or dt.time() >= CLOSE_T:
        d = next_session(d)
    return d.isoformat()


def catalysts(ticker: str, as_of: str, window_start: str, days: int = 30) -> dict[str, Any]:
    out: dict[str, Any] = {"headlines": [], "earnings": [], "next_earnings": None, "errors": []}
    try:
        from argos.data.news import is_material, recent_news, relevant_items
        resp = recent_news(ticker, days=days, limit=100, as_of=as_of)
        if resp.get("error"):
            out["errors"].append(f"news: {resp['error']}")
        items = relevant_items(list(resp.get("items") or []), ticker)
        for i, it in enumerate(items, 1):
            sess = _session_of(it.get("datetime") or "")
            if sess and sess < window_start:
                continue
            out["headlines"].append({
                "id": f"N{i}", "session": sess, "datetime": it.get("datetime"),
                "headline": it.get("headline"), "source": it.get("source"), "url": it.get("url"),
                "material": is_material(it)})
        out["headlines"] = out["headlines"][:12]
    except Exception as e:  # noqa: BLE001
        out["errors"].append(f"news: {e}")
    try:
        from argos.triggers.scheduled import _historical_earnings_dates
        past = [d.strftime("%Y-%m-%d") for d in _historical_earnings_dates(ticker)]
        out["earnings"] = [d for d in past if window_start <= d <= as_of]
    except Exception as e:  # noqa: BLE001
        out["errors"].append(f"earnings history: {e}")
    try:
        from argos.plan import next_earnings_date
        out["next_earnings"] = next_earnings_date(ticker, as_of)
    except Exception as e:  # noqa: BLE001
        out["errors"].append(f"next earnings: {e}")
    return out


# ── direction context (with measured skill) ─────────────────────────────────

def _read_json(rel: str) -> dict:
    p = REPO_ROOT / rel
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except (OSError, json.JSONDecodeError):
        return {}


def direction_context(ticker: str, df: pd.DataFrame, as_of: str, include_analogs: bool = False) -> dict[str, Any]:
    c = df["Close"]
    ctx: dict[str, Any] = {"banner": SKILL_BANNER}
    trend = {}
    for n in (20, 50, 200):
        if len(c) >= n + 10:
            sma = c.rolling(n).mean()
            trend[f"sma{n}"] = {"value": round(float(sma.iloc[-1]), 4),
                                "above": bool(c.iloc[-1] > sma.iloc[-1]),
                                "slope_10d_pct": round(100 * float(sma.iloc[-1] / sma.iloc[-11] - 1), 2)}
    ctx["trend"] = trend
    ups = sum(1 for v in trend.values() if v["above"])
    ctx["trend_label"] = ("up" if ups == len(trend) and trend else "down" if ups == 0 and trend else "mixed")
    try:
        from argos.regime import current_regime
        reg = current_regime(as_of)
        ctx["regime"] = {k: reg.get(k) for k in ("label", "since", "reasons", "vix", "breadth")} if reg.get("ok") else None
    except Exception as e:  # noqa: BLE001
        ctx["regime"] = {"error": str(e)}
    rules_rep = _read_json("reports/rules/summary.json")
    verdicts = rules_rep.get("verdicts_oos") or {}
    rule_states = []
    try:
        from argos.strategies.rules import RULES, today_signal
        for name in RULES:
            if name == "buy_hold":
                continue
            st = today_signal(df, name)
            v = verdicts.get(name) or {}
            rule_states.append({**st, "oos_beats_bh_on": v.get("beats_bh_sharpe_ci", []),
                                "oos_worse_on": v.get("worse_than_bh_ci", []),
                                "oos_mean_sharpe_diff": (round(v["mean_sharpe_diff"], 3)
                                                         if v.get("mean_sharpe_diff") is not None else None),
                                "oos_smaller_max_dd_on": v.get("smaller_max_dd", [])})
    except Exception as e:  # noqa: BLE001
        rule_states.append({"error": str(e)})
    ctx["rules"] = rule_states
    an = _read_json("reports/analog/summary.json")
    pooled = an.get("pooled") or {}
    ctx["analog_skill"] = {"rank_ic": pooled.get("rank_ic"), "ci95": pooled.get("rank_ic_ci95"),
                           "n": pooled.get("n")} if pooled else None
    if include_analogs:
        try:
            from argos.analog import find_analogs
            a = find_analogs(ticker, as_of)
            ctx["analogs"] = {"base_rate": a.get("base_rate"), "headline": a.get("headline"), "k": a.get("k")}
        except Exception as e:  # noqa: BLE001
            ctx["analogs"] = {"error": str(e)}
    return ctx


def levels(df: pd.DataFrame, ticker: str, as_of: str, atr: Optional[float]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    try:
        from argos.indicators.engine import compute_snapshot
        rows = [{"date": d.strftime("%Y-%m-%d"), "open": float(r["Open"]), "high": float(r["High"]),
                 "low": float(r["Low"]), "close": float(r["Close"]), "volume": float(r.get("Volume", 0) or 0)}
                for d, r in df.iterrows()]
        snap = compute_snapshot(rows, ticker=ticker, as_of_date=as_of).model_dump()
        st = snap.get("structure") or {}
        out = {"nearest_resistance": st.get("nearest_resistance"), "nearest_support": st.get("nearest_support"),
               "high_20d": st.get("high_20d"), "low_20d": st.get("low_20d")}
    except Exception as e:  # noqa: BLE001
        out = {"error": str(e)}
    if atr:
        out["stop_2atr"] = round(float(df["Close"].iloc[-1]) - 2 * atr, 4)
    return out


# ── public API ──────────────────────────────────────────────────────────────

def explain(ticker: str, as_of: Optional[str] = None, include_analogs: bool = False) -> dict[str, Any]:
    """Full deterministic explanation. Never raises on missing pieces —
    each section carries its own error."""
    from argos.market_calendar import live_as_of
    from argos.positions.sectors import etf_for, sector_of
    ticker = ticker.upper()
    as_of = as_of or live_as_of()
    out: dict[str, Any] = {"ticker": ticker, "as_of": as_of, "tokens": 0,
                           "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    try:
        sector = sector_of(ticker)
    except Exception:  # noqa: BLE001
        sector = None
    etf = etf_for(sector)
    out["sector"] = {"name": sector, "etf": etf}
    frames = _load([ticker, "SPY"] + ([etf] if etf else []), as_of)
    df = frames.get(ticker)
    if df is None or df.empty or "SPY" not in frames:
        out["ok"] = False
        out["error"] = "price data unavailable"
        return out
    out["ok"] = True
    out["attribution"] = attribute(df["Close"], frames["SPY"]["Close"],
                                   frames[etf]["Close"] if etf and etf in frames else None)
    out["activity"] = activity(df)
    w20 = (out["attribution"].get("windows") or {}).get("20") or {}
    window_start = w20.get("start") or df.index[-20].strftime("%Y-%m-%d")
    out["catalysts"] = catalysts(ticker, as_of, window_start)
    out["direction"] = direction_context(ticker, df, as_of, include_analogs)
    out["levels"] = levels(df, ticker, as_of, (out["activity"] or {}).get("atr"))
    out["summary"] = one_line(out)
    return out


def _fmt(x: Optional[float]) -> str:
    return "n/a" if x is None else f"{x:+.1f}"


def one_line(e: dict, window: str = "1") -> str:
    """'KO −3.1% (1d): mkt −1.2 · sector −0.8 · own −1.1 (normal, z −0.9) · 2 headlines'."""
    if not e.get("ok"):
        return f"{e.get('ticker')}: {e.get('error', 'unavailable')}"
    w = ((e.get("attribution") or {}).get("windows") or {}).get(window)
    if not w:
        return f"{e['ticker']}: {(e.get('attribution') or {}).get('error', 'attribution unavailable')}"
    heads = [h for h in (e.get("catalysts") or {}).get("headlines", []) if h.get("session") == w["end"]]
    earn = [d for d in (e.get("catalysts") or {}).get("earnings", []) if d == w["end"]]
    tail = []
    if heads:
        tail.append(f"{len(heads)} headline{'s' if len(heads) != 1 else ''}")
    if earn:
        tail.append("earnings")
    z = w.get("own_z")
    return (f"{e['ticker']} {w['total_pct']:+.1f}% ({window}d): mkt {_fmt(w['market_pct'])} · "
            f"sector {_fmt(w['sector_pct'])} · own {_fmt(w['own_pct'])} "
            f"({w.get('own_label') or 'n/a'}{'' if z is None else f', z {z:+.1f}'})"
            + (" · " + " · ".join(tail) if tail else ""))


def explain_market(as_of: Optional[str] = None) -> dict[str, Any]:
    """SPY/QQQ moves, VIX, breadth, sector leaders/laggards — 0 tokens."""
    from argos.market_calendar import live_as_of
    from argos.regime import SECTOR_ETFS, current_regime
    as_of = as_of or live_as_of()
    out: dict[str, Any] = {"as_of": as_of, "tokens": 0}
    frames = _load(["SPY", "QQQ", "^VIX"] + list(SECTOR_ETFS), as_of)

    def rets(t: str) -> Optional[dict]:
        df = frames.get(t)
        if df is None or len(df) < 21:
            return None
        c = df["Close"]
        return {"close": round(float(c.iloc[-1]), 2),
                **{f"ret_{w}d_pct": round(100 * float(c.iloc[-1] / c.iloc[-1 - w] - 1), 2) for w in WINDOWS},
                "bar_date": df.index[-1].strftime("%Y-%m-%d")}
    out["index"] = {t: rets(t) for t in ("SPY", "QQQ")}
    vix = frames.get("^VIX")
    if vix is not None and len(vix) > 2:
        out["vix"] = {"level": round(float(vix["Close"].iloc[-1]), 2),
                      "chg_1d": round(float(vix["Close"].iloc[-1] - vix["Close"].iloc[-2]), 2)}
    secs = [{"etf": t, **r} for t in SECTOR_ETFS if (r := rets(t))]
    spy1 = (out["index"].get("SPY") or {}).get("ret_1d_pct") or 0.0
    for s in secs:
        s["vs_spy_1d"] = round(s["ret_1d_pct"] - spy1, 2)
    secs.sort(key=lambda s: s["ret_1d_pct"], reverse=True)
    out["sectors"] = secs
    out["leaders"] = [s["etf"] for s in secs[:3]]
    out["laggards"] = [s["etf"] for s in secs[-3:]][::-1]
    n_up = sum(1 for s in secs if s["ret_1d_pct"] > 0)
    out["sector_breadth_1d"] = {"up": n_up, "of": len(secs)}
    try:
        reg = current_regime(as_of)
        out["regime"] = {k: reg.get(k) for k in ("label", "since", "reasons", "vix", "breadth")} if reg.get("ok") else None
    except Exception as e:  # noqa: BLE001
        out["regime"] = {"error": str(e)}
    spy = out["index"].get("SPY") or {}
    out["summary"] = (
        f"SPY {spy.get('ret_1d_pct', 0):+.1f}% (1d), {spy.get('ret_5d_pct', 0):+.1f}% (5d) · "
        f"{n_up}/{len(secs)} sectors up · leaders {', '.join(out['leaders'])} · laggards {', '.join(out['laggards'])}"
        + (f" · VIX {out['vix']['level']} ({out['vix']['chg_1d']:+.1f})" if out.get("vix") else "")
        + (f" · regime {out['regime']['label']}" if (out.get("regime") or {}).get("label") else ""))
    return out


# ── optional narrative: one budgeted call ───────────────────────────────────

def _compact(e: dict) -> dict:
    """The only thing the narrator sees — small and fully citable."""
    att = (e.get("attribution") or {})
    return {
        "ticker": e.get("ticker"), "as_of": e.get("as_of"), "sector": (e.get("sector") or {}).get("name"),
        "model": att.get("model"), "windows": att.get("windows"), "activity": e.get("activity"),
        "headlines": [{k: h.get(k) for k in ("id", "session", "headline", "material")}
                      for h in (e.get("catalysts") or {}).get("headlines", [])[:8]],
        "earnings_in_window": (e.get("catalysts") or {}).get("earnings"),
        "next_earnings": (e.get("catalysts") or {}).get("next_earnings"),
        "trend_label": (e.get("direction") or {}).get("trend_label"),
        "regime": ((e.get("direction") or {}).get("regime") or {}).get("label"),
    }


NARRATE_SYSTEM = (
    "You explain stock moves to a swing trader. Use ONLY the JSON you are given. "
    "Attribute the move to market, sector and stock-specific parts using the numbers; say whether the "
    "stock-specific part is unusual (|own_z| ≥ 2). Link it to a headline ONLY if the headline's session "
    "matches the move, and cite it as [N#]. If nothing explains it, say so. Do not predict prices, do not "
    "recommend trades. At most 4 bullets, each under 30 words; reasoning one sentence."
)


def narrate(e: dict) -> dict[str, Any]:
    """One flash-lite call (agent 'explain'), memoized by input hash and
    journalled with the full prompt (CLAUDE.md: structured + journalled)."""
    from argos import agent_memo
    from argos.model_router import get_llm
    from argos.schemas import ExplainNarrative
    from argos.token_usage import start_decision, totals
    payload = _compact(e)
    user = json.dumps(payload, separators=(",", ":"), default=str)
    key = agent_memo.key_of("explain", NARRATE_SYSTEM, user)
    hit = agent_memo.get("explain", key)
    if hit:
        return {**hit["output"], "memo": {"hit": True, "key": key}, "tokens": 0}
    start_decision()
    res = get_llm("explain").with_structured_output(ExplainNarrative).invoke(
        [("system", NARRATE_SYSTEM), ("user", user)])
    out = res.model_dump()
    used = totals()
    agent_memo.put("explain", key, out, e.get("as_of") or "")
    EXPLAIN_LOG_DIR.mkdir(parents=True, exist_ok=True)
    rec = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "ticker": e.get("ticker"),
           "as_of": e.get("as_of"), "prompt": {"system": NARRATE_SYSTEM, "user": user},
           "output": out, "token_usage": used}
    with open(EXPLAIN_LOG_DIR / f"{datetime.now().strftime('%Y-%m-%d')}.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, default=str) + "\n")
    return {**out, "memo": {"hit": False, "key": key}, "tokens": used.get("total_tokens", 0)}


def narrate_estimate(e: dict) -> int:
    """Rough token estimate for the UI button (input chars/3 + output cap)."""
    from argos.model_router import max_output_tokens
    user = json.dumps(_compact(e), separators=(",", ":"), default=str)
    return int((len(NARRATE_SYSTEM) + len(user)) / 3) + int(max_output_tokens("explain") or 768)


__all__ = ["explain", "explain_market", "attribute", "one_line", "narrate", "narrate_estimate",
           "catalysts", "SKILL_BANNER"]
