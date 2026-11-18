"""Forward test for the rule strategies — record today's rule positions so the
forward ledger scores them against realized returns, side by side with the
committee and your own trades.

Written by the post-close brief run (`argos.alerts.engine`) on NYSE sessions:
  logs/decisions/rules/<rule>/<TICKER>/<TICKER>_<bar_date>.jsonl
one journal-shaped record per (rule, ticker, bar date):
  final_decision.action = "buy" when the rule is long after that close
  (scored like a BUY: correct if the stock rose), else "hold" (flat).
Idempotent: an existing file for that bar date is never rewritten.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
RULES_DIR = REPO_ROOT / "logs" / "decisions" / "rules"
FORWARD_RULES = ("faber_10m", "trend_50_200", "rsi2")


def _sha() -> Optional[str]:
    try:
        from argos.journal import _git_sha
        return _git_sha()
    except Exception:  # noqa: BLE001
        return None


def record_rule_signals(tickers: list[str], rules: tuple[str, ...] = FORWARD_RULES) -> dict:
    from argos.data.ohlcv_loader import _history_frames
    from argos.strategies.rules import today_signal

    frames = _history_frames([t.upper() for t in tickers])
    written, skipped, errors = 0, 0, []
    sha = _sha()
    for t, df in frames.items():
        if df is None or df.empty or len(df) < 260:
            errors.append(f"{t}: not enough history")
            continue
        df = df.dropna(subset=["Open", "High", "Low", "Close"])
        for rule in rules:
            try:
                sig = today_signal(df, rule)
            except Exception as e:  # noqa: BLE001
                errors.append(f"{t}/{rule}: {e}")
                continue
            d = sig["date"]
            path = RULES_DIR / rule / t / f"{t}_{d}.jsonl"
            if path.exists():
                skipped += 1
                continue
            rec = {
                "attempt_id": uuid.uuid4().hex,
                "attempted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "argos_version": sha, "ticker": t, "date": d, "source": f"rule:{rule}",
                "rule_state": sig["state"],
                "final_decision": {"action": "buy" if sig["want"] == 1 else "hold",
                                   "confidence": None, "position_size": float(sig["want"]),
                                   "rationale": f"{rule}: {sig['state']} after the {d} close"},
            }
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(rec) + "\n", encoding="utf-8")
            written += 1
    return {"written": written, "skipped": skipped, "errors": errors}


__all__ = ["record_rule_signals", "FORWARD_RULES", "RULES_DIR"]
