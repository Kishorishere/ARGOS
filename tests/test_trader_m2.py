"""M2: trade plan sizing + warnings (offline)."""
from __future__ import annotations

import pytest


def test_size_shares_risk_rule_and_caps():
    from argos.plan import size_shares
    s = size_shares(10_000, 0.01, entry=100, stop=95, remaining_heat=600, cash=10_000)
    assert s["shares"] == 20 and s["binding"] == "risk" and s["risk_dollars"] == 100
    # heat cap tighter than per-trade risk
    s = size_shares(10_000, 0.01, entry=100, stop=95, remaining_heat=40, cash=10_000)
    assert s["shares"] == 8 and s["binding"] == "heat_cap"
    # no heat left → 0
    assert size_shares(10_000, 0.01, 100, 95, remaining_heat=0, cash=10_000)["shares"] == 0
    # cash binds (tight stop → many shares)
    s = size_shares(10_000, 0.01, entry=100, stop=99.9, remaining_heat=600, cash=2_000)
    assert s["shares"] == 20 and s["binding"] == "cash"
    # sector room binds
    s = size_shares(10_000, 0.01, entry=100, stop=95, remaining_heat=600, cash=10_000, sector_room=500)
    assert s["shares"] == 5 and s["binding"] == "sector"
    with pytest.raises(ValueError):
        size_shares(10_000, 0.01, entry=100, stop=100, remaining_heat=600, cash=10_000)


@pytest.fixture
def offline_plan(monkeypatch):
    import pandas as pd
    from argos import plan
    from argos.data import ohlcv_loader
    from argos.positions import sectors

    days = pd.bdate_range("2026-01-02", periods=260)
    bars = [{"date": d.strftime("%Y-%m-%d"), "open": 100.0, "high": 101.0, "low": 99.0,
             "close": 100.0, "volume": 1_000_000} for d in days]
    monkeypatch.setattr(ohlcv_loader, "load_ohlcv", lambda *a, **k: {"ohlcv": bars})
    monkeypatch.setattr(sectors, "sector_of", lambda t: "Technology")
    monkeypatch.setattr(plan, "_regime", lambda: None)
    book = {"sizing_equity": 10_000, "remaining_risk_budget": 600, "cash_estimate": 10_000,
            "heat": 0.0, "sector_exposure_pct": {}}
    return plan, book, bars[-1]["date"]


def test_plan_levels_and_earnings_inside_hold(offline_plan, monkeypatch):
    from argos.positions.models import Settings
    plan, book, last = offline_plan
    from argos.market_calendar import add_sessions
    monkeypatch.setattr(plan, "next_earnings_date", lambda t, a: add_sessions(last, 5).isoformat())
    p = plan.build_plan("XYZ", Settings(), as_of=last, book=book, open_positions=[])
    assert p["stop"] == pytest.approx(100 - 2 * p["atr"], rel=1e-6)
    assert p["target"] == pytest.approx(100 + 2 * (100 - p["stop"]), rel=1e-6)
    assert p["shares"] == int(100 // (100 - p["stop"]))
    assert p["earnings"]["inside_hold"] is True
    assert p["warnings"][0]["code"] == "earnings_inside_hold"
    assert "not a forecast" in p["edge_note"]


def test_plan_earnings_after_hold_and_overrides(offline_plan, monkeypatch):
    from argos.positions.models import Settings
    plan, book, last = offline_plan
    from argos.market_calendar import add_sessions
    monkeypatch.setattr(plan, "next_earnings_date", lambda t, a: add_sessions(last, 40).isoformat())
    p = plan.build_plan("XYZ", Settings(), as_of=last, entry=100, stop=96, target=112,
                        book=book, open_positions=[{"ticker": "XYZ", "kind": "real", "qty": 3}])
    assert (p["stop"], p["target"], p["shares"]) == (96, 112, 25)
    assert p["earnings"]["inside_hold"] is False
    codes = {w["code"] for w in p["warnings"]}
    assert "already_held" in codes and "earnings_inside_hold" not in codes
    with pytest.raises(ValueError):
        plan.build_plan("XYZ", Settings(), as_of=last, stop=101, book=book, open_positions=[])
