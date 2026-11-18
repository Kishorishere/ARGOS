"""Alert rules — pure functions over already-computed state (no I/O).

Each rule yields `Alert`s with a `dedupe_key` = "{rule}:{ticker}:{session}:{level}"
so re-running the same session never notifies twice. Daily bars only:
"stop touched" means the session LOW reached the stop level — it is NOT a
claim that a stop order filled at that price.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Iterable, Optional

SEV_ORDER = {"high": 0, "medium": 1, "low": 2}


@dataclass
class Alert:
    rule: str
    ticker: str
    severity: str            # high | medium | low
    message: str
    session_date: str
    level: str = ""
    kind: str = ""           # real | paper | watch | book | market
    payload: dict[str, Any] = field(default_factory=dict)

    @property
    def dedupe_key(self) -> str:
        return f"{self.rule}:{self.ticker}:{self.session_date}:{self.level}"

    def to_dict(self) -> dict:
        d = asdict(self)
        d["dedupe_key"] = self.dedupe_key
        return d


def _f(x: Optional[float], nd: int = 2) -> str:
    return "n/a" if x is None else f"{x:.{nd}f}"


def position_alerts(views: Iterable[dict], session: str, near_stop_r: float,
                    earnings: dict[str, Optional[dict]]) -> list[Alert]:
    out: list[Alert] = []
    for v in views:
        if v.get("status") != "open":
            continue
        t, kind = v["ticker"], v.get("kind", "real")
        tag = "" if kind == "real" else " [paper]"
        stop = v.get("stop")
        if v.get("error"):
            out.append(Alert("price_error", t, "low", f"{t}{tag}: could not mark ({v['error']}).",
                             session, "", kind))
            continue
        if v.get("stale"):
            out.append(Alert("stale_mark", t, "low",
                             f"{t}{tag}: last price is from {v.get('mark_asof')} (stale).", session, "", kind))
        if v.get("below_stop"):
            out.append(Alert("closed_below_stop", t, "high",
                             f"{t}{tag} CLOSED BELOW STOP {_f(stop)} at {_f(v.get('mark'))} "
                             f"({_f(v.get('unrealized_r'), 1)}R). Exit per plan.", session, _f(stop), kind,
                             {"stop": stop, "mark": v.get("mark")}))
        elif v.get("stop_touched"):
            out.append(Alert("stop_touched", t, "high",
                             f"{t}{tag}: session low touched the stop {_f(stop)} (close {_f(v.get('mark'))}). "
                             "Daily-bar check — confirm with your broker whether the stop filled.",
                             session, _f(stop), kind, {"stop": stop}))
        elif v.get("dist_to_stop_r") is not None and v["dist_to_stop_r"] <= near_stop_r:
            out.append(Alert("near_stop", t, "medium",
                             f"{t}{tag}: {_f(v['dist_to_stop_r'], 2)}R above the stop {_f(stop)} "
                             f"(close {_f(v.get('mark'))}).", session, _f(stop), kind))
        if v.get("target_touched"):
            out.append(Alert("target_touched", t, "medium",
                             f"{t}{tag}: reached the target {_f(v.get('target'))} "
                             f"({_f(v.get('unrealized_r'), 1)}R). Take profit or tighten the stop.",
                             session, _f(v.get("target")), kind))
        if v.get("stop_raised"):
            out.append(Alert("trail_raised", t, "low",
                             f"{t}{tag}: trailing stop raised {_f(v.get('stop_before_refresh'))} → {_f(stop)} "
                             "— update the stop order at your broker.", session, _f(stop), kind))
        if v.get("time_stop_due"):
            out.append(Alert("time_stop_due", t, "medium",
                             f"{t}{tag}: held {v.get('bars_held')} sessions ≥ time stop "
                             f"{v.get('time_stop_bars')} — exit or re-plan.", session, str(v.get("bars_held")), kind))
        g = v.get("gap_atr")
        if g is not None and abs(g) >= 2:
            out.append(Alert("gap", t, "medium",
                             f"{t}{tag}: opened {g:+.1f} ATR vs the prior close.", session, f"{g:+.1f}", kind))
        e = earnings.get(t)
        if e and e.get("sessions_away") is not None:
            n = e["sessions_away"]
            if n <= 5:
                sev = "high" if n <= 2 else "medium"
                out.append(Alert("earnings_holding", t, sev,
                                 f"{t}{tag}: earnings {e['date']} "
                                 f"({'today' if n == 0 else f'in {n} session(s)'}) while holding — "
                                 "gap risk through the stop.", session, f"T-{n}", kind))
    return out


def book_alerts(books: dict[str, dict], session: str) -> list[Alert]:
    out: list[Alert] = []
    b = books.get("real") or {}
    if b.get("over_heat_cap"):
        out.append(Alert("heat_over_cap", "BOOK", "high",
                         f"Open risk {b.get('heat_pct', 0):.1%} exceeds the {b.get('heat_cap_pct', 0):.0%} cap — "
                         "no new trades until stops tighten or positions close.", session, "", "book"))
    for s in b.get("over_sector_cap") or []:
        pct = (b.get("sector_exposure_pct") or {}).get(s, 0)
        out.append(Alert("sector_over_cap", s, "medium",
                         f"{s} exposure {pct:.0%} exceeds the {b.get('sector_cap_pct', 0):.0%} cap.",
                         session, "", "book"))
    return out


def watchlist_alerts(results: Iterable[dict], session: str) -> list[Alert]:
    """`results` items: {ticker, earnings:{date,sessions_away}|None, pregate:{proceed,reasons,checks}|None, held}"""
    out: list[Alert] = []
    for r in results:
        t = r["ticker"]
        if r.get("held"):
            continue  # position rules cover held names
        e = r.get("earnings")
        if e and e.get("sessions_away") is not None and e["sessions_away"] <= 2:
            n = e["sessions_away"]
            when = "today" if n == 0 else f"in {n} session(s)"
            out.append(Alert("earnings_watch", t, "medium",
                             f"{t}: earnings {e['date']} {when} — "
                             "avoid new entries until after the print.", session, f"T-{n}", "watch"))
        pg = r.get("pregate") or {}
        if pg.get("proceed"):
            reasons = "; ".join(pg.get("reasons") or [])[:220]
            out.append(Alert("setup", t, "low", f"{t}: setup flagged — {reasons}. (Screen, not a buy signal.)",
                             session, "", "watch", {"checks": pg.get("checks")}))
    return out


def regime_alerts(regime: Optional[dict], session: str) -> list[Alert]:
    if not regime or not regime.get("ok"):
        return []
    if regime.get("since") == session:
        return [Alert("regime_flip", "MARKET", "medium",
                      f"Market regime turned {regime['label']} today: " + "; ".join(regime.get("reasons") or []),
                      session, regime["label"], "market")]
    return []


def sort_alerts(alerts: list[Alert]) -> list[Alert]:
    return sorted(alerts, key=lambda a: (SEV_ORDER.get(a.severity, 9), a.kind != "real", a.ticker))


__all__ = ["Alert", "position_alerts", "book_alerts", "watchlist_alerts", "regime_alerts", "sort_alerts"]
