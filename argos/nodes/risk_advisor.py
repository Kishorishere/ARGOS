"""Research-mode risk advisor (LLM): reads every agent's output, flags risks, suggests % of portfolio and horizon.

Replaces the judge and the portfolio manager in research mode: it never says buy or sell; the trader decides.
"""
import json
import logging
from pathlib import Path

from argos.model_router import get_llm
from argos.schemas import RiskBrief
from argos.state import FuseState

logger = logging.getLogger(__name__)
PROMPT_PATH = Path(__file__).parents[2] / "prompts" / "risk_advisor.md"
SECTIONS = [("Technicals", "technicals_signal"), ("Kronos forecast", "kronos_forecast"),
            ("Multi-horizon forecast", "multi_horizon_forecast"), ("Fundamentals", "fundamentals_signal"),
            ("News sentiment", "sentiment_signal"), ("Bull case", "bull_argument"), ("Bear case", "bear_argument")]


def _section(value) -> str:
    return json.dumps(value, default=str, indent=1) if value else "(not available)"


def risk_advisor_node(state: FuseState) -> dict:
    horizon = int(state.get("horizon_days") or 5)
    system = PROMPT_PATH.read_text(encoding="utf-8").format(
        ticker=state["ticker"], as_of_date=state["as_of_date"], horizon_days=horizon)
    user = "\n\n".join(f"## {title}\n{_section(state.get(key))}" for title, key in SECTIONS)
    prompts = {"risk_advisor": {"system": system, "user": user}}
    try:
        brief = get_llm("risk_manager").with_structured_output(RiskBrief).invoke([("system", system), ("user", user)])
        return {"risk_brief": brief.model_dump(), "analyst_prompts": prompts}
    except Exception as e:  # noqa: BLE001 - journalled, never silently replaced
        logger.error("risk_advisor failed: %s", e)
        return {"risk_brief": None, "analyst_prompts": prompts, "errors": [f"risk_advisor node failed: {e}"]}
