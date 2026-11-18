"""Forward-test ledger API (zero LLM).

  GET  /api/ledger/summary   — cached scores; kicks a background re-score if stale
  POST /api/ledger/score     — re-score now (fetches realized prices) and return

See argos.ledger for the scoring rules.
"""
from __future__ import annotations

import threading

from fastapi import APIRouter

router = APIRouter(prefix="/api/ledger", tags=["ledger"])
_bg_lock = threading.Lock()
_bg_running = False


def _bg_score() -> None:
    global _bg_running
    from argos.ledger import score
    try:
        score()
    except Exception:  # noqa: BLE001
        pass
    finally:
        with _bg_lock:
            _bg_running = False


@router.get("/summary")
def ledger_summary() -> dict:
    global _bg_running
    from argos.ledger import is_stale, summary
    if is_stale():
        with _bg_lock:
            if not _bg_running:
                _bg_running = True
                threading.Thread(target=_bg_score, daemon=True).start()
    return summary()


@router.post("/score")
def ledger_score() -> dict:
    from argos.ledger import score
    return score()
