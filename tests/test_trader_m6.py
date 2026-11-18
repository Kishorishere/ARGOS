"""M6 weekly review math (offline)."""
from __future__ import annotations

from datetime import date

import pytest


def _closed(ticker, entry, stop, exit_, qty=10, entry_date="2026-11-16", exit_date="2026-11-18",
            reason="target", kind="real", fees=0.0, history=None):
    risk = qty * (entry - stop)
    pnl = (exit_ - entry) * qty - fees
    return {"ticker": ticker, "kind": kind, "status": "closed", "qty": qty, "entry_price": entry,
            "initial_stop": stop, "stop": stop, "entry_date": entry_date, "exit_date": exit_date,
            "exit_price": exit_, "exit_reason": reason, "fees": fees, "time_stop_bars": 20,
            "stop_history": history or [], "realized_pnl": pnl, "realized_r": pnl / risk}


def test_trade_stats_expectancy_and_profit_factor():
    from argos.review import _trade_stats
    cs = [_closed("A", 100, 95, 110),            # +2R, +100
          _closed("B", 50, 48, 47, reason="stop"),  # −1.5R, −30
          _closed("C", 20, 19, 21)]               # +1R, +10
    s = _trade_stats(cs)
    assert s["n"] == 3 and s["win_rate"] == pytest.approx(2 / 3)
    assert s["expectancy_r"] == pytest.approx((2 - 1.5 + 1) / 3)
    assert s["total_r"] == pytest.approx(1.5)
    assert s["profit_factor"] == pytest.approx(110 / 30)
    assert s["exit_reasons"] == {"target": 2, "stop": 1}
    assert s["avg_hold_sessions"] == pytest.approx(2)


def test_week_window_and_discipline_flags():
    from argos.review import _discipline, week_window
    assert week_window(date(2026, 11, 20)) == ("2026-11-16", "2026-11-20")
    assert week_window(date(2026, 11, 27)) == ("2026-11-23", "2026-11-27")   # Thanksgiving week
    p = _closed("A", 100, 95, 96, reason="manual",
                history=[{"at": "2026-11-17T10:00:00", "stop": 92, "from": 95, "why": "manual LOWER (rule break)"}])
    flags = _discipline([p], "2026-11-16", "2026-11-20")
    assert len(flags) == 1 and "lowered" in flags[0]["issue"]


def test_override_scoring(monkeypatch):
    import pandas as pd
    from argos import ledger, review
    idx = pd.bdate_range("2026-11-02", periods=15)
    closes = pd.Series([100.0] * 5 + [110.0] * 10, index=idx)
    monkeypatch.setattr(ledger, "_prices", lambda t, start: closes)
    rows = [{"ticker": "AAA", "as_of": "2026-11-02", "committee_action": "hold", "user_action": "buy"}]
    s = review.score_overrides(rows)
    assert s["n_scored"] == 1 and s["user_hit_rate"] == 1.0 and s["committee_hit_rate"] == 0.0
    assert s["rows"][0]["fwd_5"] == pytest.approx(0.10)
