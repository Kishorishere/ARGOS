"""Rule strategies API (zero LLM).

  GET /api/strategies/summary            reports/rules/summary.json (IS/OOS, CIs, verdicts, OOS curves)
  GET /api/strategies/signals?tickers=   today's rule state per ticker (watchlist by default),
                                         with each rule's OOS verdict alongside
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

REPO_ROOT = Path(__file__).resolve().parents[2]
SUMMARY = REPO_ROOT / "reports" / "rules" / "summary.json"

router = APIRouter(prefix="/api/strategies", tags=["strategies"])


def _summary() -> dict:
    try:
        return json.loads(SUMMARY.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise HTTPException(status_code=404, detail="no rules report yet — run scripts/backtest_rules.py") from e


@router.get("/summary")
def summary(curves: bool = True) -> dict:
    s = _summary()
    if not curves:
        s.pop("oos_curves_weekly", None)
    return s


@router.get("/signals")
def signals(tickers: Optional[str] = Query(None, description="comma-separated; default watchlist")) -> dict:
    from argos.brief import watchlist
    from argos.data.ohlcv_loader import _history_frames
    from argos.strategies.forward import FORWARD_RULES
    from argos.strategies.rules import today_signal

    tl = [t.strip().upper() for t in tickers.split(",")] if tickers else watchlist()
    frames = _history_frames(tl)
    verdicts = {}
    try:
        verdicts = _summary().get("verdicts_oos") or {}
    except HTTPException:
        pass
    out = []
    for t in tl:
        df = frames.get(t)
        if df is None or df.empty or len(df) < 260:
            out.append({"ticker": t, "error": "not enough history", "signals": []})
            continue
        df = df.dropna(subset=["Open", "High", "Low", "Close"])
        out.append({"ticker": t, "signals": [today_signal(df, r) for r in FORWARD_RULES]})
    return {"tickers": out, "rule_verdicts_oos": verdicts,
            "note": "Rule state after the last completed session. These are mechanical rule positions "
                    "tested out-of-sample in reports/rules — none beat buy-and-hold on Sharpe there."}
