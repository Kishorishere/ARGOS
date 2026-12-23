"""Research-helper mode: the agents research, the trader decides (no judge, no portfolio manager)."""
from argos import research
from argos.nodes import risk_advisor
from argos.schemas import RiskBrief


def test_research_graph_has_no_decision_makers():
    nodes = set(research.build_research_graph().nodes)
    assert {"technicals", "fundamentals", "sentiment", "forecast", "bull", "bear", "risk_advisor"} <= nodes
    assert not nodes & {"judge", "portfolio_manager", "edge_gate", "pregate", "exit_manager"}


def test_short_horizon_skips_fundamentals_and_news():
    called = []
    node = research.horizon_gated("sentiment", lambda s: called.append(1) or {"sentiment_signal": {"signal": "bullish"}})
    out = node({"horizon_days": 5})
    assert not called and out["sentiment_signal"]["dropped"] and "horizon" in out["sentiment_signal"]["reasoning"]
    assert node({"horizon_days": 126}) == {"sentiment_signal": {"signal": "bullish"}} and called


class _FakeLLM:
    def __init__(self):
        self.messages = None

    def with_structured_output(self, schema):
        assert schema is RiskBrief
        return self

    def invoke(self, messages):
        self.messages = messages
        return RiskBrief(risks=["earnings in 3 days"], position_pct=4.0, horizon_days=20,
                         confidence=0.6, reasoning="volatile; keep it small")


def test_risk_advisor_reads_every_agent_and_sizes(monkeypatch):
    fake = _FakeLLM()
    monkeypatch.setattr(risk_advisor, "get_llm", lambda name: fake)
    state = {"ticker": "AAPL", "as_of_date": "2024-03-01", "horizon_days": 20,
             "technicals_signal": {"signal": "bearish", "reasoning": "RSI 72"},
             "kronos_forecast": {"median_return": -0.01},
             "bull_argument": {"position": "buy", "strongest_evidence": "services growth"},
             "bear_argument": {"position": "sell", "strongest_evidence": "China sales down"}}
    out = risk_advisor.risk_advisor_node(state)
    assert out["risk_brief"]["position_pct"] == 4.0 and out["risk_brief"]["horizon_days"] == 20
    user = out["analyst_prompts"]["risk_advisor"]["user"]
    assert all(x in user for x in ("RSI 72", "median_return", "services growth", "China sales down"))


def test_risk_advisor_failure_is_journalled(monkeypatch):
    def boom(name):
        raise RuntimeError("quota")
    monkeypatch.setattr(risk_advisor, "get_llm", boom)
    out = risk_advisor.risk_advisor_node({"ticker": "AAPL", "as_of_date": "2024-03-01"})
    assert out["risk_brief"] is None and "quota" in out["errors"][0]
