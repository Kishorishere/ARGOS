"""
Sentiment Analyst node.

Pulls real, dated Finnhub headlines (pinned to as_of_date, so backtests
see no future news), asks the LLM to judge sentiment from that list only
with cited headline IDs, and writes the signal to state.
"""

from __future__ import annotations

import logging
from pathlib import Path

from argos.model_router import get_llm
from argos.schemas import AnalystSignal
from argos.state import FuseState

logger = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).parents[2] / "prompts" / "sentiment_analyst.md"


def _load_prompt() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


def _format_prompt(state: FuseState) -> str:
    return _load_prompt().format(
        ticker=state["ticker"],
        as_of_date=state["as_of_date"],
    )


NEWS_LOOKBACK_DAYS = 7
NEWS_MAX_ITEMS = 12          # after relevance filtering (was 20 unfiltered)
NEWS_FETCH_ITEMS = 50


def _relevant_only() -> bool:
    import os
    return os.environ.get("SENTIMENT_RELEVANT_ONLY", "1").strip().lower() not in ("0", "false", "no", "off")


def _headline_block(items: list[dict]) -> str:
    lines = []
    for i, it in enumerate(items, 1):
        ts = (it.get("datetime") or "")[:16].replace("T", " ")
        src = it.get("source") or "?"
        head = (it.get("headline") or "").strip()
        summ = (it.get("summary") or "").strip().replace("\n", " ")
        if len(summ) > 220:
            summ = summ[:217] + "..."
        lines.append(f"[N{i}] {ts}Z | {src} | {head}" + (f" — {summ}" if summ else ""))
    return "\n".join(lines)


def sentiment_node(state: FuseState) -> dict:
    """Run the Sentiment Analyst over real, as_of-pinned Finnhub headlines.

    No web search: the agent sees only headlines published on or before
    `as_of_date`, each with an ID it must cite. With zero headlines the
    node abstains WITHOUT an LLM call (neutral, confidence 0) — no point
    paying tokens to reason about nothing.
    """
    from argos.data.news import recent_news

    agent_name = "sentiment"
    ticker = state["ticker"]
    as_of_date = state["as_of_date"]
    logger.info("Running %s for %s as of %s", agent_name, ticker, as_of_date)
    existing_prompts = dict(state.get("analyst_prompts") or {})

    news = recent_news(ticker, days=NEWS_LOOKBACK_DAYS,
                       limit=NEWS_FETCH_ITEMS, as_of=as_of_date)
    fetched = news.get("items") or []
    # Drop round-ups that merely tag the ticker — they cost prompt tokens and
    # add noise. SENTIMENT_RELEVANT_ONLY=0 restores the unfiltered list.
    if _relevant_only():
        from argos.data.news import relevant_items
        items = relevant_items(list(fetched), ticker)[:NEWS_MAX_ITEMS]
    else:
        items = fetched[:NEWS_MAX_ITEMS]
    news_meta = {
        "source": "finnhub",
        "from": news.get("from"), "to": news.get("to"),
        "n_items": len(items), "n_fetched": len(fetched),
        "relevance_filter": _relevant_only(), "error": news.get("error"),
        "headlines": [
            {"id": f"N{i}", "datetime": it.get("datetime"),
             "source": it.get("source"), "headline": it.get("headline"),
             "url": it.get("url")}
            for i, it in enumerate(items, 1)
        ],
    }

    if not items:
        reason = news.get("error") or "no headlines in window"
        signal_dict = {
            "signal": "neutral", "confidence": 0.0,
            "key_factors": ["no_news"],
            "reasoning": (f"No Finnhub headlines for {ticker} between "
                          f"{news.get('from')} and {news.get('to')} ({reason}). "
                          "Abstaining rather than reasoning from memory."),
            "indicator_snapshot": None,
            "news": news_meta,
        }
        out = {"sentiment_signal": signal_dict,
               "analyst_prompts": {**existing_prompts,
                                   "sentiment": {"system": "", "user": "", "skipped": "no_news"}}}
        if news.get("error"):
            out["errors"] = [f"sentiment: news unavailable: {news['error']}"]
        return out

    # Live only: same headline set as a previous live run → reuse that verdict.
    from argos import agent_memo
    from argos.market_calendar import is_live_as_of
    memo_key = None
    if is_live_as_of(as_of_date):
        memo_key = agent_memo.key_of(ticker.upper(), sorted((it.get("url") or it.get("headline") or "")
                                                            for it in items))
        hit = agent_memo.get(agent_name, memo_key)
        if hit:
            signal_dict = {**hit["output"], "news": news_meta,
                           "memo": {"hit": True, "from_as_of": hit.get("as_of"), "key": memo_key}}
            logger.info("%s: memo hit (same %d headlines as %s) — 0 tokens",
                        agent_name, len(items), hit.get("as_of"))
            return {"sentiment_signal": signal_dict,
                    "analyst_prompts": {**existing_prompts,
                                        "sentiment": {"system": "", "user": "", "skipped": "memo_hit",
                                                      "memo_key": memo_key}}}

    try:
        llm = get_llm(agent_name)
        structured_llm = llm.with_structured_output(AnalystSignal)
        system_prompt = _format_prompt(state)
        user_message = (
            f"Headlines for {ticker} published {news.get('from')} → {news.get('to')} "
            f"(newest first, {len(items)} items):\n\n"
            f"{_headline_block(items)}\n\n"
            f"Evaluate news-flow sentiment as of {as_of_date} using ONLY these "
            f"headlines and produce a bullish/bearish/neutral signal with confidence."
        )

        result: AnalystSignal = structured_llm.invoke([
            ("system", system_prompt),
            ("user", user_message),
        ])

        signal_dict = result.model_dump()
        if memo_key:
            agent_memo.put(agent_name, memo_key, dict(signal_dict), as_of_date)
            signal_dict["memo"] = {"hit": False, "key": memo_key}
        signal_dict["news"] = news_meta
        logger.info("%s signal: %s (confidence: %.2f)", agent_name,
                    signal_dict["signal"], signal_dict["confidence"])
        return {
            "sentiment_signal": signal_dict,
            "analyst_prompts": {
                **existing_prompts,
                "sentiment": {"system": system_prompt, "user": user_message},
            },
        }

    except Exception as e:
        error_msg = f"{agent_name} node failed: {e}"
        logger.error(error_msg)
        return {
            "sentiment_signal": None,
            "errors": [error_msg],
        }
