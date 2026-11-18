"""Forward-test ledger — score decisions made LIVE against what happened next.

This is the only honest test of the desk: every backtest so far is
in-sample 2024 with models that may already know 2024. A forward ledger
only counts decisions that were made on (or the day after) their own
decision date, so neither the model nor the operator could have known the
outcome.

Source: logs/decisions/live/<market>/<ticker>/*.jsonl (+ paper/ if present).
One entry per (ticker, date): the LAST attempt that day.

Scoring (prices via yfinance, close-to-close):
  entry  = close of the last bar on/before the decision date
  fwd_h  = close h trading bars later / entry − 1   (None until realized)
  BUY  correct_h = fwd_h > 0 ;  SELL correct_h = fwd_h < 0 ;  HOLD → None
  base rate (per horizon) = share of ALL scored decisions where fwd_h > 0
    — i.e. "would it have gone up anyway?"; a BUY hit rate must beat it.

Cache: data/ledger/scores.json (attempt_id → realized returns) so prices
are only re-fetched for entries that are not fully realized yet.
"""
from __future__ import annotations

import json
import logging
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[2]
LIVE_ROOTS = [REPO_ROOT / "logs" / "decisions" / "live",
              REPO_ROOT / "logs" / "decisions" / "paper",
              # daily rule signals written by argos.strategies.forward (source "rule:<name>")
              REPO_ROOT / "logs" / "decisions" / "rules"]
CACHE = REPO_ROOT / "data" / "ledger" / "scores.json"
HORIZONS = (1, 5, 20)
MAX_DECISION_LAG_DAYS = 1      # attempted_at may be ≤1 day after the decision date
STALE_S = 6 * 60 * 60
_lock = threading.Lock()


def _iter_live_records():
    for root in LIVE_ROOTS:
        if not root.exists():
            continue
        for fp in root.rglob("*.jsonl"):
            try:
                for line in fp.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if line:
                        yield fp, json.loads(line)
            except (OSError, json.JSONDecodeError):
                continue


def collect_entries() -> tuple[list[dict], dict]:
    """Latest same-day attempt per (ticker, date). Returns (entries, stats)."""
    latest: dict[tuple[str, str], dict] = {}
    excluded_backfill = 0
    for fp, r in _iter_live_records():
        t, d = (r.get("ticker") or "").upper(), r.get("date")
        att = (r.get("attempted_at") or "")[:10]
        if not t or not d or not att:
            continue
        try:
            lag = (datetime.strptime(att, "%Y-%m-%d") - datetime.strptime(d, "%Y-%m-%d")).days
        except ValueError:
            continue
        if lag > MAX_DECISION_LAG_DAYS or lag < -1:
            excluded_backfill += 1
            continue
        key = (r.get("source") or "committee", t, d)
        if key not in latest or (r.get("attempted_at") or "") > (latest[key].get("attempted_at") or ""):
            latest[key] = r
    entries = []
    for (src, t, d), r in sorted(latest.items(), key=lambda kv: kv[0][2]):
        fd = r.get("final_decision") or {}
        gv = r.get("gate_verdict") or {}
        totals = ((r.get("token_usage") or {}).get("totals") or {})
        entries.append({
            "attempt_id": r.get("attempt_id"), "ticker": t, "date": d, "source": src,
            "attempted_at": r.get("attempted_at"),
            "action": (fd.get("action") or "none").lower(),
            "confidence": fd.get("confidence"),
            "position_size": fd.get("position_size"),
            "gated": bool(gv) and gv.get("proceed") is False,
            "gate_source": gv.get("source"),
            "tokens": int(totals.get("total_tokens") or 0),
            "argos_version": r.get("argos_version"),
        })
    return entries, {"excluded_backfill": excluded_backfill}


def _load_cache() -> dict:
    try:
        return json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"scored_at": 0, "scores": {}}


def _save_cache(c: dict) -> None:
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(c, indent=1), encoding="utf-8")


def _prices(ticker: str, start: str):
    import pandas as pd
    import yfinance as yf
    df = yf.download(ticker, start=start, progress=False, auto_adjust=True)
    if df is None or df.empty:
        return None
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    return df["Close"].dropna()


def score(force: bool = False) -> dict:
    """Fill realized forward returns for every entry not fully realized."""
    import pandas as pd
    with _lock:
        entries, stats = collect_entries()
        cache = _load_cache()
        scores: dict = cache.get("scores") or {}
        todo: dict[str, list[dict]] = {}
        for e in entries:
            s = scores.get(e["attempt_id"])
            done = s and all(s.get(f"fwd_{h}") is not None for h in HORIZONS)
            if force or not done:
                todo.setdefault(e["ticker"], []).append(e)
        for ticker, es in todo.items():
            start = (min(datetime.strptime(e["date"], "%Y-%m-%d") for e in es)
                     - timedelta(days=10)).strftime("%Y-%m-%d")
            try:
                closes = _prices(ticker, start)
            except Exception as ex:  # noqa: BLE001
                logger.warning("ledger price fetch failed for %s: %s", ticker, ex)
                continue
            if closes is None:
                continue
            idx = closes.index
            for e in es:
                pos = idx.searchsorted(pd.Timestamp(e["date"]), side="right") - 1
                if pos < 0:
                    continue
                entry_px = float(closes.iloc[pos])
                row = {"entry_date": idx[pos].strftime("%Y-%m-%d"), "entry_close": entry_px}
                for h in HORIZONS:
                    j = pos + h
                    row[f"fwd_{h}"] = (round(float(closes.iloc[j]) / entry_px - 1, 5)
                                       if j < len(closes) else None)
                scores[e["attempt_id"]] = row
        cache = {"scored_at": time.time(), "scores": scores}
        _save_cache(cache)
    return summary(entries=entries, stats=stats, cache=cache)


def _correct(action: str, fwd):
    if fwd is None:
        return None
    if action == "buy":
        return fwd > 0
    if action == "sell":
        return fwd < 0
    return None


def summary(entries: list[dict] | None = None, stats: dict | None = None,
            cache: dict | None = None) -> dict[str, Any]:
    if entries is None:
        entries, stats = collect_entries()
    cache = cache or _load_cache()
    scores = cache.get("scores") or {}
    rows = []
    for e in entries:
        s = scores.get(e["attempt_id"]) or {}
        row = {**e, **{f"fwd_{h}": s.get(f"fwd_{h}") for h in HORIZONS},
               "entry_close": s.get("entry_close")}
        for h in HORIZONS:
            row[f"correct_{h}"] = _correct(row["action"], row[f"fwd_{h}"])
        rows.append(row)

    def horizons(rs: list[dict]) -> dict[str, dict]:
        by_h: dict[str, dict] = {}
        for h in HORIZONS:
            realized = [r for r in rs if r[f"fwd_{h}"] is not None]
            directional = [r for r in realized if r["action"] in ("buy", "sell")]
            holds = [r for r in realized if r["action"] == "hold"]
            hits = [r[f"correct_{h}"] for r in directional]
            signed = [r[f"fwd_{h}"] * (1 if r["action"] == "buy" else -1) for r in directional]
            by_h[str(h)] = {
                "n": len(directional),
                "n_realized_all": len(realized),
                "hit_rate": (sum(hits) / len(hits)) if hits else None,
                "base_rate": (sum(1 for r in realized if r[f"fwd_{h}"] > 0) / len(realized)) if realized else None,
                "mean_ret": (sum(signed) / len(signed)) if signed else None,
                "n_hold": len(holds),
                "mean_ret_on_hold": (sum(r[f"fwd_{h}"] for r in holds) / len(holds)) if holds else None,
            }
        return by_h

    committee = [r for r in rows if r.get("source", "committee") == "committee"]
    by_h = horizons(committee)
    by_source = {src: {"n_total": len(rs), "by_horizon": horizons(rs)}
                 for src in sorted({r.get("source", "committee") for r in rows})
                 for rs in [[r for r in rows if r.get("source", "committee") == src]]}
    n_scored = sum(1 for r in committee if r["fwd_1"] is not None)
    return {
        "n_total": len(committee),
        "n_scored": n_scored,
        "n_gated": sum(1 for r in rows if r["gated"]),
        "tokens_total": sum(r["tokens"] for r in rows),
        "excluded_backfill": (stats or {}).get("excluded_backfill", 0),
        "scored_at": cache.get("scored_at"),
        "by_horizon": by_h,
        "by_source": by_source,
        "preliminary": n_scored < 30,
        "rows": sorted(committee, key=lambda r: (r["date"], r["ticker"]), reverse=True),
        "rule_rows": sorted([r for r in rows if r.get("source", "committee") != "committee"],
                            key=lambda r: (r["date"], r["ticker"]), reverse=True)[:500],
        "definition": ("Live decisions only (made ≤1 day after their date); latest attempt per "
                       "ticker-day; close-to-close forward returns; base_rate = share of all "
                       "scored decisions where the stock rose anyway."),
    }


def is_stale() -> bool:
    return time.time() - float(_load_cache().get("scored_at") or 0) > STALE_S


__all__ = ["collect_entries", "score", "summary", "is_stale"]
