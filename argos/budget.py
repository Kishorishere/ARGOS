"""Token budget — hard daily cap + per-decision ceiling.

Every real LLM call (cache hits excluded) is appended to
`logs/token_spend/<YYYY-MM-DD>.jsonl`, so the daily total covers live
runs, unsaved runs and backtests alike — not just persisted live journals.

Enforcement:
  * `check_before_call(...)` — called by FallbackLLM before each provider
    call; raises BudgetExceeded when today's spend ≥ DAILY_TOKEN_BUDGET or
    this decision's spend ≥ PER_DECISION_TOKEN_CAP. The node's own error
    handling turns that into a journalled error instead of a crash.
  * `estimate_decision_tokens()` + `remaining_today()` — the API refuses an
    Analyze request up front (HTTP 429) when the estimate won't fit.

Env:
  DAILY_TOKEN_BUDGET      default 100000   (0 or negative → unlimited)
  PER_DECISION_TOKEN_CAP  default 25000    (0 or negative → unlimited)
  ARGOS_SPEND_LOG_DISABLED=1               (tests)
"""
from __future__ import annotations

import json
import os
import statistics
import threading
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SPEND_DIR = REPO_ROOT / "logs" / "token_spend"
# Used until ≥3 live runs exist under the current token config (see
# model_router.TOKEN_CONFIG_VERSION). Pre-change live runs had a median of
# ~43k; the rule-based technicals/risk arms, memo and output caps target
# well under the 25k per-decision cap. Replace with measured medians as soon
# as they exist (that is what estimate_decision_tokens does automatically).
DEFAULT_ESTIMATE = 15_000
_lock = threading.Lock()


class BudgetExceeded(RuntimeError):
    """Raised before an LLM call that would exceed a token budget."""


def daily_budget() -> int:
    return int(os.environ.get("DAILY_TOKEN_BUDGET", "100000") or 0)


def per_decision_cap() -> int:
    return int(os.environ.get("PER_DECISION_TOKEN_CAP", "25000") or 0)


def _today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _disabled() -> bool:
    return os.environ.get("ARGOS_SPEND_LOG_DISABLED", "").strip() in ("1", "true", "yes")


def _path(day: str) -> Path:
    return SPEND_DIR / f"{day}.jsonl"


def log_spend(agent: str, label: str, input_tokens: int, output_tokens: int) -> None:
    if _disabled():
        return
    row = {"ts": datetime.now().isoformat(timespec="seconds"), "agent": agent,
           "label": label, "input_tokens": int(input_tokens or 0),
           "output_tokens": int(output_tokens or 0)}
    row["total_tokens"] = row["input_tokens"] + row["output_tokens"]
    with _lock:
        SPEND_DIR.mkdir(parents=True, exist_ok=True)
        with open(_path(_today()), "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")


def spend_on(day: str) -> dict:
    p = _path(day)
    inp = out = calls = 0
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            inp += int(r.get("input_tokens") or 0)
            out += int(r.get("output_tokens") or 0)
            calls += 1
    return {"input_tokens": inp, "output_tokens": out,
            "total_tokens": inp + out, "calls": calls}


def used_today() -> int:
    return spend_on(_today())["total_tokens"]


def remaining_today() -> int | None:
    b = daily_budget()
    if b <= 0:
        return None
    return max(0, b - used_today())


def check_before_call(agent: str) -> None:
    if _disabled():
        return
    b = daily_budget()
    if b > 0:
        used = used_today()
        if used >= b:
            raise BudgetExceeded(
                f"daily token budget exhausted ({used}/{b}) — refusing {agent} call")
    cap = per_decision_cap()
    if cap > 0:
        from argos.token_usage import totals
        spent = totals()["total_tokens"]
        if spent >= cap:
            raise BudgetExceeded(
                f"per-decision token cap reached ({spent}/{cap}) — refusing {agent} call")


def preflight(what: str = "committee run") -> dict:
    """Refuse to START a multi-call run that the remaining daily budget can't
    cover. Mid-run enforcement (check_before_call) stops a run half-way and
    throws away the tokens already spent; checking up front wastes nothing.
    Returns {"estimate_tokens", "remaining_tokens"}; raises BudgetExceeded."""
    est = estimate_decision_tokens()["estimate_tokens"]
    rem = remaining_today()
    if not _disabled() and rem is not None and rem < est:
        raise BudgetExceeded(f"{what} needs ~{est} tokens, only {rem} left today "
                             f"(DAILY_TOKEN_BUDGET={daily_budget()})")
    return {"estimate_tokens": est, "remaining_tokens": rem}


def estimate_decision_tokens(lookback_days: int = 14) -> dict:
    """Median tokens of recent convened decisions (from the spend logs,
    grouped by decision via the journals is overkill — we use recent live
    journal totals when present, else a default)."""
    totals: list[int] = []
    try:
        from argos.model_router import TOKEN_CONFIG_VERSION as want
    except Exception:  # noqa: BLE001
        want = None
    live = REPO_ROOT / "logs" / "decisions" / "live"
    if live.exists():
        files = sorted(live.rglob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
        for fp in files[:60]:
            try:
                for line in fp.read_text(encoding="utf-8").splitlines():
                    rec = json.loads(line)
                    ver = (((rec.get("run_config") or {}).get("token_config")) or {}).get("version")
                    if want is not None and ver != want:
                        continue      # made under an older (costlier) configuration
                    t = int(((rec.get("token_usage") or {}).get("totals") or {}).get("total_tokens") or 0)
                    if t > 0:
                        totals.append(t)
            except (OSError, json.JSONDecodeError, ValueError):
                continue
            if len(totals) >= 20:
                break
    if len(totals) >= 3:
        return {"estimate_tokens": int(statistics.median(totals)),
                "basis": f"median of {len(totals)} recent live runs (token config v{want})"}
    return {"estimate_tokens": DEFAULT_ESTIMATE, "basis": "default (too few recent live runs)"}


__all__ = ["BudgetExceeded", "daily_budget", "per_decision_cap", "log_spend",
           "spend_on", "used_today", "remaining_today", "check_before_call",
           "estimate_decision_tokens"]
