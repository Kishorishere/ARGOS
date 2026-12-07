"""Argos event loop — the live consumer of argos.triggers.

Walks the watchlist every N seconds and runs the trigger library on the
current NY session. Each *new* fire (deduped per ticker / session / trigger
kind) lands in the alerts inbox, is printed once, and — on request — is
explained or sent to the committee.

What changed (and why):
- Dates: `as_of` is the NY live session (argos.market_calendar.live_session),
  not the machine's local date. From Nepal the local date runs a day ahead
  of New York between 00:00 and ~09:45 NPT, which used to stamp decisions
  with a session that had not happened yet.
- Non-sessions: weekends / NYSE holidays are skipped unless --force.
- Dedupe: the same trigger used to be re-printed (and, with --autofire,
  re-considered) on every scan. Fires are now keyed `trigger:<kind>:<T>:<session>`
  in the alerts store; a rescan only reports what is new.
- Token discipline: the default action on a new fire is `explain` — the
  zero-LLM "why is it moving" attribution (argos.explain). The committee
  only runs with `--autofire committee`, and then only if the budget
  preflight passes (argos.budget.preflight) and fewer than
  --max-fires-per-day committee runs happened today.
- Delivery: new fires go to the dashboard inbox; `--notify` also sends them
  via the Telegram / email channels enabled in Settings.

Usage:
    python scripts/event_loop.py                           # one scan, inbox only, 0 tokens
    python scripts/event_loop.py --watch 300               # every 5 min while running
    python scripts/event_loop.py --dry-run                 # print only, write nothing
    python scripts/event_loop.py --autofire explain        # + zero-LLM move attribution per fire
    python scripts/event_loop.py --autofire committee      # + committee (budget-gated, capped/day)
    python scripts/event_loop.py --tickers NVDA,TSLA       # override the watchlist
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Windows consoles default to cp1252, which cannot print "──" / "—" and made
# every log line raise UnicodeEncodeError. Force UTF-8 (replace on failure).
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

from dotenv import load_dotenv  # noqa: E402
load_dotenv(REPO_ROOT / ".env", override=True)

from argos.triggers import Trigger, check_all  # noqa: E402

DEFAULT_UNIVERSE_PATH = REPO_ROOT / "data" / "universe" / "nasdaq_focus.json"
LIVE_DIR = REPO_ROOT / "logs" / "decisions" / "live"
STATE_PATH = REPO_ROOT / "data" / "event_loop_state.json"

SEVERITY = {"scheduled": "medium", "news": "medium", "fundamental": "medium", "technical": "low"}

logger = logging.getLogger("event_loop")


# ── CLI ─────────────────────────────────────────────────────────────────────

def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Argos event-driven trigger loop")
    p.add_argument("--watch", type=int, default=0,
                   help="Seconds between scans. 0 = run once and exit (default).")
    p.add_argument("--tickers", default=None,
                   help="Comma-separated override (default: positions + watchlist, "
                        "else data/universe/nasdaq_focus.json)")
    p.add_argument("--autofire", nargs="?", const="explain", default="off",
                   choices=("off", "explain", "committee"),
                   help="Action on a NEW fire. explain = zero-LLM move attribution (default when "
                        "the flag is given bare); committee = full LLM committee, budget-gated.")
    p.add_argument("--max-fires-per-day", type=int, default=2,
                   help="Max committee runs per NY session (default 2).")
    p.add_argument("--market", default="nasdaq",
                   help="Market segment for live journals (nasdaq|nepse). Default nasdaq.")
    p.add_argument("--notify", action="store_true",
                   help="Also send new fires via the Telegram/email channels enabled in Settings.")
    p.add_argument("--dry-run", action="store_true",
                   help="Print only: no inbox writes, no sends, no committee.")
    p.add_argument("--force", action="store_true",
                   help="Scan on non-session days and re-run tickers already journalled today.")
    return p.parse_args(argv)


def _today_iso(market: str = "nasdaq") -> str:
    """Live as_of = the NY session (never the local Nepal date)."""
    from argos.market_calendar import live_as_of
    return live_as_of(market)


def _universe(args: argparse.Namespace) -> list[str]:
    if args.tickers:
        return [t.strip().upper() for t in args.tickers.split(",") if t.strip()]
    try:
        from argos.brief import watchlist
        wl = watchlist()
        if wl:
            return wl
    except Exception as e:  # noqa: BLE001
        logger.debug("watchlist unavailable: %s", e)
    if DEFAULT_UNIVERSE_PATH.exists():
        return list(json.loads(DEFAULT_UNIVERSE_PATH.read_text()).get("tickers") or [])
    return []


def _already_journalled(market: str, ticker: str, as_of: str) -> bool:
    p = LIVE_DIR / market / ticker.upper() / f"{ticker.upper()}_{as_of}.jsonl"
    return p.exists()


# ── Dedupe + inbox ──────────────────────────────────────────────────────────

def fires_to_alerts(fires: list[Trigger], session: str) -> list[dict]:
    from argos.alerts.rules import Alert
    out = []
    for t in fires:
        out.append(Alert(
            rule=f"trigger:{t.kind}", ticker=t.ticker.upper(),
            severity=t.severity if t.severity in ("high", "medium") else SEVERITY.get(t.source, "low"),
            message=f"{t.ticker.upper()}: {t.detail}", session_date=session,
            level=t.direction or "", kind="watch", payload=t.to_dict(),
        ).to_dict())
    return out


def new_fires(fires: list[Trigger], session: str, persist: bool) -> list[dict]:
    """Alerts for fires not seen before this session (dedupe via the alerts
    store). persist=False (dry-run) checks without writing."""
    from argos.alerts import store
    alerts = fires_to_alerts(fires, session)
    fresh = store.filter_new(alerts)
    if persist and fresh:
        store.append_alerts(fresh)
    return fresh


def _committee_runs_today(session: str) -> int:
    from argos.store import read_json
    st = read_json(STATE_PATH, default={}) or {}
    return int((st.get("committee_runs") or {}).get(session, 0))


def _count_committee_run(session: str) -> None:
    from argos.store import update_json
    with update_json(STATE_PATH, dict) as st:
        runs = st.setdefault("committee_runs", {})
        runs[session] = int(runs.get(session, 0)) + 1
        for k in sorted(runs)[:-14]:          # keep two weeks
            runs.pop(k, None)


# ── Actions ─────────────────────────────────────────────────────────────────

def _explain(ticker: str, as_of: str) -> str | None:
    try:
        from argos.explain import explain, one_line
    except ImportError:
        return None
    try:
        return one_line(explain(ticker, as_of))
    except Exception as e:  # noqa: BLE001
        logger.warning("explain failed for %s: %s", ticker, e)
        return None


def _fire_committee(market: str, ticker: str, as_of: str, triggers: list[Trigger]) -> str | None:
    """Invoke the LangGraph pipeline on (ticker, as_of) with live data and
    journal under logs/decisions/live/<market>/<ticker>/. The caller has
    already passed the budget preflight and the per-day cap."""
    try:
        from argos.data.ohlcv_loader import load_ohlcv
        from argos.graph import compile_graph, create_initial_state
        from argos.journal import append_record, build_record
        from argos.market_calendar import is_live_as_of
        from argos.token_usage import start_decision
    except Exception as e:  # noqa: BLE001
        logger.error("event_loop: cannot import pipeline: %s", e)
        return None

    try:
        window = load_ohlcv(ticker, as_of, allow_today=is_live_as_of(as_of, market))
    except Exception as e:  # noqa: BLE001
        logger.error("event_loop: OHLCV load failed for %s: %s", ticker, e)
        return None

    state = create_initial_state(ticker=ticker, as_of_date=as_of, ohlcv_window=window)
    state["triggers"] = [t.to_dict() for t in triggers]  # type: ignore[typeddict-unknown-key]

    start_decision()
    t0 = time.time()
    try:
        final = compile_graph().invoke(state)
    except Exception as e:  # noqa: BLE001
        logger.error("event_loop: pipeline raised on %s: %s", ticker, e)
        return None
    duration = time.time() - t0

    record = build_record(ticker, as_of, final, _ohlcv_summary(window), duration)
    record["triggers"] = [t.to_dict() for t in triggers]

    out_dir = LIVE_DIR / market / ticker.upper()
    path = append_record(record, out_dir, ticker, as_of)
    logger.info("  journalled %s → %s", ticker, path.relative_to(REPO_ROOT))
    return str(path.relative_to(REPO_ROOT))


def _ohlcv_summary(window: dict) -> dict:
    rows = window.get("ohlcv") or []
    if not rows:
        return {"rows": 0, "date_range": "N/A", "last_5_closes": []}
    last5 = rows[-5:] if len(rows) >= 5 else rows
    return {
        "rows": window.get("rows", len(rows)),
        "date_range": window.get("date_range", "N/A"),
        "last_5_closes": [r["close"] for r in last5],
        "last_close": rows[-1]["close"],
        "last_date": rows[-1]["date"],
    }


def _maybe_committee(args: argparse.Namespace, ticker: str, as_of: str, fires: list[Trigger]) -> None:
    from argos.budget import BudgetExceeded, preflight
    if not args.force and _already_journalled(args.market, ticker, as_of):
        logger.info("    committee: skipped (already journalled %s@%s)", ticker, as_of)
        return
    if _committee_runs_today(as_of) >= args.max_fires_per_day:
        logger.info("    committee: skipped (cap %d runs/session reached)", args.max_fires_per_day)
        return
    try:
        pf = preflight(f"committee on {ticker}")
    except BudgetExceeded as e:
        logger.info("    committee: skipped (%s)", e)
        return
    logger.info("    committee: running (~%s tokens, %s left today)",
                pf["estimate_tokens"], pf["remaining_tokens"])
    _count_committee_run(as_of)
    _fire_committee(args.market, ticker, as_of, fires)


def _notify(new: list[dict], session: str, dry_run: bool) -> dict:
    from argos.alerts import notify
    from argos.positions.service import get_settings
    want = [c for c, on in get_settings().alert_channels.model_dump().items() if on and c != "dashboard"]
    lines = [f"Argos triggers — {session} (NY)"] + [f"• {a['message']}" for a in new]
    text = "\n".join(lines)
    res = {}
    if "telegram" in want:
        res["telegram"] = notify.send_telegram(notify.esc(text), dry_run=dry_run)
    if "email" in want:
        res["email"] = notify.send_email(f"Argos triggers — {session}", text, dry_run=dry_run)
    return res


# ── One scan ────────────────────────────────────────────────────────────────

def scan_once(args: argparse.Namespace) -> dict:
    from argos.market_calendar import is_session, now_ny
    as_of = _today_iso(args.market)
    if args.market == "nasdaq" and not args.force and not is_session(now_ny().date()):
        logger.info("── %s is not an NYSE session — nothing new to scan (use --force)",
                    now_ny().date().isoformat())
        return {"ran": False, "reason": "not a session", "as_of": as_of}
    tickers = _universe(args)
    if not tickers:
        logger.warning("empty universe — nothing to scan")
        return {"ran": False, "reason": "empty universe", "as_of": as_of}
    logger.info("── scan @ NY session %s · %d tickers · action=%s%s", as_of, len(tickers),
                args.autofire, " · DRY-RUN" if args.dry_run else "")

    all_new: list[dict] = []
    n_quiet = n_repeat = 0
    for ticker in tickers:
        try:
            fires = check_all(ticker, as_of)
        except Exception as e:  # noqa: BLE001
            logger.warning("%s: trigger scan failed: %s", ticker, e)
            continue
        if not fires:
            n_quiet += 1
            continue
        new = new_fires(fires, as_of, persist=not args.dry_run)
        if not new:
            n_repeat += 1
            continue
        all_new += new
        logger.info("%s: %d new trigger(s)", ticker, len(new))
        for a in new:
            logger.info("    · %s", a["message"])
        if args.dry_run or args.autofire == "off":
            continue
        if args.autofire == "explain":
            line = _explain(ticker, as_of)
            if line:
                logger.info("    why: %s", line)
        elif args.autofire == "committee":
            _maybe_committee(args, ticker, as_of, fires)

    logger.info("── done: %d new fire(s), %d ticker(s) unchanged since last scan, %d quiet",
                len(all_new), n_repeat, n_quiet)
    sent = {}
    if args.notify and all_new:
        sent = _notify(all_new, as_of, dry_run=args.dry_run)
        logger.info("   notify: %s", sent)
    return {"ran": True, "as_of": as_of, "n_new": len(all_new), "n_repeat": n_repeat,
            "n_quiet": n_quiet, "new": all_new, "notify": sent}


# ── Main ────────────────────────────────────────────────────────────────────

def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
    )
    args = _parse_args()
    scan_once(args)
    if args.watch > 0:
        logger.info("watching every %ds — Ctrl-C to stop", args.watch)
        while True:
            try:
                time.sleep(args.watch)
                scan_once(args)
            except KeyboardInterrupt:
                logger.info("stopped by user")
                break


if __name__ == "__main__":
    main()
