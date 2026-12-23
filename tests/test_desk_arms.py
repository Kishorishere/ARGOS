"""Decision-layer arms (argos/desk_arms.py): defaults are the legacy pipeline,
each switch does only what it says, and the zone rule is the expected-score argmax."""
from __future__ import annotations

import pytest

from argos import desk_arms

ARM_ENV = ("PM_ACTIONS", "RISK_VETO_SCOPE", "RISK_HOLD", "PM_BANDS", "PM_DECISION_RULE",
           "BRAIN_KRONOS", "BRAIN_FUND", "BRAIN_NEWS", "COMMITTEE_GATE", "PM_ZONE_PRIOR", "FORECAST_BAND",
           "DEBATE_EVIDENCE", "CARD_LEAN")


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for k in ARM_ENV:
        monkeypatch.delenv(k, raising=False)


def test_defaults_are_legacy():
    assert desk_arms.arm_signature() == {"pm_actions": "long_only", "risk_veto_scope": "panel",
                                         "risk_hold": "settings", "pm_bands": None, "pm_decision_rule": "llm",
                                         "brain_kronos": "legacy", "brain_fund": "legacy",
                                         "brain_news": "legacy", "committee_gate": "legacy",
                                         "pm_zone_prior": "none", "forecast_band": "legacy",
                                         "debate_evidence": "legacy", "card_lean": "rose",
                                         "desk_style": "legacy", "trader_pm": "llm"}


def test_risk_hold_horizon_shortens_plan_hold(monkeypatch):
    from argos import plan as plan_mod
    from argos.nodes import risk_manager as rm
    seen = []
    monkeypatch.setattr(plan_mod, "build_plan",
                        lambda t, s, **k: seen.append(s.time_stop_bars) or {"shares": 5, "notional": 400.0, "warnings": []})
    st = {"ticker": "RKLB", "as_of_date": "2026-06-01", "horizon_days": 5}
    rm._rules_verdict(st)
    monkeypatch.setenv("RISK_HOLD", "horizon")
    v = rm._rules_verdict(st)
    assert seen == [20, 5] and v["plan_hold_bars"] == 5


def test_zone_rule_needs_bands(monkeypatch):
    monkeypatch.setenv("PM_DECISION_RULE", "zone_bayes")
    assert desk_arms.pm_decision_rule() == "llm"
    monkeypatch.setenv("PM_BANDS", "default_swing")
    assert desk_arms.pm_decision_rule() == "zone_bayes"


@pytest.mark.parametrize("probs,long_short,want", [
    # buy beats hold iff p_up > p_flat + p_gray_down
    ({"p_up": .45, "p_gray_up": .2, "p_flat": .2, "p_gray_down": .1, "p_down": .05}, True, "buy"),
    ({"p_up": .25, "p_gray_up": .25, "p_flat": .3, "p_gray_down": .1, "p_down": .1}, True, "hold"),
    ({"p_up": .05, "p_gray_up": .1, "p_flat": .15, "p_gray_down": .2, "p_down": .5}, True, "sell"),
    ({"p_up": .05, "p_gray_up": .1, "p_flat": .15, "p_gray_down": .2, "p_down": .5}, False, "hold"),
    # exact tie between buy and hold goes to hold
    ({"p_up": .3, "p_gray_up": .2, "p_flat": .2, "p_gray_down": .1, "p_down": .2}, False, "hold"),
    ({"p_up": 0, "p_gray_up": 0, "p_flat": 0, "p_gray_down": 0, "p_down": 0}, True, "hold"),
])
def test_zone_bayes(probs, long_short, want):
    assert desk_arms.zone_bayes(probs, long_short)[0] == want


def test_zone_bayes_normalizes():
    a, d = desk_arms.zone_bayes({"p_up": 9, "p_gray_up": 2, "p_flat": 2, "p_gray_down": 1, "p_down": 1}, True)
    assert a == "buy" and d["probs_sum_raw"] == 15 and sum(d["probs_normalized"].values()) == pytest.approx(1)


def test_bands_block_uses_profile_for_horizon():
    text, meta = desk_arms.bands_block("default_swing", 5, long_short=True)
    assert meta["horizon"] == "1w" and meta["hold_band_pct"] == 2 and meta["critical_pct"] == 5
    assert ">= +5.0%" in text and "open a short" in text
    _, m1 = desk_arms.bands_block("default_swing", 1, long_short=False)
    assert m1["horizon"] == "1d"


# ── portfolio manager wiring ────────────────────────────────────────────────

class _PMLLM:
    def __init__(self, action, zones=None):
        self.action, self.zones, self.seen = action, zones, {}

    def with_structured_output(self, schema):
        self.seen["schema"] = schema
        return self

    def invoke(self, messages):
        self.seen["user"] = messages[1][1]
        kw = dict(action=self.action, confidence=0.6, position_size=0.1, rationale="r")
        if self.zones is not None:
            kw["zone_probs"] = self.zones
        return self.seen["schema"](**kw)


def _pm_state():
    return {"ticker": "RKLB", "as_of_date": "2026-06-01", "horizon_days": 5,
            "technicals_signal": {"signal": "bearish", "confidence": 0.6, "reasoning": "x",
                                  "indicator_snapshot": {"net_bias_score": -2.0,
                                                         "volatility": {"atr_pct": 5.0, "realized_vol_20d_ann": 80.0}}},
            "bull_argument": {"position": "buy", "confidence": 0.4}, "bear_argument": {"position": "sell", "confidence": 0.7},
            "judge_verdict": {"winner": "B", "winner_side": "bear", "confidence": 0.7},
            "risk_verdict": {"veto": False, "max_position_size": 0.1, "reasoning": "ok"},
            "kronos_forecast": {"direction_score": -0.5}}


def _run_pm(monkeypatch, llm, **extra_state):
    from argos.nodes import portfolio_manager as pm
    monkeypatch.setattr(pm, "get_llm", lambda a: llm)
    monkeypatch.setattr(pm, "hard_reject", lambda t: None)
    return pm.portfolio_manager_node({**_pm_state(), **extra_state})["final_decision"]


def test_pm_legacy_prompt_and_schema_unchanged(monkeypatch):
    from argos.schemas import FinalDecision
    llm = _PMLLM("hold")
    fd = _run_pm(monkeypatch, llm)
    assert llm.seen["schema"] is FinalDecision
    assert "DO NOT output 'sell'" in llm.seen["user"]
    assert "Advisory risk flags" not in llm.seen["user"] and "Trader's bands" not in llm.seen["user"]
    assert fd["arm"]["pm_actions"] == "long_only" and "decision_trace" not in fd


def test_pm_under_kronos_hint_sees_the_record_not_an_instruction(monkeypatch):
    kt = {"swing_pct": -8.0, "sigma5_pct": 4.5, "z": -1.78, "tier": "strong", "score": -1.0, "cuts": [0.25, 0.75]}
    seen = {}
    for mode in ("tier", "hint"):
        monkeypatch.setenv("BRAIN_KRONOS", mode)
        llm = _PMLLM("hold")
        _run_pm(monkeypatch, llm, kronos_forecast={"swing_horizon_pct": -8.0, "direction_score": -0.5, "tier": kt})
        seen[mode] = llm.seen["user"]
    assert "primary directional input" in seen["tier"]
    assert "primary directional input" not in seen["hint"] and "tiebreaker at most" in seen["hint"]
    assert "936 forecasts" in seen["hint"] and "-1.78 times" in seen["hint"]


def test_pm_long_short_allows_sell(monkeypatch):
    monkeypatch.setenv("PM_ACTIONS", "long_short")
    llm = _PMLLM("sell")
    fd = _run_pm(monkeypatch, llm)
    assert "open a SHORT" in llm.seen["user"] and fd["action"] == "sell"


def test_pm_zone_rule_overrides_llm_and_journals_both(monkeypatch):
    from argos.schemas import FinalDecisionZones
    monkeypatch.setenv("PM_ACTIONS", "long_short")
    monkeypatch.setenv("PM_BANDS", "default_swing")
    monkeypatch.setenv("PM_DECISION_RULE", "zone_bayes")
    zones = {"p_up": .05, "p_gray_up": .1, "p_flat": .15, "p_gray_down": .2, "p_down": .5}
    llm = _PMLLM("hold", zones)
    fd = _run_pm(monkeypatch, llm)
    assert llm.seen["schema"] is FinalDecisionZones and "Trader's bands" in llm.seen["user"]
    tr = fd["decision_trace"]
    assert fd["action"] == "sell" and tr["action_llm"] == "hold" and tr["action_rule"] == "sell"
    assert tr["bands"]["horizon"] == "1w"


PRIOR = {"p_up": 0.3333, "p_gray_up": 0.1667, "p_flat": 0.1, "p_gray_down": 0.1333, "p_down": 0.2667}
MOVE_SIZE = {"horizon": "1w", "zone_prior": PRIOR, "p_up": 0.5, "p_dn": 0.4, "p_big": 0.6, "gate_open": True}


def test_bands_block_with_a_prior_starts_from_the_measured_numbers():
    legacy, _ = desk_arms.bands_block("default_swing", 5, long_short=True)
    assert "Do not just copy any single forecast." in legacy and "Measured starting point" not in legacy
    text, _ = desk_arms.bands_block("default_swing", 5, long_short=True, prior=PRIOR)
    assert "UP 33%" in text and "GRAY+ 17%" in text and "FLAT 10%" in text and "GRAY- 13%" in text and "DOWN 27%" in text
    assert "Do not just copy any single forecast." not in text


def test_pm_starts_from_the_measured_zone_prior_and_journals_it(monkeypatch):
    monkeypatch.setenv("PM_ACTIONS", "long_short")
    monkeypatch.setenv("PM_BANDS", "default_swing")
    monkeypatch.setenv("PM_ZONE_PRIOR", "move_size")
    llm = _PMLLM("hold", PRIOR)
    fd = _run_pm(monkeypatch, llm, move_size=MOVE_SIZE)
    assert "Measured starting point" in llm.seen["user"] and "UP 33%" in llm.seen["user"]
    assert fd["decision_trace"]["zone_prior"] == PRIOR and fd["arm"]["pm_zone_prior"] == "move_size"


def test_pm_ignores_the_prior_when_switched_off_or_for_another_horizon(monkeypatch):
    monkeypatch.setenv("PM_BANDS", "default_swing")
    llm = _PMLLM("hold", PRIOR)
    fd = _run_pm(monkeypatch, llm, move_size=MOVE_SIZE)
    assert "Measured starting point" not in llm.seen["user"] and "zone_prior" not in fd["decision_trace"]
    monkeypatch.setenv("PM_ZONE_PRIOR", "move_size")
    _run_pm(monkeypatch, llm, move_size=MOVE_SIZE, horizon_days=21)      # a 1-month decision, a 1-week forecast
    assert "Measured starting point" not in llm.seen["user"]


# ── risk manager wiring ─────────────────────────────────────────────────────

def _votes_all_soft(state, verdict):
    return [{"name": n, "veto": True} for n in ("debate_mixed", "vol_ambiguity", "market_breadth", "sector_cap")] + \
           [{"name": "corporate_action_nearby", "veto": False}]


def test_risk_hard_scope_turns_panel_into_advisory(monkeypatch):
    from argos.nodes import risk_manager as rm
    monkeypatch.setattr(rm, "_compute_rule_votes", _votes_all_soft)
    st = {"ticker": "RKLB", "as_of_date": "2026-06-01"}
    panel = rm._finalize(st, {"veto": False, "max_position_size": 0.05, "mode": "rules"}, False, {})["risk_verdict"]
    assert panel["veto"] is True and panel["max_position_size"] == 0.0 and "advisory_votes" not in panel
    monkeypatch.setenv("RISK_VETO_SCOPE", "hard")
    hard = rm._finalize(st, {"veto": False, "max_position_size": 0.05, "mode": "rules"}, False, {})["risk_verdict"]
    assert hard["veto"] is False and hard["max_position_size"] == 0.05
    assert hard["panel_veto_would_have_been"] is True and len(hard["advisory_votes"]) == 4


def test_risk_hard_scope_keeps_corporate_action_veto(monkeypatch):
    from argos.nodes import risk_manager as rm
    monkeypatch.setenv("RISK_VETO_SCOPE", "hard")
    monkeypatch.setattr(rm, "_compute_rule_votes",
                        lambda s, v: [{"name": "corporate_action_nearby", "veto": True}])
    rv = rm._finalize({"ticker": "X", "as_of_date": "2026-06-01"},
                      {"veto": False, "max_position_size": 0.05, "mode": "rules"}, False, {})["risk_verdict"]
    assert rv["veto"] is True



def test_card_lean_switch(monkeypatch):
    assert desk_arms.card_lean() == "rose"
    monkeypatch.setenv("CARD_LEAN", "band")
    assert desk_arms.card_lean() == "band" and desk_arms.arm_signature()["card_lean"] == "band"
