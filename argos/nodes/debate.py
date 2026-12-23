"""
Debate node — Bull Advocate and Bear Advocate.

Single round by default: Bull argues from the three analyst outputs,
Bear responds directly to Bull's specific claims (not a generic bear case).

The debate runs sequentially: Bull first, then Bear rebuts.

Architecture:
- Both advocates receive the same analyst evidence (signals + numbers)
- Bull argues BUY if evidence supports it, Bear argues SELL if evidence supports it
- Neither is forced into a predetermined position — confidence reflects evidence strength
- After both speak, a structured debate_transcript is logged for audit

Protocol switches (replay experiments, scripts/replay_debate.py). Defaults
reproduce the original prompts byte-for-byte (tests/test_debate_protocol.py):
  DEBATE_PROMPT_SET=legacy|symmetric|override
      legacy     the original bull/bear prompts (bull-first only)
      symmetric  one template for both sides (prompts/advocate_symmetric.md);
                 user messages are mirror images and the opponent's argument
                 is rendered as labelled text instead of a dict repr
      override   (change 4.8) the symmetric turn order with a different job:
                 "is there a cited reason to move the measured probabilities?"
                 (prompts/advocate_override.md); each turn lists evidence_ids and
                 is journalled with how far its cited lines lean (support)
  DEBATE_FIRST_SPEAKER=bull|bear   who opens each round (bear needs symmetric;
                 the live graph wires bull first, so bear-first is replay-only)
  DEBATE_SHOW_OPPONENT_CONFIDENCE=1|0   whether a debater sees the number the
                 other side attached to its argument
  ENTITY_MASK=1  ticker / company / CEO names and calendar dates masked in
                 every debater prompt (argos/entity_mask.py; partial mask)
  DEBATE_EVIDENCE=legacy|card   (argos/desk_arms.py) card: the indicator dump is
                 replaced by the measured record of the conditions true today
"""

from __future__ import annotations

import logging
from pathlib import Path

from argos.indicators import IndicatorSnapshot
from argos.model_router import get_llm
from argos.schemas import CitedDebateArgument, DebateArgument
from argos.state import FuseState

logger = logging.getLogger(__name__)

BULL_PROMPT_PATH = Path(__file__).parents[2] / "prompts" / "bull_advocate.md"
BEAR_PROMPT_PATH = Path(__file__).parents[2] / "prompts" / "bear_advocate.md"
SYMMETRIC_PROMPT_PATH = Path(__file__).parents[2] / "prompts" / "advocate_symmetric.md"
OVERRIDE_PROMPT_PATH = Path(__file__).parents[2] / "prompts" / "advocate_override.md"

SIDES = ("bull", "bear")
_ACTION = {"bull": "buy", "bear": "sell"}


def _flag(name: str, default: str) -> bool:
    import os
    return os.environ.get(name, default).strip().lower() not in ("0", "false", "no", "off", "")


def protocol() -> dict:
    """The debate protocol in force (journalled by the replay harness)."""
    import os
    prompt_set = os.environ.get("DEBATE_PROMPT_SET", "legacy").strip().lower()
    first = os.environ.get("DEBATE_FIRST_SPEAKER", "bull").strip().lower()
    if prompt_set not in ("legacy", "symmetric", "override"):
        raise ValueError(f"DEBATE_PROMPT_SET={prompt_set!r} — use legacy, symmetric or override")
    if first not in SIDES:
        raise ValueError(f"DEBATE_FIRST_SPEAKER={first!r} — use bull or bear")
    if first == "bear" and prompt_set == "legacy":
        raise ValueError("DEBATE_FIRST_SPEAKER=bear needs DEBATE_PROMPT_SET=symmetric: "
                         "the legacy prompts tell the bear it has already seen the bull's argument")
    return {"prompt_set": prompt_set, "first_speaker": first,
            "show_opponent_confidence": _flag("DEBATE_SHOW_OPPONENT_CONFIDENCE", "1"),
            "entity_mask": _flag("ENTITY_MASK", "0")}


def _other(side: str) -> str:
    return "bear" if side == "bull" else "bull"


def _load_prompt(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _format_bull_prompt(state: FuseState) -> str:
    return _load_prompt(BULL_PROMPT_PATH).format(
        ticker=state["ticker"],
        as_of_date=state["as_of_date"],
    )


def _format_bear_prompt(state: FuseState) -> str:
    return _load_prompt(BEAR_PROMPT_PATH).format(
        ticker=state["ticker"],
        as_of_date=state["as_of_date"],
    )


LEAN_RULE = {  # rule 2 of the override prompt, by CARD_LEAN; "rose" is the original text
    "rose": 'Compare each condition line with its base-rate line (E1 for this stock, E2 for all stocks). If "rose" and "mean move" are within a few points of the base rate, the line does not lean: do not present it as a reason.',
    "band": ('Each condition line already shows its lean against the base-rate line of the same place, for a buy and '
             'for a sell, with a 95% margin. Only a line marked "counts" is a reason; a line marked "within noise" or '
             '"too small" does not lean, whatever its other numbers. M1 is the starting point itself: citing it is not '
             'a reason to move it.'),
}


def _format_symmetric_prompt(state: FuseState, side: str, path: Path = SYMMETRIC_PROMPT_PATH) -> str:
    from argos.desk_arms import card_lean
    opp = _other(side)
    return _load_prompt(path).format(lean_rule=LEAN_RULE[card_lean()],
        ticker=state["ticker"], as_of_date=state["as_of_date"],
        side=side, side_title=side.title(), opp_title=opp.title(),
        action=_ACTION[side], action_upper=_ACTION[side].upper(), position=_ACTION[side],
    )


def evidence_card(state: FuseState) -> dict | None:
    """The base-rate card under DEBATE_EVIDENCE=card. None when the switch is off or the
    stock, date or horizon has no history; the debaters then keep the indicator dump."""
    from argos import desk_arms
    if desk_arms.debate_evidence() != "card":
        return None
    if state.get("evidence_card"):
        return state["evidence_card"]
    from argos.learn import base_rates
    return base_rates.card(state["ticker"], state["as_of_date"], desk_arms.horizon_key(state.get("horizon_days")))


def _state_text(snap: IndicatorSnapshot) -> str:
    """Indicator values as a description of state: no votes, no weights."""
    m, t, v, s = snap.momentum, snap.trend, snap.volatility, snap.structure

    def f(x) -> str:
        return "n/a" if x is None else f"{x:.2f}"
    return (f"State today (a description, not a vote): close {f(snap.last_close)} | RSI(14) {f(m.rsi_14)} | "
            f"Bollinger lower/mid/upper {f(v.bb_lower)}/{f(v.bb_middle)}/{f(v.bb_upper)} | "
            f"EMA 50/200 {f(t.ema_50)}/{f(t.ema_200)} | MACD histogram {f(t.macd_hist)} | "
            f"ATR {f(v.atr_pct)}% of price | nearest support/resistance {f(s.nearest_support)}/{f(s.nearest_resistance)}")


def _card_block(state: FuseState, card: dict) -> str:
    lines = ["### Measured record of the conditions true today (zero LLM; cite a line by its id)", card["text"]]
    ms = state.get("move_size")
    if ms and ms.get("horizon") == card["horizon"]:
        from argos.desk_arms import card_lean
        lines.append(f"M1 | Move-size model, fitted on earlier years only: rise past the band {ms['p_up']:.0%} | "
                     f"fall past the band {ms['p_dn']:.0%} | big move either way {ms['p_big']:.0%}"
                     + (" | the starting point: citing it is not a reason to move it" if card_lean() == "band" else ""))
    if card.get("sessions_to_earnings") is not None:
        lines.append(f"D1 | Next earnings report in {card['sessions_to_earnings']} sessions")
    return "\n".join(lines)


def _render_technicals_signal(sig: dict, state_only: bool = False) -> str:
    """Render the technicals signal with the LLM's take AND the raw snapshot.

    The advocates need both: the analyst's synthesized read (with a citable
    confidence) and the full IndicatorSnapshot so they can quote specific
    indicator values in their own arguments and rebuttals.
    """
    snap_dict = sig.get("indicator_snapshot") if isinstance(sig, dict) else None
    header = {k: v for k, v in sig.items() if k not in _META_KEYS} if isinstance(sig, dict) else sig
    parts = [f"Analyst take: {header}"]
    if snap_dict:
        try:
            snap = IndicatorSnapshot(**snap_dict)
            parts.append(_state_text(snap) if state_only else snap.to_prompt_text())
        except Exception as e:
            parts.append(f"(IndicatorSnapshot rehydration failed: {e})")
    return "\n\n".join(parts)


_META_KEYS = ("indicator_snapshot", "news", "data", "memo", "rule_inputs")


def _render_plain_signal(key: str, sig: dict) -> str:
    """Analyst header without bulky metadata, plus the citable evidence the
    analyst's [N#]/[F#] references point at (compact)."""
    header = {k: v for k, v in sig.items() if k not in _META_KEYS}
    parts = [f"Analyst take: {header}"]
    if key == "sentiment_signal":
        heads = ((sig.get("news") or {}).get("headlines") or [])[:8]
        if heads:
            parts.append("Headlines: " + " | ".join(
                f"[{h.get('id')}] {(h.get('datetime') or '')[:10]} {h.get('headline')}" for h in heads))
    elif key == "fundamentals_signal":
        data = sig.get("data") or {}
        if data.get("source") == "sec_edgar_xbrl" and data.get("ok") and not data.get("gate"):
            try:
                from argos.fundamentals.us_xbrl import format_block
                parts.append(format_block(data))
            except Exception:  # noqa: BLE001
                pass
    return "\n".join(parts)


def _compact_evidence() -> bool:
    import os
    return os.environ.get("DEBATE_COMPACT_EVIDENCE", "1").strip().lower() not in ("0", "false", "no", "off")


def _build_analyst_summary(state: FuseState) -> str:
    """Format the three analyst outputs into a readable summary for the advocates."""
    parts = []
    card = evidence_card(state)
    for key, name in [
        ("fundamentals_signal", "Fundamentals Analyst"),
        ("sentiment_signal", "Sentiment Analyst"),
        ("technicals_signal", "Technicals Analyst"),
    ]:
        data = state.get(key)
        if not data:
            parts.append(f"### {name}\n(No output — agent may have failed)")
            continue
        if key == "technicals_signal":
            parts.append(f"### {name}\n{_render_technicals_signal(data, state_only=bool(card))}")
        else:
            # Compact header + the citable evidence only. This used to dump the
            # whole dict — every headline's URL/source metadata and the EDGAR
            # tag provenance — into BOTH advocates' prompts.
            # DEBATE_COMPACT_EVIDENCE=0 restores the old dump (token bench arm).
            body = _render_plain_signal(key, data) if _compact_evidence() else data
            parts.append(f"### {name}\n{body}")
    if card:
        parts.append(_card_block(state, card))
    return "\n\n".join(parts)


def _build_evidence_summary(state: FuseState) -> str:
    """Build a concise evidence block with Kronos forecast data for the advocates."""
    from argos import desk_arms
    if desk_arms.debate_evidence() == "card":
        closes = [float(r["close"]) for r in (state.get("ohlcv_window") or {}).get("ohlcv", [])]
        return desk_arms.kronos_card_text(state.get("kronos_forecast"), closes, state["as_of_date"])
    parts = []

    # Kronos forecast details (if available)
    kronos = state.get("kronos_forecast")
    if kronos and kronos.get("tier"):
        parts.append(desk_arms.kronos_text(kronos, state["as_of_date"]))
    elif kronos:
        parts.append("### Kronos Price Forecast (Raw Data)")
        if "mean_forecast" in kronos:
            parts.append(f"- Mean forecast closes: {[f'{c:.2f}' for c in kronos['mean_forecast']]}")
        if "predicted_move_pct" in kronos:
            parts.append(f"- Predicted move: {kronos['predicted_move_pct']:+.2f}%")
        if "uncertainty_normalized" in kronos:
            avg_unc = sum(kronos["uncertainty_normalized"]) / len(kronos["uncertainty_normalized"])
            parts.append(f"- Average normalized uncertainty: {avg_unc:.4f}")
            if avg_unc < 0.005:
                parts.append("- Uncertainty: TIGHT (higher forecast confidence)")
            elif avg_unc < 0.015:
                parts.append("- Uncertainty: MODERATE")
            else:
                parts.append("- Uncertainty: WIDE (lower forecast confidence)")
        if "last_input_close" in kronos:
            parts.append(f"- Last input close: {kronos['last_input_close']:.2f}")
    else:
        parts.append("### Kronos Price Forecast\n(Not available)")

    return "\n\n".join(parts)


def _build_user_message(state: FuseState, analyst_summary: str, evidence_summary: str, role: str,
                        show_confidence: bool = True) -> str:
    """Build the user message for the Bull Advocate (legacy prompt set).

    On rounds > 1 the Bull is rebutting the previous round's Bear turn, so
    surface that specific argument in the prompt and ask for a targeted
    counter, not another opening statement.
    """
    ticker = state["ticker"]
    round_num = state.get("debate_round", 1)
    transcript = state.get("debate_transcript") or []
    prior_bear = None
    if round_num > 1:
        for entry in reversed(transcript):
            if entry.get("side") == "bear" and entry.get("round", 0) == round_num - 1:
                prior_bear = entry
                break

    lines = [
        f"Round {round_num} of the debate for {ticker} as of {state['as_of_date']}.",
        "",
        analyst_summary,
        "",
        evidence_summary,
    ]
    if prior_bear:
        lines += [
            "",
            f"## Bear Advocate's response in round {round_num - 1}",
            f"Position: {prior_bear.get('position')}"
            + (f"   Confidence: {prior_bear.get('confidence', 0):.2f}" if show_confidence else ""),
            f"Strongest evidence: {prior_bear.get('strongest_evidence','')}",
            f"Reasoning: {prior_bear.get('reasoning','')}",
            "",
            f"Rebut the Bear's specific points and either restate or update the bull case. "
            f"Do NOT reopen the debate from scratch — target the Bear's actual claims.",
        ]
    else:
        lines += [
            "",
            f"Based on this evidence, build the strongest case for {role}ing {ticker}. "
            f"If the evidence does not support this position, say so with low confidence.",
        ]
    return "\n".join(lines)


def _build_bear_user_message(
    state: FuseState,
    analyst_summary: str,
    evidence_summary: str,
    bull_argument: dict,
) -> str:
    """Build the user message for the Bear Advocate, including Bull's argument
    (legacy prompt set)."""
    ticker = state["ticker"]
    return (
        f"The Bull Advocate argued for BUYING {ticker}.\n\n"
        f"## Bull Advocate's Argument\n{bull_argument}\n\n"
        f"## Analyst Evidence\n{analyst_summary}\n\n"
        f"## Kronos Forecast Data\n{evidence_summary}\n\n"
        f"Rebut the Bull's specific claims and build the bear case for SELLING. "
        f"If the Bull's evidence is strong, acknowledge it and explain why the bear case still has merit."
    )


def _render_opponent(arg: dict, show_confidence: bool) -> str:
    """Opponent's turn as labelled text (symmetric prompt set)."""
    lines = [f"Position: {arg.get('position')}"]
    if show_confidence:
        lines.append(f"Confidence: {float(arg.get('confidence') or 0):.2f}")
    lines += [f"Strongest evidence: {arg.get('strongest_evidence', '')}",
              f"Rebuttal: {arg.get('rebuttal_of_opposing_view', '')}",
              f"Reasoning: {arg.get('reasoning', '')}"]
    if "evidence_ids" in arg:          # override prompt set only
        lines.append(f"Cited ids: {', '.join(arg['evidence_ids']) or 'none'}")
    return "\n".join(lines)


def _build_symmetric_user_message(state: FuseState, side: str, first: str, analyst_summary: str,
                                  evidence_summary: str, show_confidence: bool, job: str = "symmetric") -> str:
    """Mirror-image user message: identical for bull and bear up to side words."""
    ticker, n = state["ticker"], state.get("debate_round", 1)
    opp, Side, Opp = _other(side), side.title(), _other(side).title()
    transcript = state.get("debate_transcript") or []
    if side == first:
        seen = next((t for t in reversed(transcript) if t.get("side") == opp and t.get("round") == n - 1), None)
        order, seen_round = "You speak first in this round.", n - 1
    else:
        seen = next((t for t in reversed(transcript) if t.get("side") == opp and t.get("round") == n), None)
        if seen is None:
            raise ValueError(f"{side} speaks second in round {n} but there is no {opp} turn for round {n}")
        order, seen_round = "You speak second in this round.", n
    lines = [f"Round {n} of the debate for {ticker} as of {state['as_of_date']}. {order}", ""]
    if seen:
        lines += [f"## {Opp} Advocate's argument in round {seen_round}",
                  _render_opponent(seen, show_confidence), ""]
    lines += ["## Analyst Evidence", analyst_summary, "", "## Kronos Forecast Data", evidence_summary, ""]
    if job == "override":
        check = f"Check the {Opp}'s cited lines first: name any that do not lean. Then answer: i" if seen else "I"
        lines.append(f"{check}s there a cited reason in this evidence to move the measured probabilities toward "
                     f"{_ACTION[side]}ing {ticker}? Cite the line ids. If there is none, say so with low confidence "
                     f"and an empty evidence_ids.")
    elif not seen:
        lines.append(f"Based on this evidence, build the strongest case for {_ACTION[side]}ing {ticker}. "
                     f"If the evidence does not support this position, say so with low confidence.")
    elif side == first:
        lines.append(f"Rebut the {Opp}'s specific points and either restate or update the {side} case. "
                     f"Do NOT reopen the debate from scratch — target the {Opp}'s actual claims.")
    else:
        lines.append(f"Rebut the {Opp}'s specific claims and build the case for {_ACTION[side]}ing {ticker}. "
                     f"If the {Opp}'s evidence is strong, acknowledge it, and concede with low confidence "
                     f"if the {side} case is weaker.")
    return "\n".join(lines)


def build_turn_messages(state: FuseState, side: str) -> tuple[str, str]:
    """(system, user) for one debater turn under the protocol in force."""
    proto = protocol()
    first = proto["first_speaker"]
    show = proto["show_opponent_confidence"]
    analyst_summary = _build_analyst_summary(state)
    evidence_summary = _build_evidence_summary(state)
    if proto["prompt_set"] == "legacy":
        if side == "bull":
            system = _format_bull_prompt(state)
            user = _build_user_message(state, analyst_summary, evidence_summary, "buy", show_confidence=show)
        else:
            bull_argument = state.get("bull_argument")
            if not show:
                bull_argument = {k: v for k, v in bull_argument.items() if k != "confidence"}
            system = _format_bear_prompt(state)
            user = _build_bear_user_message(state, analyst_summary, evidence_summary, bull_argument)
    else:
        override = proto["prompt_set"] == "override"
        system = _format_symmetric_prompt(state, side, OVERRIDE_PROMPT_PATH if override else SYMMETRIC_PROMPT_PATH)
        user = _build_symmetric_user_message(state, side, first, analyst_summary, evidence_summary, show,
                                             job=proto["prompt_set"])
    if proto["entity_mask"]:
        from argos.entity_mask import aliases_for, mask_text
        names = aliases_for(state["ticker"])
        system = mask_text(system, state["ticker"], state["as_of_date"], names)
        user = mask_text(user, state["ticker"], state["as_of_date"], names)
    return system, user


def debate_turn(state: FuseState, side: str) -> dict:
    """One debater turn. The second speaker of a round advances debate_round
    (also on error, so a failure never loops)."""
    agent_name = side
    logger.info("Running %s for %s as of %s", agent_name, state["ticker"], state["as_of_date"])
    proto = protocol()
    second = _other(proto["first_speaker"])
    advance = {"debate_round": state.get("debate_round", 1) + 1} if side == second else {}

    if side == second:
        opener_arg = state.get(f"{_other(side)}_argument")
        if not opener_arg:
            error_msg = f"{agent_name} node skipped — no {_other(side)}_argument in state"
            logger.warning(error_msg)
            # advance anyway: a skipped second speaker must not loop the round
            return {f"{side}_argument": None, "errors": [error_msg], **advance}

    try:
        llm = get_llm(agent_name)
        override = proto["prompt_set"] == "override"
        structured_llm = llm.with_structured_output(CitedDebateArgument if override else DebateArgument)
        card = evidence_card(state)
        if card:
            state = {**state, "evidence_card": card}     # journalled as shown; the second speaker reuses it
        system_prompt, user_message = build_turn_messages(state, side)

        result: DebateArgument = structured_llm.invoke([
            ("system", system_prompt),
            ("user", user_message),
        ])

        arg = result.model_dump()
        if override:
            from argos.learn.base_rates import cited_support
            from argos.desk_arms import card_lean
            arg["support"] = cited_support(arg.get("evidence_ids"), side, state.get("evidence_card"),
                                           state.get("move_size"), user_message, lean=card_lean())
        logger.info("%s position: %s (confidence: %.2f)", agent_name, arg["position"], arg["confidence"])

        transcript_entry = {
            "round": state.get("debate_round", 1),
            "side": side,
            "position": arg["position"],
            "confidence": arg["confidence"],
            "strongest_evidence": arg["strongest_evidence"],
            "rebuttal_of_opposing_view": arg["rebuttal_of_opposing_view"],
            "reasoning": arg["reasoning"],
            "evidence_summary": arg.get("evidence_summary", ""),
            **({"evidence_ids": arg["evidence_ids"], "support": arg["support"]} if override else {}),
        }
        existing_transcript = list(state.get("debate_transcript") or [])
        existing_prompts = dict(state.get("analyst_prompts") or {})
        return {
            f"{side}_argument": arg,
            "debate_transcript": existing_transcript + [transcript_entry],
            "analyst_prompts": {**existing_prompts, side: {"system": system_prompt, "user": user_message}},
            **({"evidence_card": card} if card else {}),
            **advance,
        }

    except Exception as e:
        error_msg = f"{agent_name} node failed: {e}"
        logger.error(error_msg)
        return {f"{side}_argument": None, "errors": [error_msg], **advance}


def bull_node(state: FuseState) -> dict:
    """Run the Bull Advocate agent (graph node; the graph wires bull first)."""
    return debate_turn(state, "bull")


def bear_node(state: FuseState) -> dict:
    """Run the Bear Advocate agent — rebuts Bull's specific claims."""
    return debate_turn(state, "bear")
