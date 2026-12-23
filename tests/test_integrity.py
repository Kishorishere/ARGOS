"""Experiment-integrity guards (offline, 0 tokens).

A backtest dated in the past must not read today's market, account or
positions; an experiment arm must not be answered by a mix of models; the
LLM cache must not return an answer made under different generation
settings; the advertised ablation switches must exist.
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
PAST = "2024-03-01"
FUTURE = "2099-01-02"


def _boom(*_a, **_k):
    raise AssertionError("a past-dated run touched a live/today-only source")


# ── risk votes: causal US regime, never NEPSE / today ───────────────────────

def _risk_state(net_bias=1.0, n_bull=1):
    return {
        "ticker": "NVDA", "as_of_date": PAST,
        "bull_argument": {"confidence": 0.7}, "bear_argument": {"confidence": 0.4},
        "technicals_signal": {"indicator_snapshot": {
            "net_bias_score": net_bias, "confluence": {"n_bullish": n_bull, "n_bearish": 0},
            "volatility": {"vol_regime": "normal"}}},
        "portfolio_state": {},
    }


@pytest.fixture
def no_live_sources(monkeypatch):
    import argos.data.macro_context as mc
    import argos.data.nepse_api as na
    import argos.data.corporate_actions as ca
    monkeypatch.setattr(mc, "current_regime", _boom)
    monkeypatch.setattr(na, "market_breadth", _boom)
    monkeypatch.setattr(ca, "days_to_next_action", lambda *a, **k: None)
    monkeypatch.setenv("MARKET", "nasdaq")


def _fake_regime(label, above, of=11):
    seen = []

    def f(as_of=None, force=False):
        seen.append(as_of)
        return {"ok": True, "label": label, "bar_date": as_of, "reasons": ["test"],
                "breadth": {"above_sma50": above, "of": of}}
    return f, seen


def test_past_date_votes_use_causal_us_regime(no_live_sources, monkeypatch):
    import argos.regime as rg
    from argos.nodes.risk_manager import _compute_rule_votes
    f, seen = _fake_regime("risk-off", above=2)
    monkeypatch.setattr(rg, "current_regime", f)
    votes = {v["name"]: v for v in _compute_rule_votes(_risk_state(), {"mode": "rules"})}
    assert seen and all(s == PAST for s in seen)          # asked as of the decision date
    assert votes["macro_regime"]["veto"] is True           # risk-off + BUY bias without 3/3 TF
    assert votes["market_breadth"]["veto"] is True         # 2/11 sectors ≤ BREADTH_OFF
    assert "sectors above SMA50" in votes["market_breadth"]["reason"]


def test_past_date_votes_neutral_regime_no_veto(no_live_sources, monkeypatch):
    import argos.regime as rg
    from argos.nodes.risk_manager import _compute_rule_votes
    monkeypatch.setattr(rg, "current_regime", _fake_regime("neutral", above=6)[0])
    votes = {v["name"]: v for v in _compute_rule_votes(_risk_state(), {"mode": "rules"})}
    assert votes["macro_regime"]["veto"] is False and votes["market_breadth"]["veto"] is False


def test_breadth_mirror_for_sell(no_live_sources, monkeypatch):
    import argos.regime as rg
    from argos.nodes.risk_manager import _compute_rule_votes
    monkeypatch.setattr(rg, "current_regime", _fake_regime("risk-on", above=9)[0])
    votes = {v["name"]: v for v in _compute_rule_votes(_risk_state(net_bias=-1.0), {"mode": "rules"})}
    assert votes["market_breadth"]["veto"] is True          # 9 ≥ 11 − 3, SELL without 3/3


def test_past_nepse_date_abstains(no_live_sources, monkeypatch):
    from argos.nodes.risk_manager import _compute_rule_votes
    monkeypatch.setenv("MARKET", "nepse")
    votes = {v["name"]: v for v in _compute_rule_votes(_risk_state(), {"mode": "rules"})}
    assert "past date" in votes["macro_regime"]["reason"] or votes["macro_regime"]["reason"] == "regime=neutral"
    assert votes["market_breadth"]["veto"] is False


def test_past_date_plan_uses_default_account_and_empty_book(monkeypatch):
    import argos.plan as plan_mod
    import argos.positions.service as svc
    from argos.nodes.risk_manager import _rules_verdict
    monkeypatch.setenv("MARKET", "nasdaq")
    monkeypatch.setattr(svc, "get_settings", _boom)
    monkeypatch.setattr(svc, "list_positions", _boom)
    got = {}

    def fake_plan(ticker, settings, as_of=None, **kw):
        got.update(kw, settings=settings, as_of=as_of)
        return {"notional": 1000.0, "shares": 5, "risk_dollars": 100.0, "warnings": []}
    monkeypatch.setattr(plan_mod, "build_plan", fake_plan)
    v = _rules_verdict({"ticker": "NVDA", "as_of_date": PAST})
    assert got["open_positions"] == [] and got["book"]["sizing_equity"] == got["settings"].equity
    assert got["as_of"] == PAST and v["account"] == "experiment_default"
    assert v["max_position_size"] == pytest.approx(1000.0 / got["settings"].equity)


def test_initial_state_past_date_ignores_real_portfolio(monkeypatch):
    import argos.graph as g
    monkeypatch.setenv("MARKET", "nasdaq")
    monkeypatch.setattr(g, "load_portfolio", _boom)
    st = g.create_initial_state("NVDA", PAST)
    assert st["portfolio_state"]["n_positions"] == 0


def test_initial_state_live_date_reads_portfolio(monkeypatch):
    import argos.graph as g

    class P:
        def to_risk_context(self):
            return {"n_positions": 7}
    monkeypatch.setenv("MARKET", "nasdaq")
    monkeypatch.setattr(g, "load_portfolio", lambda: P())
    assert g.create_initial_state("NVDA", FUTURE)["portfolio_state"]["n_positions"] == 7


# ── model pinning ───────────────────────────────────────────────────────────

def test_pin_keeps_only_same_model_fallbacks(monkeypatch):
    monkeypatch.setenv("LLM_ROUTE", "gemini")  # other tests load .env, which may pick another route
    from argos import model_router as mr
    monkeypatch.delenv("EXPERIMENT_PIN_MODELS", raising=False)
    unpinned = mr.get_model_config("judge")
    assert any(f.model_name != unpinned.model_name for f in unpinned.fallbacks)  # the pin has work to do
    monkeypatch.setenv("EXPERIMENT_PIN_MODELS", "1")
    for agent in mr.AGENT_MODEL_MAP:
        cfg = mr.get_model_config(agent)
        assert all(f.model_name == cfg.model_name and f.provider == cfg.provider for f in cfg.fallbacks), agent
    assert mr.token_config()["experiment_pin_models"] is True


# ── cache key ───────────────────────────────────────────────────────────────

def test_cache_key_changes_with_generation_settings(monkeypatch):
    monkeypatch.setenv("LLM_ROUTE", "gemini")  # other tests load .env, which may pick another route
    from argos import llm_cache, model_router as mr
    msgs = [("system", "s"), ("user", "u")]
    monkeypatch.setenv("GEMINI_THINKING", "low")
    k_low = llm_cache._hash_key(("judge", "gemini/x", msgs, "JudgeVerdict", mr.generation_signature("judge")))
    monkeypatch.setenv("GEMINI_THINKING", "high")
    k_high = llm_cache._hash_key(("judge", "gemini/x", msgs, "JudgeVerdict", mr.generation_signature("judge")))
    monkeypatch.setenv("MAX_OUT_JUDGE", "4096")
    k_cap = llm_cache._hash_key(("judge", "gemini/x", msgs, "JudgeVerdict", mr.generation_signature("judge")))
    assert len({k_low, k_high, k_cap}) == 3
    # legacy 4-tuples still hash (old callers / old rows)
    assert llm_cache._hash_key(("judge", "gemini/x", msgs, "JudgeVerdict")) not in (k_low, k_high, k_cap)


def test_cache_records_answering_provider(monkeypatch, tmp_path):
    from argos import llm_cache
    monkeypatch.setenv("LLM_CACHE_ENABLED", "1")
    monkeypatch.setenv("LLM_CACHE_PATH", str(tmp_path / "c.sqlite"))
    monkeypatch.setattr(llm_cache, "_DB", None)
    key = ("judge", "gemini/primary", "msg", "S", "g")
    llm_cache.cache_put(key, {"a": 1}, answered_by="gemini/primary@KEY_B")
    assert llm_cache.cache_get(key) == {"a": 1}
    row = llm_cache._connect().execute("SELECT label FROM llm_cache").fetchone()
    assert row[0] == "gemini/primary@KEY_B"
    llm_cache._DB.close()
    monkeypatch.setattr(llm_cache, "_DB", None)


# ── ablation switches ───────────────────────────────────────────────────────

def test_judge_disabled_skips_the_call(monkeypatch):
    import argos.graph as g
    monkeypatch.setattr(g, "judge_node", _boom)
    monkeypatch.setenv("JUDGE_ENABLED", "0")
    out = g._judge_or_skip({"ticker": "NVDA", "as_of_date": PAST})
    assert out["judge_verdict"] is None and out["analyst_prompts"]["judge"]["skipped"] == "JUDGE_ENABLED=0"
    monkeypatch.setenv("JUDGE_ENABLED", "1")
    with pytest.raises(AssertionError):
        g._judge_or_skip({})


def test_drop_analyst_placeholder(monkeypatch):
    import argos.graph as g
    monkeypatch.setenv("DROP_ANALYST", "sentiment")
    dropped = g._analyst_or_drop("sentiment", _boom)({})
    sig = dropped["sentiment_signal"]
    assert sig["dropped"] is True and sig["signal"] == "neutral" and sig["confidence"] == 0.0
    kept = g._analyst_or_drop("technicals", lambda s: {"technicals_signal": {"signal": "bullish"}})({})
    assert kept["technicals_signal"]["signal"] == "bullish"
    monkeypatch.setenv("DROP_ANALYST", "nonsense")
    assert g.dropped_analyst() is None


# ── analysis-script helpers (previously untested) ───────────────────────────

def _load_script(name: str):
    """Import scripts/<name>.py without letting its load_dotenv leak real keys
    into the rest of the test session."""
    if name in sys.modules:
        return sys.modules[name]
    saved = dict(os.environ)
    try:
        spec = importlib.util.spec_from_file_location(name, REPO / "scripts" / f"{name}.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        return mod
    finally:
        os.environ.clear()
        os.environ.update(saved)


def test_debate_analysis_helpers():
    da = _load_script("debate_analysis")
    assert da.wilson(0, 0) == (None, None)
    lo, hi = da.wilson(5, 10)
    assert lo == pytest.approx(0.237, abs=1e-3) and hi == pytest.approx(0.763, abs=1e-3)
    assert da._nums("In 2024 the 3 signals saw RSI 71.5 and a 12% drop, $1,234.5") == ["71.5", "12", "1234.5"]
    assert da._supported("52", [0.52])            # 52% ↔ 0.52
    assert da._supported("71.5", [71.46])         # rounding
    assert not da._supported("71.5", [70.0])


def _rec():
    arg = lambda side, n: {"side": side, "round": n, "strongest_evidence": f"{side} ev {n}",
                           "reasoning": f"{side} reasoning round {n} " * (3 if side == "bull" else 1),
                           "evidence_summary": "s"}
    tr = [arg("bull", 1), arg("bear", 1), arg("bull", 2), arg("bear", 2)]
    return {"ticker": "NVDA", "date": PAST,
            "analyst_prompts": {"judge": {"system": "SYS", "user": "USER", "anonymization": "A=bull,B=bear"}},
            "debate": {"bull": tr[2], "bear": tr[3]}, "debate_transcript": tr}


def test_rejudge_build_conditions():
    rj = _load_script("rejudge")
    r = _rec()
    assert rj.build(r, "original") == {"system": "SYS", "user": "USER", "mapping": "A=bull,B=bear"}
    sw = rj.build(r, "swap")
    assert sw["mapping"] == "A=bear,B=bull" and sw["user"].index("bear ev 2") < sw["user"].index("bull ev 2")
    r1 = rj.build(r, "round1")
    assert "bull ev 1" in r1["user"] and "bull ev 2" not in r1["user"]
    lm = rj.build(r, "length_matched")["user"]
    a = lm.split("## Argument A\n")[1].split("\n\n## Argument B")[0]
    b = lm.split("## Argument B\n")[1].split("\n\nWhich argument")[0]
    # the longer argument is cut to the shorter's length at a word boundary
    # (≤ 20 % lost to the boundary) plus a 2-char " …" marker
    # A is the bull, whose reasoning is 3× longer, so A is the one cut
    assert a.endswith(" …") and not b.endswith(" …")
    assert 0.8 * len(b) <= len(a) <= len(b) + 2
    bad = _rec()
    bad["debate_transcript"] = [t for t in bad["debate_transcript"] if t["round"] == 2]
    with pytest.raises(ValueError):
        rj.build(bad, "round1")


def test_rejudge_side_mapping():
    rj = _load_script("rejudge")
    assert rj._side("A", "A=bull,B=bear") == "bull"
    assert rj._side("b", "A=bull,B=bear") == "bear"
    assert rj._side("A", "A=bear,B=bull") == "bear"
    assert rj._side("tie", "A=bull,B=bear") == "tie"


def test_aurc_orders_correct_calls_first():
    da = _load_script("debate_analysis")
    good = [(0.9, 1), (0.8, 1), (0.3, 0), (0.2, 0)]     # confident calls are the right ones
    bad = [(0.9, 0), (0.8, 0), (0.3, 1), (0.2, 1)]
    assert da._aurc(good) < 0.5 < da._aurc(bad)
    assert da._aurc(good) == pytest.approx((0 + 0 + 1 / 3 + 2 / 4) / 4)


def test_mcnemar_exact():
    spec = importlib.util.spec_from_file_location("compare_debate_arms", REPO / "scripts" / "compare_debate_arms.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.mcnemar_p(0, 0) is None
    assert m.mcnemar_p(5, 5) == pytest.approx(1.0)
    assert m.mcnemar_p(8, 0) == pytest.approx(2 / 2 ** 8)
