"""Morning / post-close brief — one deterministic page: what needs attention.

Sections:
  act_today   high-severity position alerts (stop touched/closed below stop,
              target reached, time stop due, earnings T-2/T-1 while holding)
  positions   book summary: heat vs cap, unrealized, closest to stop
  risk        heat / sector caps, earnings inside holds
  watchlist   setups flagged by the technical pre-gate + upcoming earnings
              (screens, NOT buy signals)
  market      regime label + the inputs behind it (context)
  scoreboard  forward ledger: scored live calls, hit rate vs base rate

Zero LLM by default. `BRIEF_LLM_SUMMARY=1` adds ONE budgeted call that
writes 5 bullets from this JSON (structured output, journalled in the
brief payload); it never changes any number.
"""
from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from argos.alerts.rules import (
    book_alerts, position_alerts, regime_alerts, sort_alerts, watchlist_alerts,
)

logger = logging.getLogger(__name__)
REPO_ROOT = Path(__file__).resolve().parents[1]
WATCHLIST_PATH = REPO_ROOT / "data" / "watchlist.json"
EARN_CACHE = REPO_ROOT / "data" / "cache" / "earnings_next.json"
EARN_TTL_S = 12 * 3600


def _today() -> str:
    """Live as_of = the NY session (never the local Nepal date)."""
    from argos.market_calendar import live_as_of
    return live_as_of()


def watchlist() -> list[str]:
    try:
        return [str(t).upper() for t in json.loads(WATCHLIST_PATH.read_text(encoding="utf-8")).get("tickers", [])]
    except (OSError, json.JSONDecodeError):
        return []


def cached_earnings(tickers: list[str], as_of: str) -> dict[str, Optional[dict]]:
    """Next earnings date per ticker (12h disk cache) + sessions away."""
    from argos.market_calendar import sessions_between
    from argos.plan import next_earnings_date
    from argos.store import read_json, update_json
    cache = read_json(EARN_CACHE, default={}) or {}
    out, fresh = {}, {}
    now = time.time()
    for t in tickers:
        hit = cache.get(t)
        if hit and now - hit.get("ts", 0) < EARN_TTL_S and (hit.get("date") is None or hit["date"] >= as_of):
            d = hit.get("date")
        else:
            d = next_earnings_date(t, as_of)
            fresh[t] = {"date": d, "ts": now}
        out[t] = {"date": d, "sessions_away": sessions_between(as_of, d) if d else None} if d else None
    if fresh:
        with update_json(EARN_CACHE, dict) as c:
            c.update(fresh)
    return out


def _watch_scan(tickers: list[str], as_of: str, held: set[str]) -> list[dict]:
    from argos.data.ohlcv_loader import load_many
    from argos.nodes.pregate import evaluate
    if not tickers:
        return []
    live = as_of >= _today()
    wins = load_many(tickers, as_of, allow_today=live)
    earn = cached_earnings(tickers, as_of)
    out = []
    for t in tickers:
        w = wins.get(t) or {}
        pg = None
        if w.get("ohlcv"):
            try:
                pg = evaluate({"ticker": t, "as_of_date": as_of, "ohlcv_window": w,
                               "portfolio_state": {}, "pregate_technical_only": True})
            except Exception as e:  # noqa: BLE001
                pg = {"proceed": False, "reasons": [f"scan failed: {e}"], "checks": {}}
        last = (w.get("ohlcv") or [{}])[-1]
        out.append({"ticker": t, "held": t in held, "last": last.get("close"), "bar_date": last.get("date"),
                    "earnings": earn.get(t), "pregate": pg, "error": w.get("error")})
    return out


def _scoreboard() -> dict:
    try:
        from argos.ledger import summary
        s = summary()
        h5 = (s.get("by_horizon") or {}).get("5") or {}
        return {"n_total": s.get("n_total"), "n_scored": s.get("n_scored"), "preliminary": s.get("preliminary"),
                "hit_rate_5d": h5.get("hit_rate"), "base_rate_5d": h5.get("base_rate"), "n_5d": h5.get("n")}
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}


MOVES_MAX = 12


def _moves(tickers: list[str], as_of: str) -> dict[str, Any]:
    """Why each held / watched ticker moved (market vs sector vs own) — 0 tokens.
    Errors are per ticker; the brief never fails because of this section."""
    out: dict[str, Any] = {"market": None, "tickers": []}
    try:
        from argos.explain import explain_market
        m = explain_market(as_of)
        out["market"] = {"summary": m.get("summary"), "leaders": m.get("leaders"),
                         "laggards": m.get("laggards"), "vix": m.get("vix")}
    except Exception as e:  # noqa: BLE001
        out["market"] = {"error": str(e)}
    from argos.explain import explain, one_line
    for t in tickers[:MOVES_MAX]:
        try:
            e = explain(t, as_of)
            w1 = ((e.get("attribution") or {}).get("windows") or {}).get("1") or {}
            out["tickers"].append({"ticker": t, "line": one_line(e), "own_z": w1.get("own_z"),
                                   "own_label": w1.get("own_label"), "total_pct": w1.get("total_pct")})
        except Exception as e:  # noqa: BLE001
            out["tickers"].append({"ticker": t, "error": str(e)})
    # largest stock-specific moves first — those are the ones worth reading
    out["tickers"].sort(key=lambda r: -abs(r.get("own_z") or 0))
    return out


def build_brief(as_of: Optional[str] = None, persist_marks: bool = False) -> dict[str, Any]:
    from argos.market_calendar import last_completed_session, session_date
    from argos.positions.marking import mark_portfolio
    from argos.positions.service import get_settings, list_positions
    from argos.regime import current_regime

    t0 = time.time()
    as_of = as_of or _today()
    session = session_date().isoformat()
    settings = get_settings()
    marked = mark_portfolio(settings, list_positions(), as_of=as_of, persist=persist_marks)
    views = marked["positions"]
    held = {v["ticker"] for v in views if v.get("kind") == "real"}
    try:
        regime = current_regime(as_of)
    except Exception as e:  # noqa: BLE001
        regime = {"ok": False, "error": str(e)}

    wl = [t for t in watchlist()]
    scan = _watch_scan(sorted(set(wl)), as_of, held) if settings.watchlist_alerts else []
    pos_earn = cached_earnings(sorted({v["ticker"] for v in views}), as_of)

    alerts = (position_alerts(views, session, settings.near_stop_r, pos_earn)
              + book_alerts(marked["books"], session)
              + watchlist_alerts(scan, session)
              + regime_alerts(regime, session))
    alerts = sort_alerts(alerts)

    real = marked["books"]["real"]
    open_real = [v for v in views if v.get("kind") == "real"]
    closest = sorted([v for v in open_real if v.get("dist_to_stop_r") is not None],
                     key=lambda v: v["dist_to_stop_r"])[:3]
    hold_end_warn = []
    for v in views:
        e = pos_earn.get(v["ticker"])
        if e and e.get("date") and v.get("time_stop_bars") and v.get("bars_held") is not None:
            left = v["time_stop_bars"] - v["bars_held"]
            if e["sessions_away"] is not None and e["sessions_away"] <= max(left, 0):
                hold_end_warn.append({"ticker": v["ticker"], "kind": v.get("kind"), "earnings": e["date"],
                                      "sessions_away": e["sessions_away"]})

    brief = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "as_of": as_of, "session_date": session,
        "last_completed_session": last_completed_session().isoformat(),
        "regime": regime,
        "books": marked["books"],
        "act_today": [a.to_dict() for a in alerts if a.severity == "high"],
        "alerts": [a.to_dict() for a in alerts],
        "positions": {"n_open_real": len(open_real), "n_open_paper": len(views) - len(open_real),
                      "heat_pct": real.get("heat_pct"), "heat_cap_pct": real.get("heat_cap_pct"),
                      "unrealized_pnl": real.get("unrealized_pnl"),
                      "pnl_if_all_stops_hit": real.get("pnl_if_all_stops_hit"),
                      "closest_to_stop": [{"ticker": v["ticker"], "dist_to_stop_r": v["dist_to_stop_r"],
                                           "stop": v["stop"], "mark": v.get("mark")} for v in closest]},
        "risk": {"over_heat_cap": real.get("over_heat_cap"), "over_sector_cap": real.get("over_sector_cap"),
                 "remaining_risk_budget": real.get("remaining_risk_budget"),
                 "earnings_inside_holds": hold_end_warn},
        "watchlist": [{"ticker": r["ticker"], "held": r["held"], "last": r["last"], "bar_date": r["bar_date"],
                       "earnings": r["earnings"],
                       "setup": bool((r.get("pregate") or {}).get("proceed")),
                       "reasons": (r.get("pregate") or {}).get("reasons") or [],
                       "error": r.get("error")} for r in scan],
        "scoreboard": _scoreboard(),
        "moves": _moves(sorted({v["ticker"] for v in views} | set(wl)), as_of)
        if os.environ.get("BRIEF_MOVES", "1").strip() not in ("0", "false", "no") else None,
        "disclaimer": "Risk management and screens, not forecasts. Setups are reasons to look, not to buy.",
        "duration_s": None,
    }
    if os.environ.get("BRIEF_LLM_SUMMARY", "").strip() in ("1", "true", "yes"):
        brief["llm_summary"] = _llm_summary(brief)
    brief["duration_s"] = round(time.time() - t0, 2)
    return brief


def _llm_summary(brief: dict) -> dict:
    """Optional, budgeted, structured: 5 bullets from the deterministic JSON."""
    try:
        from argos.model_router import get_llm
        from argos.schemas import BriefSummary
        compact = {k: brief[k] for k in ("session_date", "act_today", "positions", "risk", "watchlist", "scoreboard")}
        compact["regime"] = {k: (brief.get("regime") or {}).get(k) for k in ("label", "reasons")}
        system = ("You summarize a trader's daily brief. Use ONLY the JSON provided; do not add forecasts, "
                  "price targets or recommendations beyond what the JSON says. Exactly 5 short bullets, "
                  "most urgent first.")
        user = json.dumps(compact, default=str)[:12000]
        res = get_llm("brief").with_structured_output(BriefSummary).invoke([("system", system), ("user", user)])
        return {"ok": True, **res.model_dump(), "prompt": {"system": system, "user": user}}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": str(e)}


# ── Rendering ───────────────────────────────────────────────────────────────

def _m(x: Optional[float]) -> str:
    return "n/a" if x is None else f"${x:,.0f}"


def _p(x: Optional[float]) -> str:
    return "n/a" if x is None else f"{x:.1%}"


def render(brief: dict, new_alerts: Optional[list[dict]] = None, title: str = "Argos brief") -> dict[str, str]:
    """→ {"text": plain, "html": telegram/email-safe HTML}"""
    from argos.alerts.notify import esc
    alerts = new_alerts if new_alerts is not None else brief["alerts"]
    reg = brief.get("regime") or {}
    pos = brief["positions"]
    lines_t, lines_h = [], []

    def add(t: str, h: Optional[str] = None) -> None:
        lines_t.append(t)
        lines_h.append(h if h is not None else esc(t))

    add(f"{title} — {brief['session_date']} (NY)", f"<b>{esc(title)} — {brief['session_date']} (NY)</b>")
    if reg.get("ok"):
        add(f"Market: {reg['label'].upper()} — " + "; ".join(reg.get("reasons") or []),
            f"<b>Market:</b> {esc(reg['label'].upper())} — {esc('; '.join(reg.get('reasons') or []))}")
    hi = [a for a in alerts if a["severity"] == "high"]
    med = [a for a in alerts if a["severity"] == "medium"]
    low = [a for a in alerts if a["severity"] == "low"]
    add("")
    add("ACT TODAY:" if hi else "Act today: nothing urgent.", "<b>ACT TODAY</b>" if hi else "Act today: nothing urgent.")
    for a in hi:
        add(f"• {a['message']}")
    if med:
        add("")
        add("Watch:", "<b>Watch</b>")
        for a in med:
            add(f"• {a['message']}")
    mv = brief.get("moves") or {}
    if (mv.get("market") or {}).get("summary") or mv.get("tickers"):
        add("")
        add("Why things moved:", "<b>Why things moved</b>")
        if (mv.get("market") or {}).get("summary"):
            add(f"• {mv['market']['summary']}")
        for r in (mv.get("tickers") or [])[:6]:
            if r.get("line"):
                add(f"• {r['line']}")
    add("")
    add(f"Book: {pos['n_open_real']} real / {pos['n_open_paper']} paper open · heat {_p(pos['heat_pct'])} "
        f"of {_p(pos['heat_cap_pct'])} cap · unrealized {_m(pos['unrealized_pnl'])} · "
        f"if all stops hit {_m(pos['pnl_if_all_stops_hit'])}")
    setups = [w for w in brief["watchlist"] if w["setup"] and not w["held"]]
    if setups:
        add(f"Setups to look at (screens, not buy signals): " + ", ".join(w["ticker"] for w in setups))
    if low:
        add(f"+{len(low)} low-priority note(s) in the app.")
    sb = brief.get("scoreboard") or {}
    if sb.get("n_total") is not None:
        hr, br = sb.get("hit_rate_5d"), sb.get("base_rate_5d")
        add(f"Forward ledger: {sb.get('n_scored')}/{sb.get('n_total')} scored"
            + (f", 5d hit {hr:.0%} vs base {br:.0%}" if hr is not None and br is not None else "")
            + (" (preliminary)" if sb.get("preliminary") else ""))
    if (brief.get("llm_summary") or {}).get("ok"):
        add("")
        add("Summary:", "<b>Summary</b>")
        for b in brief["llm_summary"].get("bullets") or []:
            add(f"• {b}")
    add("")
    add(brief["disclaimer"], f"<i>{esc(brief['disclaimer'])}</i>")
    return {"text": "\n".join(lines_t), "html": "\n".join(lines_h)}


__all__ = ["build_brief", "render", "watchlist", "cached_earnings"]
