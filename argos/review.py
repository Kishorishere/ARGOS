"""Weekly review — did I follow my rules, and who was right: me, the committee
or the rules? Zero LLM.

  trades     closed positions in the week (and all-time): R multiples, win
             rate, expectancy (mean R), profit factor, hold length, exit mix,
             real vs paper
  discipline stops LOWERED after entry (recorded in stop_history as a rule
             break) and exits well past the time stop. (Entries made while
             over the heat cap are not detectable — no heat history is kept.)
  overrides  your "I disagree" overrides vs the committee, scored on the
             realized 5-session return after the decision date
  ledger     forward-ledger results by source (committee / rule:<name>) for
             decisions dated in the week

R math: R = (exit − entry)·qty − fees, divided by the INITIAL risk
qty·(entry − initial_stop). Expectancy = mean R. Profit factor = Σwins/|Σlosses|.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]
OVERRIDES_LOG = REPO_ROOT / "logs" / "overrides.jsonl"


def week_window(as_of: Optional[date] = None) -> tuple[str, str]:
    """Mon–Fri week containing the last completed NY session (as of `as_of`)."""
    from argos.market_calendar import last_completed_session
    end = as_of or last_completed_session()
    start = end - timedelta(days=end.weekday())
    return start.isoformat(), end.isoformat()


def _trade_stats(closed: list[dict]) -> dict:
    rs = [c["realized_r"] for c in closed if c.get("realized_r") is not None]
    pnl = [c["realized_pnl"] for c in closed if c.get("realized_pnl") is not None]
    wins = [r for r in rs if r > 0]
    losses = [r for r in rs if r <= 0]
    gross_w = sum(p for p in pnl if p > 0)
    gross_l = -sum(p for p in pnl if p <= 0)
    reasons: dict[str, int] = {}
    for c in closed:
        reasons[c.get("exit_reason") or "?"] = reasons.get(c.get("exit_reason") or "?", 0) + 1
    holds = []
    from argos.market_calendar import sessions_between
    for c in closed:
        if c.get("entry_date") and c.get("exit_date"):
            holds.append(sessions_between(c["entry_date"], c["exit_date"]))
    return {
        "n": len(closed),
        "win_rate": (len(wins) / len(rs)) if rs else None,
        "expectancy_r": (sum(rs) / len(rs)) if rs else None,
        "avg_win_r": (sum(wins) / len(wins)) if wins else None,
        "avg_loss_r": (sum(losses) / len(losses)) if losses else None,
        "total_r": sum(rs) if rs else 0.0,
        "pnl": sum(pnl) if pnl else 0.0,
        "profit_factor": (gross_w / gross_l) if gross_l > 0 else None,
        "avg_hold_sessions": (sum(holds) / len(holds)) if holds else None,
        "exit_reasons": reasons,
    }


def _discipline(positions: list[dict], start: str, end: str) -> list[dict]:
    flags = []
    for p in positions:
        for h in p.get("stop_history") or []:
            at = str(h.get("at") or "")[:10]
            if "LOWER" in str(h.get("why", "")) and start <= at <= end:
                flags.append({"ticker": p["ticker"], "kind": p.get("kind"), "at": at,
                              "issue": f"stop lowered {h.get('from')} → {h.get('stop')} (rule break)"})
        if p.get("status") == "closed" and p.get("time_stop_bars") and p.get("exit_date") \
                and start <= p["exit_date"] <= end:
            from argos.market_calendar import sessions_between
            held = sessions_between(p["entry_date"], p["exit_date"])
            if held > p["time_stop_bars"] + 2 and p.get("exit_reason") != "time":
                flags.append({"ticker": p["ticker"], "kind": p.get("kind"), "at": p["exit_date"],
                              "issue": f"held {held} sessions vs time stop {p['time_stop_bars']}"})
    return flags


def _overrides(start: Optional[str] = None) -> list[dict]:
    if not OVERRIDES_LOG.exists():
        return []
    rows = []
    for line in OVERRIDES_LOG.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if start and (r.get("as_of") or "") < start:
            continue
        rows.append(r)
    return rows


def _right(action: str, fwd: float) -> Optional[bool]:
    a = (action or "").lower()
    if a == "buy":
        return fwd > 0
    if a in ("hold", "sell"):
        return fwd <= 0
    return None


def score_overrides(rows: list[dict]) -> dict:
    """User vs committee on realized 5-session returns after the decision date."""
    import pandas as pd
    from argos.ledger import _prices
    scored = []
    by_t: dict[str, list[dict]] = {}
    for r in rows:
        if r.get("ticker") and r.get("as_of"):
            by_t.setdefault(r["ticker"].upper(), []).append(r)
    for t, rs in by_t.items():
        try:
            closes = _prices(t, (min(r["as_of"] for r in rs)))
        except Exception:  # noqa: BLE001
            closes = None
        for r in rs:
            fwd = None
            if closes is not None and len(closes):
                pos = closes.index.searchsorted(pd.Timestamp(r["as_of"]), side="right") - 1
                if pos >= 0 and pos + 5 < len(closes):
                    fwd = float(closes.iloc[pos + 5] / closes.iloc[pos] - 1)
            scored.append({**r, "fwd_5": fwd,
                           "user_right": None if fwd is None else _right(r.get("user_action"), fwd),
                           "committee_right": None if fwd is None else _right(r.get("committee_action"), fwd)})
    done = [s for s in scored if s["fwd_5"] is not None]
    return {
        "n": len(scored), "n_scored": len(done),
        "user_hit_rate": (sum(1 for s in done if s["user_right"]) / len(done)) if done else None,
        "committee_hit_rate": (sum(1 for s in done if s["committee_right"]) / len(done)) if done else None,
        "rows": scored,
        "preliminary": len(done) < 30,
    }


def build_review(as_of: Optional[date] = None) -> dict[str, Any]:
    from argos.positions.service import list_positions
    start, end = week_window(as_of)
    allp = [p.model_dump() | {"realized_pnl": p.realized_pnl(), "realized_r": p.realized_r()}
            for p in list_positions()]
    closed = [p for p in allp if p["status"] == "closed"]
    week_closed = [p for p in closed if start <= (p.get("exit_date") or "") <= end]
    out: dict[str, Any] = {"week": {"start": start, "end": end}}
    for kind in ("real", "paper"):
        out[kind] = {"week": _trade_stats([p for p in week_closed if p["kind"] == kind]),
                     "all_time": _trade_stats([p for p in closed if p["kind"] == kind]),
                     "opened_this_week": sum(1 for p in allp if p["kind"] == kind
                                             and start <= p["entry_date"] <= end)}
    out["closed_this_week"] = sorted(week_closed, key=lambda p: p.get("exit_date") or "")
    out["discipline"] = _discipline(allp, start, end)
    out["overrides"] = score_overrides(_overrides())
    try:
        from argos.ledger import summary
        s = summary()
        rows = [r for r in s.get("rows", []) + s.get("rule_rows", []) if start <= r["date"] <= end]
        by: dict[str, dict] = {}
        for r in rows:
            b = by.setdefault(r.get("source", "committee"), {"n": 0, "n_long": 0, "n_right_5d": 0, "n_scored_5d": 0})
            b["n"] += 1
            b["n_long"] += r["action"] == "buy"
            if r.get("correct_5") is not None:
                b["n_scored_5d"] += 1
                b["n_right_5d"] += bool(r["correct_5"])
        out["ledger_week"] = by
        out["ledger_all"] = {k: v["by_horizon"].get("5") for k, v in (s.get("by_source") or {}).items()}
    except Exception as e:  # noqa: BLE001
        out["ledger_week"] = {"error": str(e)}
    out["note"] = ("Small samples: a week of trades says little about edge — read expectancy over 30+ "
                   "closed trades. Paper and real are kept separate.")
    return out


def render_review(rv: dict) -> dict[str, str]:
    from argos.alerts.notify import esc
    w = rv["week"]
    L = [f"Argos weekly review — {w['start']} → {w['end']} (NY)"]

    def fmt_stats(name: str, s: dict) -> str:
        if not s["n"]:
            return f"{name}: no closed trades"
        er = s["expectancy_r"]
        return (f"{name}: {s['n']} closed · win {s['win_rate']:.0%} · expectancy "
                f"{er:+.2f}R · total {s['total_r']:+.1f}R · P&L ${s['pnl']:,.0f}")
    for kind in ("real", "paper"):
        L.append(fmt_stats(f"{kind.title()} (week)", rv[kind]["week"]))
        L.append(fmt_stats(f"{kind.title()} (all time)", rv[kind]["all_time"]))
    if rv["discipline"]:
        L.append("Discipline flags:")
        L += [f"• {d['ticker']} [{d['kind']}] {d['at']}: {d['issue']}" for d in rv["discipline"]]
    else:
        L.append("Discipline: no stop was lowered this week.")
    o = rv["overrides"]
    if o["n_scored"]:
        L.append(f"Overrides: you {o['user_hit_rate']:.0%} vs committee {o['committee_hit_rate']:.0%} "
                 f"right on 5-day moves (n={o['n_scored']}{', preliminary' if o['preliminary'] else ''})")
    lw = rv.get("ledger_week") or {}
    for src, b in lw.items() if isinstance(lw, dict) and "error" not in lw else []:
        L.append(f"Ledger {src}: {b['n']} calls this week, {b['n_right_5d']}/{b['n_scored_5d']} right at 5d so far")
    L.append(rv["note"])
    text = "\n".join(L)
    return {"text": text, "html": "<b>" + esc(L[0]) + "</b>\n" + esc("\n".join(L[1:]))}


def send_weekly(dry_run: bool = False, channels: Optional[list[str]] = None) -> dict:
    from argos.alerts import notify, store
    from argos.positions.service import get_settings
    rv = build_review()
    msg = render_review(rv)
    s = get_settings()
    want = channels or [c for c, on in s.alert_channels.model_dump().items() if on and c != "dashboard"]
    res = {}
    if "telegram" in want:
        res["telegram"] = notify.send_telegram(msg["html"], dry_run=dry_run)
    if "email" in want:
        res["email"] = notify.send_email(f"Argos weekly review — {rv['week']['end']}", msg["text"], dry_run=dry_run)
    if not dry_run:
        store.mark_brief_sent(rv["week"]["end"], "weekly", res)
    return {"ran": True, "kind": "weekly", "dry_run": dry_run, "channels": res, "message": msg["text"],
            "n_alerts": None, "n_new": None, "stored": None}


__all__ = ["build_review", "render_review", "send_weekly", "week_window", "score_overrides"]
