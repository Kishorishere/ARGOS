"""Historical-analog API (zero LLM).

  GET /api/analog/{ticker}?k=30&as_of=YYYY-MM-DD

Returns the K nearest past setups for this ticker and what happened next
(argos.analog). The payload carries the engine's own walk-forward
validation (reports/analog/summary.json) so the UI can show, next to the
numbers, whether analogs have demonstrated any predictive value.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query

REPO_ROOT = Path(__file__).resolve().parents[2]
VALIDATION = REPO_ROOT / "reports" / "analog" / "summary.json"

router = APIRouter(prefix="/api/analog", tags=["analog"])


def _validation() -> dict | None:
    try:
        v = json.loads(VALIDATION.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    pooled = v.get("pooled") or {}
    lo, hi = (pooled.get("rank_ic_ci95") or [None, None])[:2]
    informative = lo is not None and lo > 0
    return {
        "source": "reports/analog/summary.json",
        "window": f"{v.get('start')} → {v.get('end')} ({v.get('cadence')})",
        "n": pooled.get("n"), "rank_ic": pooled.get("rank_ic"), "rank_ic_ci95": [lo, hi],
        "hit_rate_strong": pooled.get("hit_rate_strong"),
        "always_up_rate": pooled.get("always_up_rate"),
        "informative": informative,
        "verdict": ("Walk-forward shows predictive information (CI above 0)." if informative else
                    "Walk-forward shows NO demonstrated predictive information (rank-IC CI includes 0) — "
                    "use as historical context / risk range, not as a signal."),
    }


@router.get("/{ticker}")
def analog(ticker: str, k: int = Query(30, ge=5, le=100),
           as_of: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$")) -> dict:
    from argos.analog import find_analogs
    as_of = as_of or datetime.now().strftime("%Y-%m-%d")
    try:
        out = find_analogs(ticker.upper(), as_of, k=k)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"analog failed: {e}") from e
    out["validation"] = _validation()
    return out
