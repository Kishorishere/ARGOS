"""
LangGraph Graph Definition — Argos pipeline.

Topology (per §6 of build spec):
0. Exit manager (open positions) → rule-based PRE-GATE (no LLM): on a
   quiet day short-circuit to HOLD before any analyst runs
1. Three analysts run in PARALLEL: Fundamentals, Sentiment, Technicals
2. Multi-horizon forecast (P17)
3. Edge gate (selective reasoning): on skip, short-circuit to HOLD and END
4. Debate: Bull argues first, Bear rebuts (sequential)
5. Blind judge
6. Risk Manager reviews the debate
7. CONDITIONAL: If vetoed → short-circuit to HOLD (skip Portfolio Manager)
                If approved → Portfolio Manager synthesizes final decision
8. END
"""

from __future__ import annotations

import logging
import os
import uuid

from langgraph.graph import END, START, StateGraph

from argos.state import FuseState
from argos.nodes.fundamentals import fundamentals_node
from argos.nodes.sentiment import sentiment_node
from argos.nodes.technicals import technicals_node
from argos.nodes.debate import bull_node, bear_node
from argos.nodes.edge_gate import (
    edge_gate_node,
    gate_hold_short_circuit,
    should_skip_debate,
)
from argos.nodes.exit_manager import exit_manager_node, should_short_circuit_exit
from argos.nodes.forecast import forecast_node
from argos.nodes.judge import judge_node
from argos.nodes.pregate import pregate_hold, pregate_node, should_skip_committee
from argos.nodes.risk_manager import risk_manager_node, should_veto
from argos.nodes.portfolio_manager import portfolio_manager_node, veto_short_circuit
from argos.portfolio import load_portfolio

logger = logging.getLogger(__name__)


# ── Fan-out / Fan-in helpers ───────────────────────────────────────────────

ANALYST_NODES = ["fundamentals", "sentiment", "technicals"]


def _route_to_analysts(state: FuseState) -> list[str]:
    """Fan-out: return all analyst node names so LangGraph runs them in parallel."""
    return ANALYST_NODES


def _after_analysts(state: FuseState) -> str:
    """Fan-in: all analysts are done, move to the Bull Advocate."""
    return "bull"


def analyst_router(state: FuseState) -> dict:
    """Lightweight entry node that sets run_id before analysts fan out."""
    return {"run_id": state.get("run_id") or str(uuid.uuid4())}


# ── Ablation switches (CLAUDE.md "ablations are mandatory") ────────────────
# Read at call time so one process can run several arms.
#   JUDGE_ENABLED=0        the blind judge is not called; judge_verdict=None
#                          (the PM already treats a missing verdict as a tie).
#   DROP_ANALYST=<name>    that analyst is not called; its signal becomes an
#                          explicit neutral placeholder marked dropped=True.
#                          Dropping technicals also removes the indicator
#                          snapshot, so the snapshot-based risk votes abstain.

def judge_enabled() -> bool:
    return os.environ.get("JUDGE_ENABLED", "1").strip().lower() not in ("0", "false", "no", "off")


def dropped_analyst() -> str | None:
    v = os.environ.get("DROP_ANALYST", "").strip().lower()
    return v if v in ANALYST_NODES else None


def _judge_or_skip(state: FuseState) -> dict:
    if judge_enabled():
        return judge_node(state)
    logger.info("judge skipped (JUDGE_ENABLED=0)")
    return {"judge_verdict": None,
            "analyst_prompts": {"judge": {"system": "", "user": "", "skipped": "JUDGE_ENABLED=0"}}}


def _analyst_or_drop(name: str, fn):
    def run(state: FuseState) -> dict:
        if dropped_analyst() != name:
            return fn(state)
        logger.info("%s dropped (DROP_ANALYST=%s)", name, name)
        return {f"{name}_signal": {
                    "signal": "neutral", "confidence": 0.0, "key_factors": [],
                    "reasoning": f"(no {name} analysis in this run — DROP_ANALYST={name})",
                    "dropped": True},
                "analyst_prompts": {name: {"system": "", "user": "", "skipped": f"DROP_ANALYST={name}"}}}
    run.__name__ = f"{name}_node"
    return run


def exit_short_circuit(state: FuseState) -> dict:
    """When the Exit Manager fires `exit_at_market`, produce a SELL final
    decision immediately (skipping analysts, debate, risk, portfolio LLM).
    """
    exit_d = state.get("exit_decision") or {}
    logger.info("Exit-manager short-circuit: producing SELL decision")
    return {
        "final_decision": {
            "action": "sell",
            "confidence": exit_d.get("confidence", 0.5),
            "position_size": 0.0,   # sell closes the position, sizing not applicable
            "rationale": f"Exit manager: {exit_d.get('reasoning', '')}",
            "dissent_notes": "Exit-manager short-circuit (thesis reversed).",
        },
    }


def should_debate_again(state: FuseState) -> str:
    """Conditional edge after bear_node.

    Increments happen inside bear_node itself, so here we just compare the
    current round against the configured max. If we've finished the last
    scheduled round, hand off to the Risk Manager; otherwise loop back to
    the Bull Advocate for the next round.
    """
    current_round = state.get("debate_round", 1)
    max_rounds = state.get("max_debate_rounds") or int(os.environ.get("MAX_DEBATE_ROUNDS", "1"))
    if current_round > max_rounds:
        return "done"
    return "bull_again"


def build_graph() -> StateGraph:
    """Build and return the Argos LangGraph graph.

    Graph topology:
        START → analyst_router
              → [fundamentals, sentiment, technicals] (parallel fan-out)
              → bull → bear (sequential debate)
              → risk_manager
              → [veto_short_circuit | portfolio_manager] (conditional)
              → END
    """
    graph = StateGraph(FuseState)

    # ── Add nodes ────────────────────────────────────────────────────────
    graph.add_node("exit_manager", exit_manager_node)         # U11: manage open position
    graph.add_node("exit_short_circuit", exit_short_circuit)  # U11: direct SELL path
    graph.add_node("pregate", pregate_node)                   # rule-based, 0 LLM calls
    graph.add_node("pregate_hold", pregate_hold)
    graph.add_node("analyst_router", analyst_router)

    # Analysts (fan-out targets — run in parallel)
    graph.add_node("fundamentals", _analyst_or_drop("fundamentals", fundamentals_node))
    graph.add_node("sentiment", _analyst_or_drop("sentiment", sentiment_node))
    graph.add_node("technicals", _analyst_or_drop("technicals", technicals_node))

    # Multi-horizon forecast (P17) — runs after analysts, before debate
    graph.add_node("forecast", forecast_node)

    # Edge gate — cheap pre-debate triage. On skip we short-circuit to HOLD
    # and bypass bull/bear/judge/risk/PM entirely. See argos.nodes.edge_gate.
    graph.add_node("edge_gate", edge_gate_node)
    graph.add_node("gate_hold_short_circuit", gate_hold_short_circuit)

    # Debate (sequential: Bull first, then Bear)
    graph.add_node("bull", bull_node)
    graph.add_node("bear", bear_node)

    # Blind judge (U1) — scores debate transcript with side labels hidden
    graph.add_node("judge", _judge_or_skip)

    # Risk & Decision
    graph.add_node("risk_manager", risk_manager_node)
    graph.add_node("veto_short_circuit", veto_short_circuit)
    graph.add_node("portfolio_manager", portfolio_manager_node)

    # ── Wire edges ───────────────────────────────────────────────────────
    # START → exit_manager (checks open positions FIRST — U11)
    graph.add_edge(START, "exit_manager")
    # From exit_manager: either exit-now shortcut, or continue to analysts
    graph.add_conditional_edges(
        "exit_manager", should_short_circuit_exit,
        {"exit_now": "exit_short_circuit", "continue": "pregate"},
    )
    graph.add_edge("exit_short_circuit", END)

    # Pre-gate: skip the whole committee (analysts included) on quiet days.
    graph.add_conditional_edges(
        "pregate", should_skip_committee,
        {"skip": "pregate_hold", "proceed": "analyst_router"},
    )
    graph.add_edge("pregate_hold", END)

    # Fan-out: router → all three analysts in parallel
    graph.add_conditional_edges("analyst_router", _route_to_analysts, ANALYST_NODES)

    # Fan-in: each analyst → forecast (LangGraph waits for all branches),
    # then forecast → edge_gate → (skip | bull)
    for node in ANALYST_NODES:
        graph.add_conditional_edges(node, _after_analysts, {"bull": "forecast"})
    graph.add_edge("forecast", "edge_gate")

    # Edge gate: either short-circuit to HOLD or proceed to the debate.
    graph.add_conditional_edges(
        "edge_gate", should_skip_debate,
        {"skip": "gate_hold_short_circuit", "proceed": "bull"},
    )
    graph.add_edge("gate_hold_short_circuit", END)

    # Debate: Bull → Bear (sequential)
    graph.add_edge("bull", "bear")

    # After Bear: either loop back to Bull for the next round or run the
    # blind judge → then Risk Manager.
    graph.add_conditional_edges(
        "bear",
        should_debate_again,
        {
            "bull_again": "bull",
            "done": "judge",
        },
    )
    graph.add_edge("judge", "risk_manager")

    # Conditional edge from Risk Manager
    graph.add_conditional_edges(
        "risk_manager",
        should_veto,
        {
            "vetoed": "veto_short_circuit",
            "approved": "portfolio_manager",
        },
    )

    # Both paths lead to END
    graph.add_edge("veto_short_circuit", END)
    graph.add_edge("portfolio_manager", END)

    return graph


def compile_graph():
    """Compile the graph into an executable runnable."""
    graph = build_graph()
    compiled = graph.compile()
    logger.info("Argos graph compiled successfully")
    return compiled


def _initial_portfolio(as_of_date: str) -> dict:
    """Live runs see the real book; a past date starts from an empty default
    book so a backtest never conditions on today's positions."""
    from argos.market_calendar import is_live_as_of
    try:
        from argos.market import current_market
        market = current_market()
    except Exception:  # noqa: BLE001
        market = "nasdaq"
    if is_live_as_of(as_of_date, market):
        return load_portfolio().to_risk_context()
    from argos.portfolio.state import PortfolioSnapshot
    return PortfolioSnapshot().to_risk_context()


def create_initial_state(
    ticker: str,
    as_of_date: str,
    ohlcv_window: dict | None = None,
) -> FuseState:
    """Create the initial state for a graph run."""
    return FuseState(
        ticker=ticker,
        as_of_date=as_of_date,
        ohlcv_window=ohlcv_window or {},
        fundamentals_signal=None,
        sentiment_signal=None,
        technicals_signal=None,
        kronos_forecast=None,
        bull_argument=None,
        bear_argument=None,
        debate_round=1,
        max_debate_rounds=int(os.environ.get("MAX_DEBATE_ROUNDS", "1")),
        debate_transcript=[],
        exit_decision=None,
        multi_horizon_forecast=None,
        gate_verdict=None,
        pregate_verdict=None,
        move_size=None,
        evidence_card=None,
        force_committee=False,
        judge_verdict=None,
        risk_verdict=None,
        final_decision=None,
        analyst_prompts={},
        portfolio_state=_initial_portfolio(as_of_date),
        run_id=str(uuid.uuid4()),
        errors=[],
    )
