"""Research-helper graph: the agents gather evidence and argue both sides; the trader is the judge.

START -> analysts (fundamentals and news only at long horizons) -> Kronos forecast -> bull <-> bear
      -> risk advisor (risks, % of portfolio, horizon) -> END
No edge gate, judge, portfolio manager or exit manager: nothing here outputs BUY or SELL.
"""
from langgraph.graph import END, START, StateGraph

from argos.graph import ANALYST_NODES, _after_analysts, _route_to_analysts, analyst_router, should_debate_again
from argos.nodes.debate import bear_node, bull_node
from argos.nodes.forecast import forecast_node
from argos.nodes.fundamentals import fundamentals_node
from argos.nodes.risk_advisor import risk_advisor_node
from argos.nodes.sentiment import sentiment_node
from argos.nodes.technicals import technicals_node
from argos.state import FuseState

LONG_HORIZON_DAYS = 63  # ~3 months; same cut as BRAIN_FUND=horizon_gate


def horizon_gated(name: str, fn):
    """Fundamentals and news run only for long horizons; short ones get an explicit placeholder."""
    def run(state: FuseState) -> dict:
        horizon = int(state.get("horizon_days") or 5)
        if horizon >= LONG_HORIZON_DAYS:
            return fn(state)
        return {f"{name}_signal": {"signal": "neutral", "confidence": 0.0, "key_factors": [], "dropped": True,
                                   "reasoning": f"(not run: {horizon}-day horizon is short; {name} is for "
                                                f"{LONG_HORIZON_DAYS}+ days)"},
                "analyst_prompts": {name: {"system": "", "user": "", "skipped": f"horizon {horizon}d"}}}
    run.__name__ = f"{name}_node"
    return run


def build_research_graph() -> StateGraph:
    g = StateGraph(FuseState)
    g.add_node("analyst_router", analyst_router)
    g.add_node("fundamentals", horizon_gated("fundamentals", fundamentals_node))
    g.add_node("sentiment", horizon_gated("sentiment", sentiment_node))
    g.add_node("technicals", technicals_node)
    g.add_node("forecast", forecast_node)
    g.add_node("bull", bull_node)
    g.add_node("bear", bear_node)
    g.add_node("risk_advisor", risk_advisor_node)
    g.add_edge(START, "analyst_router")
    g.add_conditional_edges("analyst_router", _route_to_analysts, ANALYST_NODES)
    for node in ANALYST_NODES:
        g.add_conditional_edges(node, _after_analysts, {"bull": "forecast"})
    g.add_edge("forecast", "bull")
    g.add_edge("bull", "bear")
    g.add_conditional_edges("bear", should_debate_again, {"bull_again": "bull", "done": "risk_advisor"})
    g.add_edge("risk_advisor", END)
    return g
