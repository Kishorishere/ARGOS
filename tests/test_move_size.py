"""Move-size forecast as a desk input (BRAIN_V3_INVESTIGATION.md, change 4.3)."""
import pandas as pd
import pytest

from argos.desk_arms import ZONES, zone_bayes
from argos.learn import move_size as ms

TABLE = pd.DataFrame({
    "ticker": ["AAA"] * 3, "date": pd.to_datetime(["2026-06-01", "2026-06-08", "2026-06-15"]),
    "p_up": [0.30, 0.50, 0.10], "p_dn": [0.20, 0.40, 0.10], "p_big": [0.10, 0.60, 0.02]})
CALM = {"p_up": 0.30, "p_dn": 0.20, "p_big": 0.10}
MOVING_UP = {"p_up": 0.50, "p_dn": 0.40, "p_big": 0.60}
MOVING_DOWN = {"p_up": 0.40, "p_dn": 0.50, "p_big": 0.60}


def test_lookup_takes_the_last_forecast_at_or_before_the_decision_date():
    assert ms.lookup("AAA", "2026-06-08", table=TABLE)["p_up"] == 0.50
    mid_week = ms.lookup("AAA", "2026-06-10", table=TABLE)
    assert mid_week["as_of"] == "2026-06-08" and mid_week["p_up"] == 0.50   # never next Monday's
    assert ms.lookup("AAA", "2026-05-29", table=TABLE) is None              # before the first forecast
    assert ms.lookup("AAA", "2026-06-25", table=TABLE) is None              # stale: more than 6 days old
    assert ms.lookup("ZZZ", "2026-06-08", table=TABLE) is None              # stock not covered


def test_gate_opens_only_when_a_55_percent_direction_call_would_beat_hold():
    assert ms.gate_open(MOVING_UP)        # 0.55 * 0.90 = 0.495 > 1 - 0.60
    assert not ms.gate_open(CALM)         # 0.55 * 0.50 = 0.275 < 1 - 0.10


def test_zero_token_rule_holds_outside_the_gate_and_trades_the_larger_side_inside():
    assert ms.rule_action(CALM) == "hold"
    assert ms.rule_action(MOVING_UP) == "buy"
    assert ms.rule_action(MOVING_DOWN) == "sell"


def test_zone_prior_is_a_distribution_consistent_with_the_three_probabilities():
    z = ms.zone_prior({"p_up": 0.50, "p_dn": 0.30, "p_big": 0.40})
    assert set(z) == set(ZONES) and sum(z.values()) == pytest.approx(1.0) and min(z.values()) >= 0
    assert z["p_up"] + z["p_gray_up"] == pytest.approx(0.50)        # a BUY is scored right this often
    assert z["p_down"] + z["p_gray_down"] == pytest.approx(0.30)    # a SELL is scored right this often
    assert z["p_up"] + z["p_down"] == pytest.approx(0.40)           # a HOLD is scored wrong this often
    assert z["p_flat"] == pytest.approx(0.20)


def test_zone_prior_repairs_three_model_outputs_that_do_not_add_up():
    z = ms.zone_prior({"p_up": 0.70, "p_dn": 0.50, "p_big": 0.95})
    assert sum(z.values()) == pytest.approx(1.0) and min(z.values()) >= 0


def test_the_bayes_rule_on_the_prior_is_the_most_probable_scored_right_action():
    assert zone_bayes(ms.zone_prior({"p_up": 0.50, "p_dn": 0.30, "p_big": 0.60}), long_short=True)[0] == "buy"
    assert zone_bayes(ms.zone_prior(CALM), long_short=True)[0] == "hold"


def test_forecast_packs_what_the_gate_the_pm_and_the_journal_need():
    f = ms.forecast("AAA", "2026-06-08", table=TABLE)
    assert f["gate_open"] is True and f["rule_action"] == "buy" and f["horizon"] == "1w"
    assert f["as_of"] == "2026-06-08" and (f["p_up"], f["p_dn"], f["p_big"]) == (0.50, 0.40, 0.60)
    assert set(f["zone_prior"]) == set(ZONES) and "0.55" in f["gate_rule"]
    assert ms.forecast("ZZZ", "2026-06-08", table=TABLE) is None


def test_missing_table_means_no_forecast_not_a_crash(tmp_path, monkeypatch):
    monkeypatch.setenv("MOVE_SIZE_TABLE", str(tmp_path / "nothing_here.pkl"))
    ms.load_table.cache_clear()
    assert ms.forecast("AAA", "2026-06-08") is None
    ms.load_table.cache_clear()


# ── wiring: committee gate, journal labels, forecast band ───────────────────

@pytest.fixture
def table(monkeypatch):
    monkeypatch.setattr(ms, "load_table", lambda horizon="1w": TABLE)
    for k in ("COMMITTEE_GATE", "PM_ZONE_PRIOR", "FORECAST_BAND"):
        monkeypatch.delenv(k, raising=False)


def _state(**kw):
    return {"ticker": "AAA", "as_of_date": "2026-06-01", "ohlcv_window": {}, "portfolio_state": {}, **kw}


def test_move_size_gate_skips_the_committee_on_a_calm_week(table, monkeypatch):
    from argos.nodes import pregate
    monkeypatch.setenv("COMMITTEE_GATE", "move_size")
    out = pregate.pregate_node(_state())
    assert out["pregate_verdict"]["proceed"] is False and out["pregate_verdict"]["source"] == "move_size_gate"
    assert "move-size gate closed" in out["pregate_verdict"]["reasons"][0]
    assert out["move_size"]["gate_open"] is False and pregate.should_skip_committee(out) == "skip"
    hold = pregate.pregate_hold(out)
    assert hold["final_decision"]["action"] == "hold" and hold["gate_verdict"]["source"] == "move_size_gate"


def test_move_size_gate_convenes_when_a_big_move_is_likely(table, monkeypatch):
    from argos.nodes import pregate
    monkeypatch.setenv("COMMITTEE_GATE", "move_size")
    out = pregate.pregate_node(_state(as_of_date="2026-06-08"))
    assert out["pregate_verdict"]["proceed"] is True and "move-size gate open" in out["pregate_verdict"]["reasons"][0]


def test_move_size_gate_fails_open_without_a_forecast(table, monkeypatch):
    from argos.nodes import pregate
    monkeypatch.setenv("COMMITTEE_GATE", "move_size")
    out = pregate.pregate_node(_state(ticker="ZZZ"))
    assert out["move_size"] is None and out["pregate_verdict"]["proceed"] is True
    assert "no move-size forecast" in out["pregate_verdict"]["reasons"][0]


def test_a_forced_committee_overrides_a_closed_gate(table, monkeypatch):
    from argos.nodes import pregate
    monkeypatch.setenv("COMMITTEE_GATE", "move_size")
    assert pregate.pregate_node(_state(force_committee=True))["pregate_verdict"]["proceed"] is True


def test_the_forecast_is_journalled_even_when_the_gate_is_not_used(table, monkeypatch):
    from argos.nodes import pregate
    monkeypatch.setenv("PREGATE_ENABLED", "0")
    out = pregate.pregate_node(_state())
    assert out["pregate_verdict"]["proceed"] is True and out["pregate_verdict"]["source"] == "pregate"
    assert out["move_size"]["gate_open"] is False and out["move_size"]["rule_action"] == "hold"


def test_journal_labels_the_two_kinds_of_hold():
    from argos.journal import build_record
    calm, moving = ms.forecast("AAA", "2026-06-01", table=TABLE), ms.forecast("AAA", "2026-06-08", table=TABLE)

    def rec(action, f):
        return build_record("AAA", "2026-06-01", {"final_decision": {"action": action}, "move_size": f}, {}, 0.0, "test")
    assert rec("hold", calm)["hold_kind"] == "calm" and rec("hold", moving)["hold_kind"] == "no_view"
    assert rec("buy", moving)["hold_kind"] is None and rec("hold", None)["hold_kind"] is None
    assert rec("hold", calm)["move_size"]["p_big"] == 0.10


def test_calibrated_band_is_narrower_and_the_legacy_band_is_unchanged(monkeypatch):
    from argos.nodes import forecast as fc
    snap = {"net_bias_score": 1.0}
    monkeypatch.delenv("FORECAST_BAND", raising=False)
    legacy = fc._forecast_1w(snap, {}, 2.0)
    assert legacy.p90_return_pct - legacy.p10_return_pct == pytest.approx(2 * 1.2 * 2.0 * 5 ** 0.5, abs=2e-3)
    monkeypatch.setenv("FORECAST_BAND", "calibrated")
    for f, bars in ((fc._forecast_1d(snap, {}, 2.0), 1), (fc._forecast_1w(snap, {}, 2.0), 5), (fc._forecast_1m(snap, {}, 2.0), 21)):
        assert f.p90_return_pct - f.p10_return_pct == pytest.approx(2 * 0.9 * 2.0 * bars ** 0.5, abs=2e-3)


def test_closed_gate_ends_the_run_in_a_calm_hold_before_any_analyst(table, monkeypatch):
    from argos.graph import compile_graph, create_initial_state
    from argos.journal import build_record
    monkeypatch.setenv("COMMITTEE_GATE", "move_size")
    final = compile_graph().invoke(create_initial_state("AAA", "2026-06-01"))
    assert final["final_decision"]["action"] == "hold" and final["move_size"]["gate_open"] is False
    assert final.get("fundamentals_signal") is None and final.get("bull_argument") is None   # nobody was called
    rec = build_record("AAA", "2026-06-01", final, {}, 0.0, "test")
    assert rec["hold_kind"] == "calm" and rec["gate_verdict"]["source"] == "move_size_gate"
