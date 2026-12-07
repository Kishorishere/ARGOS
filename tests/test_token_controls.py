"""Token-management controls (offline): rule arms, memo, caps, estimates."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest


# ── rule-based technicals ───────────────────────────────────────────────────

def _snap(net, bull, bear, fired=()):
    return SimpleNamespace(net_bias_score=net, composite_bull_score=bull,
                           composite_bear_score=bear, fired_signals=list(fired))


def test_rule_technicals_is_deterministic_and_schema_valid():
    from argos.nodes.technicals_rules import rule_signal
    from argos.schemas import AnalystSignal
    s = _snap(2.0, 3.0, 1.0)
    conf = {"score": 0.6, "n_bullish": 3, "n_bearish": 0}
    a = rule_signal(s, conf, {"direction_score": 0.4})
    assert a == rule_signal(s, conf, {"direction_score": 0.4})
    AnalystSignal(**{k: a[k] for k in ("signal", "confidence", "key_factors", "reasoning")})
    assert a["signal"] == "bullish" and a["mode"] == "rules"
    # score = 0.55·0.5 + 0.30·0.6 + 0.15·0.4 = 0.515 → conf 0.35 + 0.309
    assert a["rule_inputs"]["score"] == pytest.approx(0.515)
    assert a["confidence"] == pytest.approx(0.659, abs=1e-3)


def test_rule_technicals_caps_and_neutral_band():
    from argos.nodes.technicals_rules import rule_signal
    strong = _snap(4.0, 4.0, 0.0)
    no_kronos = rule_signal(strong, {"score": 1.0}, None)
    assert no_kronos["signal"] == "bullish" and no_kronos["confidence"] <= 0.60
    contra = rule_signal(strong, {"score": 1.0}, {"direction_score": -0.5})
    assert contra["confidence"] <= 0.50
    flat = rule_signal(_snap(0.1, 2.0, 1.9), {"score": 0.0}, None)
    assert flat["signal"] == "neutral" and flat["confidence"] == 0.30


def test_technicals_mode_switch(monkeypatch):
    from argos.nodes import technicals_rules
    monkeypatch.delenv("TECHNICALS_MODE", raising=False)
    assert technicals_rules.mode() == "rules"
    monkeypatch.setenv("TECHNICALS_MODE", "llm")
    assert technicals_rules.mode() == "llm"


# ── rule-based risk ─────────────────────────────────────────────────────────

def _risk_state():
    return {"ticker": "KO", "as_of_date": "2026-12-04",
            "bull_argument": {"confidence": 0.7}, "bear_argument": {"confidence": 0.4},
            "technicals_signal": {"indicator_snapshot": {"net_bias_score": 2.5,
                                                         "volatility": {"vol_regime": "normal"},
                                                         "confluence": {"n_bullish": 3}}},
            "portfolio_state": {}}


def _patch_plan(monkeypatch, plan):
    from argos import plan as plan_mod
    from argos.positions import service
    monkeypatch.setattr(plan_mod, "build_plan", lambda *a, **k: plan)
    monkeypatch.setattr(service, "get_settings", lambda: SimpleNamespace(equity=10_000.0))
    from argos.data import macro_context
    monkeypatch.setattr(macro_context, "current_regime", lambda: ("neutral", []))


def test_rule_risk_vetoes_zero_share_plan_without_llm(monkeypatch):
    from argos.nodes import risk_manager as rm
    monkeypatch.delenv("RISK_MODE", raising=False)
    monkeypatch.setattr(rm, "get_llm", lambda a: (_ for _ in ()).throw(AssertionError("LLM called")))
    _patch_plan(monkeypatch, {"shares": 0, "notional": 0.0, "risk_dollars": 0.0, "warnings": [
        {"severity": "high", "code": "zero_shares", "message": "Plan sizes to 0 shares: the open-risk cap is used up."}]})
    out = rm.risk_manager_node(_risk_state())
    rv = out["risk_verdict"]
    assert rv["mode"] == "rules" and rv["veto_votes"][0]["name"] == "plan" and rv["veto_votes"][0]["veto"]
    assert out["analyst_prompts"]["risk_manager"]["skipped"] == "rules_mode"


def test_rule_risk_sizes_from_plan(monkeypatch):
    from argos.nodes import risk_manager as rm
    monkeypatch.delenv("RISK_MODE", raising=False)
    _patch_plan(monkeypatch, {"shares": 20, "notional": 1500.0, "risk_dollars": 100.0, "warnings": []})
    rv = rm.risk_manager_node(_risk_state())["risk_verdict"]
    assert rv["veto"] is False and rv["max_position_size"] == pytest.approx(0.15)


# ── sentiment memo (live only) ──────────────────────────────────────────────

def test_sentiment_memo_reuses_verdict_for_same_headlines(tmp_path, monkeypatch):
    from argos import agent_memo
    from argos.data import news as news_mod
    from argos.nodes import sentiment as smod
    from argos.positions import sectors
    from argos.schemas import AnalystSignal
    import argos.market_calendar as mc

    monkeypatch.setenv("AGENT_MEMO", "1")
    monkeypatch.setattr(agent_memo, "MEMO_DIR", tmp_path)
    monkeypatch.setattr(mc, "is_live_as_of", lambda as_of, market="nasdaq": True)
    monkeypatch.setattr(sectors, "company_name", lambda t: None)
    items = [{"headline": "KO raises dividend", "url": "u1", "datetime": "2026-12-04T12:00:00Z"}]
    monkeypatch.setattr(news_mod, "recent_news", lambda *a, **k: {"from": "a", "to": "b", "items": list(items)})

    calls = []

    class LLM:
        def with_structured_output(self, schema):
            return self

        def invoke(self, msgs):
            calls.append(msgs)
            return AnalystSignal(signal="bullish", confidence=0.6, key_factors=["N1"], reasoning="[N1]")
    monkeypatch.setattr(smod, "get_llm", lambda a: LLM())
    st = {"ticker": "KO", "as_of_date": "2026-12-04"}
    first = smod.sentiment_node(st)["sentiment_signal"]
    second = smod.sentiment_node({**st, "as_of_date": "2026-12-07"})["sentiment_signal"]
    assert len(calls) == 1
    assert first["memo"]["hit"] is False and second["memo"]["hit"] is True
    assert second["signal"] == "bullish" and second["memo"]["from_as_of"] == "2026-12-04"
    items.append({"headline": "KO beats estimates", "url": "u2", "datetime": "2026-12-07T12:00:00Z"})
    smod.sentiment_node({**st, "as_of_date": "2026-12-07"})
    assert len(calls) == 2                                     # new evidence → fresh call


# ── output caps / thinking ──────────────────────────────────────────────────

def test_gemini_kwargs_carry_caps_and_thinking(monkeypatch):
    from argos import model_router as mr
    monkeypatch.delenv("GEMINI_THINKING", raising=False)
    monkeypatch.delenv("MAX_OUT_DISABLE", raising=False)
    cfg = mr.get_model_config("bull")
    kw = mr._gemini_kwargs(cfg, "bull")
    assert kw["max_output_tokens"] == mr.MAX_OUTPUT_TOKENS["bull"] and kw["thinking_level"] == "low"
    monkeypatch.setenv("MAX_OUT_BULL", "2048")
    monkeypatch.setenv("GEMINI_THINKING", "off")
    kw = mr._gemini_kwargs(cfg, "bull")
    assert kw == {"max_output_tokens": 2048}
    monkeypatch.setenv("MAX_OUT_DISABLE", "1")
    assert mr._gemini_kwargs(cfg, "bull") == {}


def test_token_config_is_journalled():
    from argos.journal import _run_config
    tc = _run_config({})["token_config"]
    assert tc["technicals_mode"] and tc["risk_mode"] and tc["version"] >= 2


# ── estimates ignore runs made under an older (costlier) config ─────────────

def test_estimate_uses_only_current_config_runs(tmp_path, monkeypatch):
    from argos import budget
    from argos.model_router import TOKEN_CONFIG_VERSION
    live = tmp_path / "logs" / "decisions" / "live" / "nasdaq" / "KO"
    live.mkdir(parents=True)
    old = [{"token_usage": {"totals": {"total_tokens": 43000}}} for _ in range(5)]
    new = [{"token_usage": {"totals": {"total_tokens": t}},
            "run_config": {"token_config": {"version": TOKEN_CONFIG_VERSION}}} for t in (9000, 11000, 10000)]
    for i, r in enumerate(old + new):
        (live / f"KO_{i}.jsonl").write_text(json.dumps(r), encoding="utf-8")
    monkeypatch.setattr(budget, "REPO_ROOT", tmp_path)
    est = budget.estimate_decision_tokens()
    assert est["estimate_tokens"] == 10000 and "v" in est["basis"]
