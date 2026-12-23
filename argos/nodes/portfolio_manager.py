"""
Portfolio Manager node.

Final synthesis across all upstream outputs.
Cannot exceed the Risk Manager's max_position_size under any circumstance.
If vetoed, produces HOLD directly with the Risk Manager's reasoning —
but still captures the prompt for audit trail.
"""

from __future__ import annotations

import logging
from pathlib import Path

from argos.fundamentals import hard_reject
from argos.model_router import get_llm
from argos.portfolio.sizing import SizingInputs, compute_size
from argos.schemas import FinalDecision, FinalDecisionTrader, FinalDecisionZones
from argos.state import FuseState

logger = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).parents[2] / "prompts" / "portfolio_manager.md"
TRADER_PROMPT_PATH = Path(__file__).parents[2] / "prompts" / "portfolio_manager_trader.md"

# Terminal defaults (`LONG_TERM_CONFIG` in nepse-quant-terminal). Applied
# to every fresh BUY that the LLM doesn't override with a specific value.
# These match the audited horizon: 40-day hold, -8% hard stop, -10% trail.
DEFAULT_HOLD_BARS = 40
DEFAULT_STOP_PCT = 0.08
DEFAULT_TRAIL_ATR = 3.0     # Chandelier-style trail: 3×ATR (~10% at 3% ATR)


def _exit_settings() -> dict:
    """Stop/target/trail/time defaults from the trader's account settings
    (argos.positions), falling back to the module defaults."""
    try:
        from argos.positions.service import get_settings
        s = get_settings()
        return {"stop_atr_mult": s.stop_atr_mult, "target_r": s.target_r,
                "trail_atr_mult": s.trail_atr_mult or DEFAULT_TRAIL_ATR,
                "time_stop_bars": s.time_stop_bars}
    except Exception:  # noqa: BLE001
        return {"stop_atr_mult": 2.0, "target_r": 2.0,
                "trail_atr_mult": DEFAULT_TRAIL_ATR, "time_stop_bars": DEFAULT_HOLD_BARS}


def _round_trip_cost() -> float:
    """Decimal round-trip cost: ~0.10% US (spread+slippage), ~0.83% NEPSE."""
    try:
        from argos.market import is_nepse
        return 0.0083 if is_nepse() else 0.0010
    except Exception:  # noqa: BLE001
        return 0.0010


def _load_prompt() -> str:
    from argos.desk_arms import desk_style
    path = TRADER_PROMPT_PATH if desk_style() == "trader" else PROMPT_PATH
    return path.read_text(encoding="utf-8")


def _zone_means_for(state: FuseState, band: dict) -> dict:
    """The stock's own average move in each zone, from ~3 years of closes up to the decision date."""
    from argos.data.ohlcv_loader import load_ohlcv
    from argos.desk_arms import zone_means
    bars = load_ohlcv(state["ticker"], state["as_of_date"], lookback_days=1100)["ohlcv"]
    return zone_means([b["close"] for b in bars], band["bars"], band["hold_band_pct"], band["critical_pct"])


def _agent_numbers(state: FuseState) -> list[str]:
    """One line per committee member, with its numbers, for the trader desk's rationale."""
    out = []
    for name in ("fundamentals", "sentiment", "technicals"):
        sig = state.get(f"{name}_signal") or {}
        if sig:
            snap = sig.get("indicator_snapshot") or {}
            extra = f", net bias {snap['net_bias_score']:+.2f}" if snap.get("net_bias_score") is not None else ""
            out.append(f"{name.capitalize()}: {sig.get('signal', '?')} (conf {float(sig.get('confidence') or 0):.2f}{extra})")
    k = state.get("kronos_forecast") or {}
    if k.get("predicted_move_pct") is not None:
        out.append(f"Kronos: forecast move {float(k['predicted_move_pct']):+.2f}%"
                   + (f", 1-2 day {float(k['short_horizon_pct']):+.2f}%" if k.get("short_horizon_pct") is not None else ""))
    for side in ("bull", "bear"):
        a = state.get(f"{side}_argument") or {}
        if a:
            out.append(f"{side.capitalize()}: confidence {float(a.get('confidence') or 0):.2f}")
    j = state.get("judge_verdict") or {}
    if j:
        out.append(f"Judge: {j.get('winner_side', '?')} (conf {float(j.get('confidence') or 0):.2f})")
    rv = state.get("risk_verdict") or {}
    if rv.get("risk_flags") is not None:
        out.append(f"Risk: flags {', '.join(rv['risk_flags']) or 'none'} -> size {float(rv.get('max_position_size') or 0):.1%}")
    return out


def _format_prompt(state: FuseState) -> str:
    return _load_prompt().format(
        ticker=state["ticker"],
        as_of_date=state["as_of_date"],
    )


def _clip(text: object, n: int) -> str:
    t = " ".join(str(text or "").split())
    return t if len(t) <= n else t[: n - 1] + "…"


def _signal_line(name: str, sig: dict | None) -> str:
    if not sig:
        return f"- {name}: (no output)"
    head = sig.get("signal") or sig.get("position") or "?"
    conf = sig.get("confidence")
    conf_s = f"{float(conf):.2f}" if isinstance(conf, (int, float)) else "?"
    factors = "; ".join(_clip(f, 90) for f in (sig.get("key_factors") or [])[:3])
    line = f"- {name}: {head} (conf {conf_s})"
    if factors:
        line += f" — {factors}"
    why = sig.get("reasoning")
    if why:
        line += f"\n    why: {_clip(why, 280)}"
    return line


def _technicals_numbers(sig: dict | None) -> str:
    snap = (sig or {}).get("indicator_snapshot") or {}
    if not snap:
        return ""
    mom, trend, vol = snap.get("momentum") or {}, snap.get("trend") or {}, snap.get("volatility") or {}
    def f(x, nd=2):
        return f"{x:.{nd}f}" if isinstance(x, (int, float)) else "n/a"
    return (f"    numbers: RSI14 {f(mom.get('rsi_14'), 1)} · MACD hist {f(trend.get('macd_hist'))} · "
            f"ADX {f(trend.get('adx_14'), 1)} · ATR% {f(vol.get('atr_pct'))} · "
            f"vol20d {f(vol.get('realized_vol_20d_ann'), 1)}% · net bias {f(snap.get('net_bias_score'))}")


def _build_full_trail(state: FuseState) -> str:
    """Compact digest of every upstream output for the Portfolio Manager.

    The old version pasted each upstream dict verbatim — including the
    full multi-timeframe indicator snapshot — and then the debate a second
    time; the PM prompt was ~35 KB (~37% of all tokens spent). The PM needs
    each voice's call, confidence, top factors and a short why; the full
    objects stay in the journal for audit.
    """
    lines = [
        _signal_line("Fundamentals", state.get("fundamentals_signal")),
        _signal_line("Sentiment", state.get("sentiment_signal")),
        _signal_line("Technicals", state.get("technicals_signal")),
    ]
    nums = _technicals_numbers(state.get("technicals_signal"))
    if nums:
        lines.append(nums)
    for key, name in (("bull_argument", "Bull (final round)"),
                      ("bear_argument", "Bear (final round)")):
        arg = state.get(key) or {}
        if arg:
            lines.append(
                f"- {name}: {arg.get('position', '?')} (conf {float(arg.get('confidence', 0)):.2f})"
                f"\n    strongest evidence: {_clip(arg.get('strongest_evidence'), 220)}"
                f"\n    why: {_clip(arg.get('reasoning'), 280)}")
        else:
            lines.append(f"- {name}: (no output)")
    return "\n".join(lines)


def _extract_atr_pct(state: FuseState) -> float | None:
    """Pull atr_pct from the technicals signal's indicator_snapshot so the LLM
    can size stops in real percentage terms."""
    ts = state.get("technicals_signal") or {}
    snap = ts.get("indicator_snapshot") or {}
    vol = snap.get("volatility") or {}
    return vol.get("atr_pct")


def _build_debate_summary(state: FuseState) -> str:
    """Earlier debate rounds only — the final round is already in the
    digest. Returns "" for a single-round debate (the default)."""
    transcript = state.get("debate_transcript", []) or []
    if not transcript:
        return ""
    last_round = max((e.get("round", 1) for e in transcript), default=1)
    earlier = [e for e in transcript if e.get("round", 1) < last_round]
    if not earlier:
        return ""
    parts = []
    for entry in earlier:
        side = entry.get("side", "?").upper()
        pos = entry.get("position", "?")
        conf = entry.get("confidence", 0)
        evidence = entry.get("strongest_evidence", "")
        reasoning = entry.get("reasoning", "")
        parts.append(
            f"[Round {entry.get('round', 1)} — {side}] "
            f"position={pos} confidence={conf:.2f}\n"
            f"  Strongest evidence: {evidence}\n"
            f"  Reasoning: {reasoning}"
        )
    return "\n\n".join(parts)


def portfolio_manager_node(state: FuseState) -> dict:
    """Run the Portfolio Manager agent — final synthesis."""
    agent_name = "portfolio_manager"
    ticker = state["ticker"]
    logger.info(
        "Running %s for %s as of %s",
        agent_name,
        ticker,
        state["as_of_date"],
    )

    # ── Bank fundamentals hard-reject (item 5) ──────────────────────
    # If the latest quarterly filing fails a regulatory / distress gate
    # (CAR < 8.5%, NPL > 6%, negative net profit), skip the LLM and emit
    # a forced HOLD. Applies to banks, dev-banks, finance cos, MFI.
    reject = hard_reject(ticker)
    if reject and reject.get("rejected"):
        why = "; ".join(reject.get("reasons") or [])
        logger.info("%s HARD-REJECT %s (%s): %s",
                    agent_name, ticker, reject.get("quarter", "?"), why)
        return {
            "final_decision": {
                "action": "hold",
                "confidence": 0.0,
                "position_size": 0.0,
                "rationale": f"Hard-reject: {why}",
                "dissent_notes": (f"Fundamentals hard-reject (sector "
                                  f"{reject.get('sector')}): {why}"),
            },
        }

    try:
        from argos import desk_arms
        arm = desk_arms.arm_signature()
        long_short = arm["pm_actions"] == "long_short"
        bands_text, bands_meta, zone_prior = "", None, None
        if arm["pm_bands"]:
            ms = state.get("move_size") or {}
            if (arm["pm_zone_prior"] == "move_size"
                    and ms.get("horizon") == desk_arms.horizon_key(state.get("horizon_days"))):
                zone_prior = ms.get("zone_prior")
            bands_text, bands_meta = desk_arms.bands_block(
                arm["pm_bands"], state.get("horizon_days"), long_short, prior=zone_prior)
        schema = FinalDecisionZones if bands_meta else FinalDecision
        trader = desk_arms.desk_style() == "trader"
        if trader:
            if zone_prior is None:  # outside the pregate's move-size gate the state has no forecast
                from argos.learn import move_size
                fc = move_size.forecast(ticker, state["as_of_date"], desk_arms.horizon_key(state.get("horizon_days")))
                zone_prior = (fc or {}).get("zone_prior")
            bands_text, bands_meta = desk_arms.bands_block(
                arm["pm_bands"], state.get("horizon_days"), long_short, prior=zone_prior, prior_rule="evidence")
            schema = FinalDecisionTrader
            means = _zone_means_for(state, bands_meta)
            if desk_arms.trader_pm() == "prior":
                return {"final_decision": _trader_prior_decision(state, zone_prior, means, bands_meta, arm)}

        llm = get_llm(agent_name)
        structured_llm = llm.with_structured_output(schema)
        system_prompt = _format_prompt(state)

        full_trail = _build_full_trail(state)
        debate_summary = _build_debate_summary(state)
        risk_verdict = state.get("risk_verdict") or {}
        judge = state.get("judge_verdict") or {}
        atr_pct = _extract_atr_pct(state)

        # U3: concrete exit guidance from the trader's account settings — the
        # SAME stop multiple the sizer uses (it used to suggest 1.5×ATR while
        # sizing assumed 2×ATR), target = target_r × stop, settings trail/time.
        xs = _exit_settings()
        rt_cost = _round_trip_cost()
        if atr_pct is not None:
            stop_frac = xs["stop_atr_mult"] * atr_pct / 100
            atr_block = (
                f"## Volatility for stop-sizing\n"
                f"ATR% (current): {atr_pct:.2f}%\n"
                f"  - Suggested stop_loss_pct: {stop_frac:.4f} ({xs['stop_atr_mult']}×ATR)\n"
                f"  - Suggested take_profit_pct: {xs['target_r'] * stop_frac:.4f} ({xs['target_r']}R)\n"
                f"  - Suggested trailing_stop_atr: {xs['trail_atr_mult']}\n"
                f"  - Suggested time_stop_bars: {xs['time_stop_bars']}\n"
                f"  - Round-trip cost (decimal): {rt_cost:.4f}\n"
            )
        else:
            atr_block = (
                "## Volatility for stop-sizing\nATR% unavailable — stop_loss_pct 0.08, "
                f"take_profit_pct {0.08 * xs['target_r']:.2f}, trailing_stop_atr {xs['trail_atr_mult']}, "
                f"time_stop_bars {xs['time_stop_bars']}, round-trip cost {rt_cost:.4f}.\n"
            )

        judge_block = ""
        if judge:
            judge_block = (
                f"## Blind Judge Verdict (bias-corrected — weight this heavily)\n"
                f"Winner (blind): {judge.get('winner')}  ->  actual side: {judge.get('winner_side')}\n"
                f"Confidence: {judge.get('confidence', 0):.2f}\n"
                f"Key factor: {judge.get('key_factor', '')}\n"
                f"Reasoning: {judge.get('reasoning', '')}\n\n"
            )

        # P17: expose multi-horizon direction/profit projections to the LLM
        mhf = state.get("multi_horizon_forecast") or {}
        mhf_block = ""
        if mhf and mhf.get("horizons"):
            hz = mhf["horizons"]
            def _fmt(h):
                return (f"    {h['direction']:>4s}  p_up={h['probability_up']:.2f}  "
                        f"expected {h['expected_return_pct']:+.2f}%  "
                        f"band [p10={h['p10_return_pct']:+.2f}%, p90={h['p90_return_pct']:+.2f}%]  "
                        f"conf {h['confidence']:.2f}")
            mhf_block = (
                f"## Multi-Horizon Forecast (deterministic, no-LLM projections)\n"
                f"  1-day:  {_fmt(hz['1d'])}\n"
                f"  1-week: {_fmt(hz['1w'])}\n"
                f"  1-month:{_fmt(hz['1m'])}\n"
                f"Prefer setups where 1d AND 1w agree in direction. If they disagree,\n"
                f"trust 1w (more predictable) unless you can name a specific 1d catalyst.\n\n"
            )
        _kt = (state.get("kronos_forecast") or {}).get("tier")
        if _kt:  # BRAIN_KRONOS=tier|hint
            from argos.desk_arms import kronos_text
            mhf_block += kronos_text(state["kronos_forecast"], state["as_of_date"]) + "\n\n"

        # ── Trader-intent framing: entry vs manage mode ──────────────────
        # The caller tells us whether this is an entry decision (flat,
        # considering a BUY for a specific horizon) or a position-management
        # decision (we already hold, considering SELL vs HOLD). We constrain
        # the valid action set accordingly so the LLM can't propose BUY
        # on a position we already own, or SELL on something we don't hold.
        holding_mode = str(state.get("holding_mode") or "entry").lower()
        horizon_days = state.get("horizon_days")
        if holding_mode == "manage":
            intent_block = (
                "## Trader intent — POSITION MANAGEMENT\n"
                f"We ALREADY HOLD {state['ticker']}. Today's question is:\n"
                "  do we continue to HOLD, or do we SELL now?\n"
                "Valid final actions: 'hold' or 'sell'. DO NOT output 'buy'.\n"
                "Frame your reasoning around: has the thesis that put us in\n"
                "this position broken? Is the exit plan still valid? Has the\n"
                "risk/reward from here changed?\n"
                "Since we are already in, horizon is not an input — the\n"
                "original exit plan governs when we leave.\n"
            )
        elif long_short:  # "entry", F0: shorts allowed from flat
            hz_phrase = (
                f"We plan to hold for {horizon_days} trading day(s) if we enter."
                if isinstance(horizon_days, int) and horizon_days > 0
                else "Horizon unspecified — assume a 1-week (5 trading day) default."
            )
            intent_block = (
                "## Trader intent — ENTRY DECISION (long or short)\n"
                f"We are FLAT on {state['ticker']}. Today's question is:\n"
                "  do we BUY (open a long), SELL (open a SHORT: we profit if the\n"
                "  price falls), or HOLD (stand aside)?\n"
                "Valid final actions: 'buy', 'sell' or 'hold'. A bearish case is\n"
                "a reason to SELL short, not only a reason to stand aside.\n"
                f"{hz_phrase}\n"
                "Pick the horizon in the multi-horizon forecast that most\n"
                "closely matches the intended hold and weight it heaviest.\n"
                "For a SELL, the exit plan is mirrored: stop_loss_pct is how far\n"
                "ABOVE entry we cover, take_profit_pct how far BELOW.\n"
            )
        else:  # "entry"
            hz_phrase = (
                f"We plan to hold for {horizon_days} trading day(s) if we enter."
                if isinstance(horizon_days, int) and horizon_days > 0
                else "Horizon unspecified — assume a 1-week (5 trading day) default."
            )
            intent_block = (
                "## Trader intent — ENTRY DECISION\n"
                f"We are FLAT on {state['ticker']}. Today's question is:\n"
                f"  do we BUY (and hold for the intended horizon), or do\n"
                "  we HOLD (stand aside)?\n"
                "Valid final actions: 'buy' or 'hold'. DO NOT output 'sell'\n"
                "(we have nothing to sell).\n"
                f"{hz_phrase}\n"
                "Pick the horizon in the multi-horizon forecast that most\n"
                "closely matches the intended hold and weight it heaviest.\n"
                "Call out explicitly in your reasoning: 'For a {hz}-day hold,\n"
                "the expected move is X% and the risk/reward is Y.'\n"
            )

        user_message = (
            f"Final decision for {state['ticker']} as of {state['as_of_date']}.\n\n"
            f"{intent_block}\n"
            f"## Committee Digest\n{full_trail}\n\n"
            + (f"## Earlier Debate Rounds\n{debate_summary}\n\n" if debate_summary else "")
            + f"{mhf_block}"
            f"{judge_block}"
            f"{atr_block}\n"
            f"## Risk Manager Constraint\n"
            f"Max position size: {risk_verdict.get('max_position_size', 0.0)}\n"
            f"Veto: {risk_verdict.get('veto', False)}\n"
            f"Risk reasoning: {risk_verdict.get('reasoning', '')}\n"
            + (f"Advisory risk flags (not a veto — weigh them): "
               f"{', '.join(risk_verdict['advisory_votes']) or 'none'}\n"
               if risk_verdict.get("advisory_votes") is not None else "")
            + "\n"
            + (f"{bands_text}\n" if bands_text else "")
            + f"Synthesize everything into your final decision INCLUDING the exit plan "
            f"(stop_loss_pct, take_profit_pct, trailing_stop_atr, time_stop_bars). "
            f"On HOLD, set all exit fields to null."
        )

        result: FinalDecision = structured_llm.invoke([
            ("system", system_prompt),
            ("user", user_message),
        ])

        decision_dict = result.model_dump()
        if bands_meta:
            rule = arm["pm_decision_rule"]
            trace = {"action_llm": decision_dict["action"], "rule": rule, "bands": bands_meta}
            if zone_prior:
                trace["zone_prior"] = zone_prior
            if trader:
                action_rule, detail = desk_arms.trader_action(decision_dict.get("zone_probs") or {}, means)
                trace.update(detail, rule="trader_expected_return", action_rule=action_rule)
                decision_dict["action"] = action_rule
            elif rule == "zone_bayes":
                action_rule, detail = desk_arms.zone_bayes(decision_dict.get("zone_probs") or {}, long_short)
                trace.update(detail, action_rule=action_rule)
                decision_dict["action"] = action_rule
            else:
                trace["probs_normalized"] = desk_arms.normalize(decision_dict.get("zone_probs") or {})
            decision_dict["decision_trace"] = trace
        decision_dict["arm"] = arm

        # ── U2: override the LLM's guess with Kelly-fractional sizing ──
        # The LLM is bad at translating "conviction" into a fraction of
        # capital. We compute the size from evidence — Kelly-fractional on
        # edge/variance, then multiplied by an agent-agreement conviction
        # factor and capped by the risk manager's max.
        snap = (state.get("technicals_signal") or {}).get("indicator_snapshot") or {}
        kronos = state.get("kronos_forecast") or {}
        sizing_inputs = SizingInputs(
            action=decision_dict["action"],
            net_bias_score=float(snap.get("net_bias_score") or 0.0),
            kronos_direction=float(kronos.get("direction_score") or 0.0),
            kronos_short_pct=kronos.get("short_horizon_pct"),
            atr_pct=(snap.get("volatility") or {}).get("atr_pct"),
            bull_conf=float((state.get("bull_argument") or {}).get("confidence", 0.0)),
            bear_conf=float((state.get("bear_argument") or {}).get("confidence", 0.0)),
            judge_confidence=float((state.get("judge_verdict") or {}).get("confidence", 0.5)),
            judge_side=(state.get("judge_verdict") or {}).get("winner_side", "tie"),
            risk_max_position_size=float(risk_verdict.get("max_position_size", 0.0)),
            realized_vol_20d_ann=(snap.get("volatility") or {}).get("realized_vol_20d_ann"),
            horizon_days=int(state.get("horizon_days") or 5),
            kronos_available=bool(kronos),
        )
        kelly_out = compute_size(sizing_inputs)
        llm_size = decision_dict["position_size"]
        decision_dict["position_size"] = kelly_out["size"]
        if trader:  # risk already shrank the size per flag; never zero on a trade
            decision_dict["position_size"] = (float(risk_verdict.get("max_position_size") or 0.0)
                                              if decision_dict["action"] != "hold" else 0.0)
        decision_dict["sizing_trace"] = kelly_out
        decision_dict["sizing_llm_original"] = llm_size

        # ── Item 6: inject terminal-style hold/stop/trail defaults on BUY ──
        # Only fill fields the LLM left null. The LLM keeps authority to
        # override with a specific, reasoned value.
        if decision_dict["action"] in ("buy", "sell") and decision_dict["position_size"] > 0:
            if decision_dict.get("stop_loss_pct") is None:
                # Stop consistent with the sizing rule (2×ATR); flat 8% only
                # if the sizer couldn't compute a distance.
                decision_dict["stop_loss_pct"] = (
                    kelly_out.get("stop_distance_pct") or DEFAULT_STOP_PCT)
            xs = _exit_settings()
            if decision_dict.get("trailing_stop_atr") is None:
                decision_dict["trailing_stop_atr"] = xs["trail_atr_mult"] or DEFAULT_TRAIL_ATR
            if decision_dict.get("time_stop_bars") is None:
                decision_dict["time_stop_bars"] = xs["time_stop_bars"] or DEFAULT_HOLD_BARS
            if decision_dict.get("take_profit_pct") is None:
                # target = target_r × stop (2R default) — consistent with the
                # trade plan card instead of leaving the target empty.
                decision_dict["take_profit_pct"] = round(
                    xs["target_r"] * float(decision_dict["stop_loss_pct"]), 4)

        logger.info(
            "%s decision: %s (conf %.2f)  |  size: LLM %.3f -> Kelly %.3f  (edge %+.2f%%, agreement %.2f)",
            agent_name, decision_dict["action"], decision_dict["confidence"],
            llm_size, kelly_out["size"], kelly_out.get("edge_pct", 0),
            kelly_out.get("agent_agreement", 0),
        )

        # Capture prompt for audit trail
        existing_prompts = dict(state.get("analyst_prompts") or {})

        return {
            "final_decision": decision_dict,
            "analyst_prompts": {
                **existing_prompts,
                "portfolio_manager": {"system": system_prompt, "user": user_message},
            },
        }

    except Exception as e:
        error_msg = f"{agent_name} node failed: {e}"
        logger.error(error_msg)
        # Emit a defensive HOLD rather than None so the journal always has a
        # decision and downstream code (backtest driver, simulator) doesn't
        # need to special-case failed runs.
        return {
            "final_decision": {
                "action": "hold",
                "confidence": 0.0,
                "position_size": 0.0,
                "rationale": f"Portfolio manager errored: {e}. "
                             f"Defaulting to HOLD.",
                "dissent_notes": "Upstream or LLM failure — no live decision.",
            },
            "errors": [error_msg],
        }


def _trader_prior_decision(state: FuseState, zone_prior, means: dict, bands_meta: dict, arm: dict) -> dict:
    """TRADER_PM=prior: the move-size zone prior decides, no LLM (0 tokens)."""
    from argos import desk_arms
    agents = _agent_numbers(state)
    if not zone_prior:
        return {"action": "hold", "confidence": 0.0, "position_size": 0.0, "arm": arm,
                "rationale": "No move-size forecast for this stock and date; nothing to price the trade with.",
                "decision_trace": {"rule": "trader_expected_return", "reason": "no zone prior",
                                   "agents": agents}}
    action, detail = desk_arms.trader_action(zone_prior, means)
    p_side = {"buy": detail["p_rise"], "sell": detail["p_fall"]}.get(action, 1 - detail["p_rise"] - detail["p_fall"])
    rv = state.get("risk_verdict") or {}
    size = float(rv.get("max_position_size") or 0.0) if action != "hold" else 0.0
    hb = bands_meta["hold_band_pct"]
    head = (f"{action.upper()}: {detail['p_rise']:.0%} chance of a rise of {hb}% or more, "
            f"{detail['p_fall']:.0%} chance of a fall of {hb}% or more over {bands_meta['bars']} sessions; "
            f"expected move {detail['expected_move_pct']:+.2f}% vs cost {detail['cost_pct']:.2f}%"
            + (f"; size {size:.1%}." if action != "hold" else "; neither side is worth playing."))
    return {"action": action, "confidence": round(p_side, 4), "position_size": round(size, 4), "arm": arm,
            "rationale": head + "\n" + "\n".join(agents),
            "zone_probs": detail["probs_normalized"],
            "decision_trace": {**detail, "rule": "trader_expected_return", "action_rule": action,
                               "source": "move_size_prior", "bands": bands_meta, "agents": agents}}


def veto_short_circuit(state: FuseState) -> dict:
    """Short-circuit path when Risk Manager vetoes — produces HOLD immediately."""
    logger.info("Veto short-circuit: producing HOLD decision without Portfolio Manager")
    risk_verdict = state.get("risk_verdict", {})
    return {
        "final_decision": {
            "action": "hold",
            "confidence": 0.0,
            "position_size": 0.0,
            "rationale": f"Trade vetoed by Risk Manager. {risk_verdict.get('reasoning', '')}",
            "dissent_notes": "Risk Manager exercised veto authority.",
        }
    }
