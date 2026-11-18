"""
Fundamentals Analyst node.

Feeds point-in-time fundamentals (SEC EDGAR XBRL for NASDAQ, the local
store for NEPSE) to the LLM with structured output. Every number in the
prompt is citable and was public on as_of_date.
"""

from __future__ import annotations

import logging
from pathlib import Path

from argos.fundamentals import compute_f_score, latest_quarter, sector_rank
from argos.model_router import get_llm
from argos.schemas import AnalystSignal
from argos.state import FuseState

logger = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).parents[2] / "prompts" / "fundamentals_analyst.md"


def _load_prompt() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


def _format_prompt(state: FuseState) -> str:
    return _load_prompt().format(
        ticker=state["ticker"],
        as_of_date=state["as_of_date"],
    )


def _last_close(state: FuseState) -> float | None:
    rows = (state.get("ohlcv_window") or {}).get("ohlcv") or []
    try:
        return float(rows[-1]["close"]) if rows else None
    except (KeyError, TypeError, ValueError):
        return None


def _nepse_block(ticker: str) -> str:
    """Structured NEPSE fundamentals from the local store (unchanged)."""
    latest_report = latest_quarter(ticker)
    if not latest_report:
        return ""
    f_score = compute_f_score(ticker)
    rank = sector_rank(ticker)
    block = (
        f"## STRUCTURED FUNDAMENTALS (local store)\n"
        f"Latest report: {latest_report.quarter} (sector: {latest_report.sector})\n"
        f"[F1] EPS: NPR {latest_report.eps_npr}   ROE: {latest_report.roe_pct}%   "
        f"ROA: {latest_report.roa_pct}%\n"
        f"[F2] P/E: {latest_report.p_e_ratio}   P/B: {latest_report.p_b_ratio}\n"
        f"[F3] NPL: {latest_report.npl_ratio_pct}%   CAR: {latest_report.cap_adequacy_pct}%\n"
    )
    if f_score:
        block += (f"[F4] Piotroski-like F-score: {f_score['raw_score']}/"
                  f"{f_score['max_possible']} → {f_score['grade'].upper()}\n")
    if rank:
        block += (
            f"[F5] Sector rank composite: {rank['composite_score']}/100 "
            f"({rank['grade']}) vs {rank['peers']} peers; "
            f"ROE%ile {rank['roe_percentile']} / EPS%ile {rank['eps_percentile']} / "
            f"growth%ile {rank['profit_growth_percentile']} / NPL%ile {rank['npl_percentile']}\n"
        )
    return block


def fundamentals_node(state: FuseState) -> dict:
    """Fundamentals Analyst over point-in-time, citable data only.

    NASDAQ: SEC EDGAR XBRL company facts filtered to filings made on or
    before as_of_date (argos.fundamentals.us_xbrl). NEPSE: the local
    structured store. No web search, no training-memory numbers.

    With no data the node abstains WITHOUT an LLM call (neutral, 0.0) and
    records why — that used to be where the model filled the silence with
    year-old figures from memory.
    """
    from argos.market import is_nepse

    agent_name = "fundamentals"
    ticker = state["ticker"]
    as_of_date = state["as_of_date"]
    logger.info("Running %s for %s as of %s", agent_name, ticker, as_of_date)

    data_meta: dict = {}
    if is_nepse():
        block = _nepse_block(ticker)
        data_meta = {"source": "nepse_local_store", "ok": bool(block)}
    else:
        from argos.fundamentals.us_xbrl import format_block, point_in_time_fundamentals
        try:
            f = point_in_time_fundamentals(ticker, as_of_date, price=_last_close(state))
        except Exception as e:  # noqa: BLE001
            f = {"ok": False, "error": f"edgar_failed: {e}"}
        block = format_block(f)
        data_meta = {"source": "sec_edgar_xbrl", **{k: v for k, v in f.items()
                                                     if k != "sources"},
                     "sources": f.get("sources")}

    if not block:
        reason = data_meta.get("error") or "no structured fundamentals"
        return {
            "fundamentals_signal": {
                "signal": "neutral", "confidence": 0.0,
                "key_factors": ["no_fundamentals_data"],
                "reasoning": (f"No point-in-time fundamentals for {ticker} as of "
                              f"{as_of_date} ({reason}). Abstaining rather than "
                              "reasoning from training-memory figures."),
                "indicator_snapshot": None,
                "data": data_meta,
            },
            "analyst_prompts": {"fundamentals": {"system": "", "user": "",
                                                 "skipped": "no_data"}},
            "errors": [f"fundamentals: data unavailable: {reason}"],
        }

    try:
        llm = get_llm(agent_name)
        structured_llm = llm.with_structured_output(AnalystSignal)
        system_prompt = _format_prompt(state)
        user_message = (
            f"{block}\n\n"
            f"Evaluate {ticker}'s fundamentals as of {as_of_date} using ONLY the "
            f"lines above and produce a bullish/bearish/neutral signal with confidence."
        )
        result: AnalystSignal = structured_llm.invoke([
            ("system", system_prompt),
            ("user", user_message),
        ])
        signal_dict = result.model_dump()
        signal_dict["data"] = data_meta
        logger.info("%s signal: %s (confidence: %.2f)", agent_name,
                    signal_dict["signal"], signal_dict["confidence"])
        return {
            "fundamentals_signal": signal_dict,
            "analyst_prompts": {
                "fundamentals": {"system": system_prompt, "user": user_message},
            },
        }

    except Exception as e:
        error_msg = f"{agent_name} node failed: {e}"
        logger.error(error_msg)
        return {
            "fundamentals_signal": None,
            "errors": [error_msg],
        }
