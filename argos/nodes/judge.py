"""Blind Judge — reads the debate transcript with side labels REMOVED and
picks the more evidence-supported argument.

Purpose (U1): the 44-date backtest showed Bear systematically more confident
than Bull because of provider bias, not evidence quality. The judge is an
independent LLM (different provider) that sees only the two arguments as
'Argument A' and 'Argument B', so its verdict is uncontaminated by which
side made which claim. The Portfolio Manager uses it as a tiebreaker.
"""

from __future__ import annotations

import logging
import random
from pathlib import Path

from argos.model_router import get_llm
from argos.schemas import JudgeVerdict
from argos.state import FuseState

logger = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).parents[2] / "prompts" / "judge.md"


def _load_prompt() -> str:
    if PROMPT_PATH.exists():
        return PROMPT_PATH.read_text(encoding="utf-8")
    # Fallback inline prompt if the file isn't there yet — keeps the graph
    # runnable without a separate prompt-file dependency.
    return (
        "You are an impartial judge. You will read two anonymized trading arguments "
        "(Argument A and Argument B) for {ticker} as of {as_of_date}.\n\n"
        "You do NOT know which is the buy case and which is the sell case. "
        "Your ONLY job is to name the argument whose evidence is stronger — "
        "cite indicator values / analyst signals / Kronos data by name.\n\n"
        "Use ONLY the evidence in the two arguments; do not use outside knowledge "
        "of later prices, earnings or news (look-ahead bias).\n\n"
        "Return JSON: {{winner: 'A'|'B'|'tie', confidence: 0..1, "
        "reasoning: 'why', key_factor: 'the single decider'}}"
    )


OVERRIDE_NOTE = (
    "\n\nOn this desk the debaters were asked whether there is a cited reason to move the measured "
    "probabilities, not which way the stock will go. Under each argument you are shown how far each "
    "cited line leans toward that argument's position against the base rate of the same place. A line "
    "within a few points of its base rate is not evidence. Prefer the argument whose cited lines "
    "actually lean; if neither has such lines, answer 'tie'."
)


def _override_note_band() -> str:
    from argos.learn.base_rates import MIN_LEAN_PTS
    return ("\n\nOn this desk the debaters were asked whether there is a cited reason to move the measured "
            "probabilities, not which way the stock will go. Under each argument you are shown, for each cited line, "
            "how far it leans toward that argument's position (the share of weeks that ended past the band in that "
            "direction minus the other, against the base rate of the same place) with a 95% margin. A line counts only "
            f"if its lean is larger than its margin and at least {MIN_LEAN_PTS:g} points. Rule only on lines that count: "
            "if neither argument has a line that counts for its position, answer 'tie'; if both do, prefer the one "
            "whose counting lines lean further.")


def _override() -> bool:
    from argos.nodes.debate import protocol
    return protocol()["prompt_set"] == "override"


def _format_prompt(state: FuseState) -> str:
    return _load_prompt().format(
        ticker=state["ticker"], as_of_date=state["as_of_date"],
    ) + (_note() if _override() else "")


def _anonymized_pair(bull: dict, bear: dict, seed_key: str = "") -> tuple[dict, dict, str]:
    """Return (arg_A, arg_B, mapping_key) where mapping_key tells the caller
    whether A is 'bull' or 'bear'. Order is randomized per call to prevent
    position bias in the judge's response.
    """
    # Deterministic-ish shuffle: pick side by hash of (ticker+date+run_id) so
    # a re-run of the same date gets the same anonymization → journal is
    # reproducible without leaking side into judgment.
    import hashlib
    h = int(hashlib.sha256(seed_key.encode("utf-8")).hexdigest()[:8], 16) if seed_key else None
    first_is_bull = (h % 2 == 0) if h is not None else (random.random() < 0.5)
    if first_is_bull:
        return bull, bear, "A=bull,B=bear"
    return bear, bull, "A=bear,B=bull"


def _note() -> str:
    from argos.desk_arms import card_lean
    return _override_note_band() if card_lean() == "band" else OVERRIDE_NOTE


def _support_text(s: dict) -> str:
    """How far an argument's cited lines lean (override prompt set), relative to its own position."""
    if s.get("unsupported"):
        return "No valid cited line: every claim in this argument is unsupported."
    if s.get("lean") == "band":
        return _support_text_band(s)
    lines = ["Cited lines and how far each leans (share of weeks that rose, against the base rate of the same place):"]
    lines += [f"- {x['id']}: {x['lean_pts']:+.1f} points toward this argument's position"
              + (f" (n = {x['n']:,})" if x.get("n") else "") for x in s.get("scored", [])]
    other = [i for i in s.get("valid", []) if i not in {x["id"] for x in s.get("scored", [])}]
    if other:
        lines.append(f"- without a measured lean: {', '.join(other)}")
    if s.get("unknown"):
        lines.append(f"- cited ids not found in the evidence: {', '.join(s['unknown'])}")
    return "\n".join(lines)


def _support_text_band(s: dict) -> str:
    lines = ["Cited lines and how far each leans toward this argument's position (share of weeks past the band in its "
             "direction minus the other, against the base rate of the same place, with a 95% margin):"]
    for x in s.get("scored", []):
        word = (x["verdict"] if x["verdict"] != "counts" else
                "counts for this argument's position" if x["lean_pts"] > 0 else "counts against this argument's position")
        lines.append(f"- {x['id']}: {x['lean_pts']:+.1f} points (margin ±{x['margin_pts']:.1f}, {x['n']:,} cases): {word}")
    other = [i for i in s.get("valid", []) if i not in {x["id"] for x in s.get("scored", [])}]
    if other:
        lines.append(f"- without a measured lean: {', '.join(other)}")
    if s.get("unknown"):
        lines.append(f"- cited ids not found in the evidence: {', '.join(s['unknown'])}")
    lines.append("Lines that count for this argument's position: " + (", ".join(s.get("counting") or []) or "none"))
    return "\n".join(lines)


def _fmt_arg(arg: dict) -> str:
    if not arg:
        return "(missing)"
    return (
        f"Strongest evidence: {arg.get('strongest_evidence','')}\n"
        f"Reasoning: {arg.get('reasoning','')}\n"
        f"Evidence summary: {arg.get('evidence_summary','')}"
    ) + (f"\n{_support_text(arg['support'])}" if arg.get("support") and _override() else "")


def judge_node(state: FuseState) -> dict:
    """Score bull vs bear blind and record the verdict."""
    agent_name = "judge"
    bull = state.get("bull_argument") or {}
    bear = state.get("bear_argument") or {}
    if not (bull and bear):
        logger.info("%s skipped — need both bull_argument and bear_argument", agent_name)
        return {}

    ticker = state["ticker"]
    logger.info("Running %s for %s as of %s", agent_name, ticker, state["as_of_date"])

    arg_a, arg_b, mapping = _anonymized_pair(
        bull, bear, seed_key=f"{state.get('ticker')}|{state.get('as_of_date')}")
    try:
        llm = get_llm(agent_name)
        structured = llm.with_structured_output(JudgeVerdict)
        system_prompt = _format_prompt(state)
        user_message = (
            f"# Anonymized Debate for {ticker} @ {state['as_of_date']}\n\n"
            f"## Argument A\n{_fmt_arg(arg_a)}\n\n"
            f"## Argument B\n{_fmt_arg(arg_b)}\n\n"
            f"Which argument is more evidence-supported? "
            f"Return your JSON verdict — 'A', 'B', or 'tie' with confidence 0..1."
        )
        import os
        if os.environ.get("ENTITY_MASK", "0").strip().lower() in ("1", "true", "yes", "on"):
            from argos.entity_mask import aliases_for, mask_text
            names = aliases_for(ticker)
            system_prompt = mask_text(system_prompt, ticker, state["as_of_date"], names)
            user_message = mask_text(user_message, ticker, state["as_of_date"], names)
        result: JudgeVerdict = structured.invoke([
            ("system", system_prompt), ("user", user_message),
        ])
        verdict = result.model_dump()

        # Map A/B back to bull/bear now that the LLM has answered
        if verdict["winner"] == "tie":
            verdict["winner_side"] = "tie"
        elif mapping == "A=bull,B=bear":
            verdict["winner_side"] = "bull" if verdict["winner"] == "A" else "bear"
        else:
            verdict["winner_side"] = "bear" if verdict["winner"] == "A" else "bull"

        logger.info("%s verdict: %s (%s) — conf %.2f",
                    agent_name, verdict["winner"], verdict["winner_side"], verdict["confidence"])

        existing_prompts = dict(state.get("analyst_prompts") or {})
        return {
            "judge_verdict": verdict,
            "analyst_prompts": {
                **existing_prompts,
                "judge": {"system": system_prompt, "user": user_message,
                          "anonymization": mapping},
            },
        }
    except Exception as e:  # noqa: BLE001
        error_msg = f"{agent_name} node failed: {e}"
        logger.error(error_msg)
        return {"judge_verdict": None, "errors": [error_msg]}
