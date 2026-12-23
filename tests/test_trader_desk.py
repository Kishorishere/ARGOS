"""DESK_STYLE=trader: risk flags shrink size but never zero it; HOLD only when
neither side has a positive expected return after costs."""
import pandas as pd
import pytest

from argos import desk_arms


@pytest.fixture
def trader(monkeypatch):
    for k in ("PM_ACTIONS", "RISK_HOLD", "PM_BANDS", "PM_ZONE_PRIOR", "TRADER_PM"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("DESK_STYLE", "trader")


def test_legacy_is_default(monkeypatch):
    monkeypatch.delenv("DESK_STYLE", raising=False)
    assert desk_arms.desk_style() == "legacy"
    assert desk_arms.pm_actions() == "long_only"


def test_trader_turns_on_shorts_horizon_hold_bands_and_prior(trader):
    assert desk_arms.pm_actions() == "long_short"
    assert desk_arms.risk_hold() == "horizon"
    assert desk_arms.pm_bands_profile() == "default_swing"
    assert desk_arms.pm_zone_prior() == "move_size"
    assert desk_arms.arm_signature()["desk_style"] == "trader"


def test_size_shrinks_per_flag_and_never_below_floor():
    assert desk_arms.trader_size(0.2, []) == pytest.approx(0.2)
    assert desk_arms.trader_size(0.2, ["a"]) == pytest.approx(0.15)
    assert desk_arms.trader_size(0.2, list("abcdefgh")) == pytest.approx(0.05)  # floor = 25%
    assert desk_arms.trader_size(0.0, ["a"]) > 0  # no normal size still trades at the floor of the fallback


def test_zone_means_use_only_the_given_history():
    closes = pd.Series([100.0, 110.0, 100.0, 103.0, 100.0, 97.0])  # 1-bar returns +10, -9.1, +3, -2.9, -3
    m = desk_arms.zone_means(closes, bars=1, hold_band=2, critical=5)
    assert m["p_up"] == pytest.approx(10.0)
    assert m["p_down"] == pytest.approx(-100 / 11)
    assert m["p_gray_up"] == pytest.approx(3.0)
    assert m["p_gray_down"] == pytest.approx((-2.9126 - 3.0) / 2, abs=1e-3)
    assert m["p_flat"] == 0.0  # empty zone falls back to its midpoint


def test_action_is_the_side_with_positive_expected_return_after_cost():
    means = {"p_up": 8, "p_gray_up": 3, "p_flat": 0, "p_gray_down": -3, "p_down": -8}
    up = {"p_up": .2, "p_gray_up": .3, "p_flat": .3, "p_gray_down": .1, "p_down": .1}
    a, d = desk_arms.trader_action(up, means, cost_pct=0.1)
    assert a == "buy" and d["expected_return_pct"]["buy"] > 0 and d["p_rise"] == pytest.approx(.5)
    dn = {k: up[m] for k, m in zip(up, reversed(list(up)))}
    assert desk_arms.trader_action(dn, means, cost_pct=0.1)[0] == "sell"
    flat = {"p_up": .1, "p_gray_up": .2, "p_flat": .4, "p_gray_down": .2, "p_down": .1}
    a, d = desk_arms.trader_action(flat, means, cost_pct=0.1)
    assert a == "hold" and max(d["expected_return_pct"].values()) <= 0


def test_risk_never_vetoes_on_flags_and_keeps_a_floor(trader, monkeypatch):
    from argos.nodes import risk_manager as rm
    votes = [{"name": n, "veto": True, "reason": ""} for n in
             ("debate_mixed", "vol_ambiguity", "macro_regime", "market_breadth", "corporate_action_nearby")]
    monkeypatch.setattr(rm, "_compute_rule_votes", lambda s, v: votes)
    out = rm._finalize({"ticker": "X", "as_of_date": "2026-06-01"},
                       {"veto": False, "max_position_size": 0.2, "normal_size": 0.2, "mode": "rules",
                        "plan_flags": ["earnings_inside_hold"], "reasoning": ""},
                       base_veto=False, prompts={})
    v = out["risk_verdict"]
    assert v["veto"] is False
    assert v["max_position_size"] == pytest.approx(0.05)
    assert "earnings_inside_hold" in v["risk_flags"] and "debate_mixed" in v["risk_flags"]


def test_pm_prior_mode_decides_without_an_llm(trader, monkeypatch):
    from argos.nodes import portfolio_manager as pm
    monkeypatch.setenv("TRADER_PM", "prior")
    monkeypatch.setattr(pm, "get_llm", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no LLM in prior mode")))
    monkeypatch.setattr(pm, "hard_reject", lambda t: None)
    monkeypatch.setattr(pm, "_zone_means_for", lambda st, band: {"p_up": 8, "p_gray_up": 3, "p_flat": 0,
                                                                   "p_gray_down": -3, "p_down": -8})
    st = {"ticker": "X", "as_of_date": "2026-06-01", "horizon_days": 5,
          "move_size": {"horizon": "1w", "zone_prior": {"p_up": .05, "p_gray_up": .15, "p_flat": .4,
                                                         "p_gray_down": .25, "p_down": .15}},
          "risk_verdict": {"veto": False, "max_position_size": 0.1},
          "kronos_forecast": {"predicted_move_pct": -1.2}, "judge_verdict": {"winner_side": "bear", "confidence": .6}}
    fd = pm.portfolio_manager_node(st)["final_decision"]
    assert fd["action"] == "sell"
    assert fd["position_size"] == pytest.approx(0.1)
    assert fd["decision_trace"]["rule"] == "trader_expected_return"
    assert "Kronos" in fd["rationale"]
