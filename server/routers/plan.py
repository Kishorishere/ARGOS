"""Trade plan API (zero LLM).

  GET /api/plan/{ticker}?as_of=&entry=&stop=&target=

Entry/stop/target overrides let the user drag levels on the card; sizing
re-computes against the current real book (heat cap, cash, sector cap).
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query

router = APIRouter(prefix="/api/plan", tags=["plan"])


@router.get("/{ticker}")
def plan(ticker: str,
         as_of: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
         entry: Optional[float] = Query(None, gt=0),
         stop: Optional[float] = Query(None, gt=0),
         target: Optional[float] = Query(None, gt=0)) -> dict:
    from argos.plan import build_plan
    from argos.positions.service import get_settings
    try:
        return build_plan(ticker, get_settings(), as_of=as_of, entry=entry, stop=stop, target=target)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"plan failed: {e}") from e
