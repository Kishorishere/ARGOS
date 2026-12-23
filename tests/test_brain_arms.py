"""Brain v2 switches (argos/desk_arms.py, Part J): legacy by default, each
switch changes only its own input."""
from __future__ import annotations

import math

import pytest

from argos import desk_arms


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for k in ("BRAIN_KRONOS", "BRAIN_FUND", "BRAIN_NEWS"):
        monkeypatch.delenv(k, raising=False)


def _closes(daily_pct: float, n: int = 70) -> list[float]:
    # alternating +-daily_pct: log-return sd = daily_pct/100 (approx.)
    c = [100.0]
    for i in range(n):
        c.append(c[-1] * (1 + (daily_pct if i % 2 else -daily_pct) / 100))
    return c


@pytest.mark.parametrize("swing,want", [(0.5, "ignore"), (3.0, "hint"), (-8.0, "strong")])
def test_kronos_tier_is_relative_to_stock_volatility(swing, want):
    kt = desk_arms.kronos_tier({"swing_horizon_pct": swing}, _closes(2.0))  # sigma5 ~ 4.5%
    assert kt["tier"] == want
    assert math.isclose(kt["sigma5_pct"], 2.0 * math.sqrt(5), rel_tol=0.05)
    assert kt["score"] == {"ignore": 0.0, "hint": 0.5, "strong": 1.0}[want] * (1 if swing > 0 else -1)


def test_same_forecast_is_noise_on_a_volatile_stock():
    calm = desk_arms.kronos_tier({"swing_horizon_pct": 5.0}, _closes(1.0))
    wild = desk_arms.kronos_tier({"swing_horizon_pct": 5.0}, _closes(12.0))  # sigma5 ~27% -> z ~0.19
    assert calm["tier"] == "strong" and wild["tier"] == "ignore"


def test_kronos_tier_needs_data():
    assert desk_arms.kronos_tier(None, _closes(2.0)) is None
    assert desk_arms.kronos_tier({"swing_horizon_pct": 3.0}, [100.0] * 5) is None


def _fund_state(as_of: str, horizon: int = 5) -> dict:
    return {"ticker": "CRWD", "as_of_date": as_of, "horizon_days": horizon, "ohlcv_window": {"ohlcv": []}}


def _fake_xbrl(monkeypatch, filed: str):
    from argos.fundamentals import us_xbrl
    monkeypatch.setattr(us_xbrl, "point_in_time_fundamentals",
                        lambda *a, **k: {"ok": True, "latest_quarter_filed": filed,
                                         "latest_quarter_end": "2026-04-30"})
    monkeypatch.setattr(us_xbrl, "format_block", lambda f: "[F1] revenue grew")


def test_fund_gate_abstains_without_llm_when_report_is_old(monkeypatch):
    from argos.nodes import fundamentals as fn
    _fake_xbrl(monkeypatch, "2026-06-04")
    monkeypatch.setattr(fn, "get_llm", lambda *a: pytest.fail("LLM must not be called"))
    monkeypatch.setenv("BRAIN_FUND", "horizon_gate")
    out = fn.fundamentals_node(_fund_state("2026-07-13"))
    sig = out["fundamentals_signal"]
    assert sig["confidence"] == 0.0 and sig["data"]["gate"] == {"age_days": 39, "lookback_days": 7}
    assert out["analyst_prompts"]["fundamentals"]["skipped"] == "horizon_gate"


@pytest.mark.parametrize("as_of,horizon", [("2026-06-08", 5), ("2026-07-13", 63)])
def test_fund_gate_lets_fresh_report_or_long_horizon_through(monkeypatch, as_of, horizon):
    from argos.nodes import fundamentals as fn
    _fake_xbrl(monkeypatch, "2026-06-04")
    called = []

    class _LLM:
        def with_structured_output(self, schema):
            return self

        def invoke(self, msgs):
            called.append(1)
            from argos.schemas import AnalystSignal
            return AnalystSignal(signal="bullish", confidence=0.6, key_factors=["[F1]"], reasoning="r")

    monkeypatch.setattr(fn, "get_llm", lambda *a: _LLM())
    monkeypatch.setenv("BRAIN_FUND", "horizon_gate")
    fn.fundamentals_node(_fund_state(as_of, horizon))
    assert called == [1]


def test_move_since_headline_uses_pre_news_close():
    from argos.nodes.sentiment import _headline_block, _move_since
    closes = [("2026-07-08", 100.0), ("2026-07-09", 110.0), ("2026-07-10", 121.0)]
    intraday = {"datetime": "2026-07-09T15:00:00Z", "source": "s", "headline": "h"}
    after_close = {"datetime": "2026-07-09T21:00:00Z", "source": "s", "headline": "h"}
    assert math.isclose(_move_since(intraday, closes), 21.0)
    assert math.isclose(_move_since(after_close, closes), 10.0)
    assert "stock since: +21.0%" in _headline_block([intraday], closes)
    assert "since" not in _headline_block([intraday])  # legacy text unchanged


def test_kronos_replay_reuses_journalled_forecast(monkeypatch, tmp_path):
    import json as _json
    from argos.nodes import technicals as tn
    d = tmp_path / "CRWD"
    d.mkdir()
    (d / "CRWD_2026-08-31.jsonl").write_text(_json.dumps({"kronos_forecast": {"swing_horizon_pct": -8.2}}) + "\n")
    monkeypatch.setenv("KRONOS_REPLAY_ROOT", str(tmp_path))
    fc, err = tn._fetch_kronos_forecast({"ticker": "CRWD", "as_of_date": "2026-08-31"})
    assert err is None and fc["swing_horizon_pct"] == -8.2 and fc["replayed_from"].endswith("CRWD_2026-08-31.jsonl")
    fc, err = tn._fetch_kronos_forecast({"ticker": "CRWD", "as_of_date": "2026-09-07"})
    assert fc is None and err.startswith("kronos_unavailable")  # never a silent stub


def test_kronos_rule_test_rule_and_binomial():
    import sys
    sys.path.insert(0, "scripts")
    from kronos_rule_test import binom_two_sided, rule
    assert rule(None) == "hold" and rule({"tier": "hint", "z": 0.6}) == "hold"
    assert rule({"tier": "strong", "z": 0.9}) == "buy" and rule({"tier": "strong", "z": -1.2}) == "sell"
    assert abs(binom_two_sided(9, 14) - 0.4240) < 1e-3 and binom_two_sided(7, 14) == 1.0


# ── BRAIN_KRONOS=hint (BRAIN_V3_INVESTIGATION.md, change 4.5): Part L was negative ──

BIG = {"swing_horizon_pct": 5.0, "short_horizon_pct": 3.0, "direction_score": 1.0}


def _logit(p: float) -> float:
    return math.log(p / (1 - p))


def test_hint_reads_a_strong_forecast_as_a_hint(monkeypatch):
    read = {}
    for mode in ("legacy", "tier", "hint"):
        monkeypatch.setenv("BRAIN_KRONOS", mode)
        read[mode] = desk_arms.read_kronos({"swing_horizon_pct": -8.0, "direction_score": -1.0}, _closes(2.0))
    assert "tier" not in read["legacy"] and read["legacy"]["direction_score"] == -1.0
    assert read["tier"]["tier"]["tier"] == "strong" and read["tier"]["direction_score"] == -1.0
    assert read["hint"]["tier"]["tier"] == "strong" and read["hint"]["direction_score"] == -0.5
    assert read["hint"]["direction_score_legacy"] == -1.0
    assert desk_arms.read_kronos(None, _closes(2.0)) is None


@pytest.mark.parametrize("horizon", ["1d", "1w", "1m"])
def test_hint_caps_what_kronos_adds_to_each_horizon_of_the_forecast(monkeypatch, horizon):
    from argos.nodes import forecast as fc
    f = {"1d": fc._forecast_1d, "1w": fc._forecast_1w, "1m": fc._forecast_1m}[horizon]
    monkeypatch.setenv("BRAIN_KRONOS", "hint")
    with_k, without = f({}, dict(BIG), 2.0), f({}, {}, 2.0)
    assert _logit(with_k.probability_up) - _logit(without.probability_up) == pytest.approx(desk_arms.KRONOS_HINT_MAX, abs=1e-3)
    monkeypatch.setenv("BRAIN_KRONOS", "legacy")
    assert _logit(f({}, dict(BIG), 2.0).probability_up) - _logit(without.probability_up) > 0.29


def test_hint_centres_the_band_on_zero_instead_of_on_the_forecast(monkeypatch):
    from argos.nodes import forecast as fc
    monkeypatch.setenv("BRAIN_KRONOS", "hint")
    for f in (fc._forecast_1d, fc._forecast_1w):
        h = f({}, dict(BIG), 2.0)
        assert h.p50_return_pct == 0.0 and h.p10_return_pct == -h.p90_return_pct
    monkeypatch.setenv("BRAIN_KRONOS", "legacy")
    assert fc._forecast_1w({}, dict(BIG), 2.0).p50_return_pct == 5.0 and fc._forecast_1d({}, dict(BIG), 2.0).p50_return_pct == 1.5


def test_hint_caps_kronos_in_the_ensemble_too(monkeypatch):
    from argos.ensemble.sources import extract_sources
    st = {"technicals_signal": {"indicator_snapshot": {}}, "kronos_forecast": dict(BIG)}
    kronos = lambda: sum(c.log_odds for c in extract_sources(st, "1w") if c.source.startswith("kronos"))   # noqa: E731
    assert kronos() == pytest.approx(3.9)
    monkeypatch.setenv("BRAIN_KRONOS", "hint")
    assert kronos() == pytest.approx(desk_arms.KRONOS_HINT_MAX)


def test_a_strong_kronos_reading_alone_no_longer_moves_the_desk(monkeypatch):
    from types import SimpleNamespace
    from argos.nodes import forecast as fc
    from argos.nodes.technicals_rules import rule_signal
    flat = SimpleNamespace(composite_bull_score=1.0, composite_bear_score=1.0, net_bias_score=0.0)
    verdict, week = {}, {}
    for mode in ("tier", "hint"):
        monkeypatch.setenv("BRAIN_KRONOS", mode)
        k = desk_arms.read_kronos({"swing_horizon_pct": -8.0, "direction_score": -1.0}, _closes(2.0))
        verdict[mode] = rule_signal(flat, {"score": 0.0}, k)["signal"]
        week[mode] = fc._forecast_1w({}, k, 2.0).direction
    assert verdict == {"tier": "bearish", "hint": "neutral"}
    assert week == {"tier": "down", "hint": "flat"}


def test_debaters_under_hint_see_the_record_not_an_instruction(monkeypatch):
    from argos.nodes.debate import _build_evidence_summary
    monkeypatch.setenv("BRAIN_KRONOS", "hint")
    k = desk_arms.read_kronos({"swing_horizon_pct": -8.0, "direction_score": -1.0}, _closes(2.0))
    text = _build_evidence_summary({"ticker": "CRWD", "as_of_date": "2026-06-01", "kronos_forecast": k})
    assert "K1 | Kronos forecasts a 5-day move of -8.00%" in text and "936 forecasts" in text
    assert "STRONG" not in text and "primary directional input" not in text
