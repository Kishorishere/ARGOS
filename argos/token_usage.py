"""Per-decision token usage tracking.

Design: a per-decision counter (ContextVar-held, lock-protected) keyed on
`agent/model_label`. The graph driver
calls `start_decision()` before `graph.invoke()`; each LLM call attaches a
`TokenCapture` callback that records `(input_tokens, output_tokens)` on
`on_llm_end`; `snapshot()` returns the aggregated usage for journalling.

Why callbacks instead of `with_structured_output(..., include_raw=True)`:
some fallback providers (OpenRouter free tier, older Gemini wrappers) don't
pass `include_raw` through cleanly. A callback is universal across langchain
chat models.
"""

from __future__ import annotations

import contextvars
import logging
import threading
from collections import defaultdict
from typing import Any

logger = logging.getLogger(__name__)

# Why a ContextVar and not threading.local: LangGraph runs the three
# analysts in parallel worker threads. A thread-local bucket set in the
# caller thread is invisible there, so every analyst's tokens were
# silently dropped from the journal (and from the cost chip). LangChain's
# executor copies the caller's contextvars into worker threads; the copied
# context points at the SAME mutable bucket, so workers write into it.
_bucket_var: contextvars.ContextVar["_Bucket | None"] = contextvars.ContextVar(
    "argos_token_bucket", default=None)


def _empty_row() -> dict:
    return {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "calls": 0}


class _Bucket:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.rows: dict[str, dict] = defaultdict(_empty_row)


# Fallback when no decision was started (ad-hoc calls / tests).
_global_bucket = _Bucket()


def _ensure_bucket() -> _Bucket:
    b = _bucket_var.get()
    return b if b is not None else _global_bucket


def start_decision() -> None:
    """Start a fresh per-decision counter. Call before each `graph.invoke()`
    / `graph.stream()` in the thread that will later call `snapshot()`."""
    _bucket_var.set(_Bucket())


def record(agent: str, label: str, input_tokens: int, output_tokens: int) -> None:
    b = _ensure_bucket()
    with b.lock:
        row = b.rows[f"{agent}/{label}"]
        row["input_tokens"] += int(input_tokens or 0)
        row["output_tokens"] += int(output_tokens or 0)
        row["total_tokens"] += int((input_tokens or 0) + (output_tokens or 0))
        row["calls"] += 1
    try:  # daily spend log (feeds the hard daily budget)
        from argos.budget import log_spend
        log_spend(agent, label, input_tokens, output_tokens)
    except Exception as e:  # noqa: BLE001
        logger.debug("spend log failed: %s", e)


def snapshot() -> dict:
    """Return a plain-dict snapshot of this decision's token usage.

    Shape: {"<agent>/<label>": {input_tokens, output_tokens, total_tokens, calls}, ...}
    """
    b = _ensure_bucket()
    with b.lock:
        return {k: dict(v) for k, v in b.rows.items()}


def totals() -> dict:
    """Aggregate across all agents in the current decision."""
    s = snapshot()
    inp = sum(v["input_tokens"] for v in s.values())
    out = sum(v["output_tokens"] for v in s.values())
    calls = sum(v["calls"] for v in s.values())
    return {"input_tokens": inp, "output_tokens": out,
            "total_tokens": inp + out, "calls": calls}


# ── LangChain callback ─────────────────────────────────────────────────────

try:
    from langchain_core.callbacks import BaseCallbackHandler
except ImportError:  # pragma: no cover
    BaseCallbackHandler = object  # type: ignore[misc,assignment]


class TokenCapture(BaseCallbackHandler):  # type: ignore[misc]
    """Attached per-invoke to the underlying LLM. Pulls usage_metadata off
    the AIMessage returned by `on_llm_end`."""

    def __init__(self, agent: str, label: str):
        self.agent = agent
        self.label = label

    def on_llm_end(self, response: Any, **kwargs) -> None:  # type: ignore[override]
        try:
            total_in = 0
            total_out = 0
            for gen_list in getattr(response, "generations", []) or []:
                for gen in gen_list:
                    # ChatGeneration carries .message, LLMResult generation does not.
                    msg = getattr(gen, "message", None)
                    um = getattr(msg, "usage_metadata", None) if msg else None
                    if um:
                        total_in += int(um.get("input_tokens", 0) or 0)
                        total_out += int(um.get("output_tokens", 0) or 0)
                        continue
                    # Fallback: look in generation_info -> token_usage
                    gi = getattr(gen, "generation_info", None) or {}
                    tu = gi.get("token_usage") or {}
                    if tu:
                        total_in += int(tu.get("prompt_tokens", 0) or 0)
                        total_out += int(tu.get("completion_tokens", 0) or 0)
            # Also check llm_output (OpenAI historically puts totals here)
            llm_out = getattr(response, "llm_output", None) or {}
            if not total_in and not total_out and llm_out.get("token_usage"):
                tu = llm_out["token_usage"]
                total_in = int(tu.get("prompt_tokens", 0) or 0)
                total_out = int(tu.get("completion_tokens", 0) or 0)
            if total_in or total_out:
                record(self.agent, self.label, total_in, total_out)
        except Exception as e:  # noqa: BLE001
            logger.debug("TokenCapture.on_llm_end failed: %s", e)
