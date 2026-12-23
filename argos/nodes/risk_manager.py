"""
Risk Manager node.

Reviews the Bull/Bear debate, has UNCONDITIONAL VETO AUTHORITY.
When vetoed, the graph short-circuits — Portfolio Manager is skipped and
final_decision is set directly to HOLD.

RISK_MODE (ablation arm, CLAUDE.md):
  rules (default)  the panel's first vote comes from the deterministic trade
                   plan (argos.plan.build_plan): veto when the plan sizes to
                   0 shares (heat / sector / cash cap) or earnings fall inside
                   the planned hold; max_position_size = plan notional ÷
                   equity. 0 tokens. The other rule votes are unchanged.
  llm              the original LLM risk review supplies that first vote.
The veto has always been a rule-majority (the LLM was one vote of ~7), so
the rules arm removes ~6k prompt characters per decision without changing
who decides.
"""

from __future__ import annotations

import logging
from pathlib import Path

from argos.model_router import get_llm
from argos.schemas import RiskVerdict
from argos.state import FuseState

logger = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).parents[2] / "prompts" / "risk_manager.md"


def _load_prompt() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


def _format_prompt(state: FuseState) -> str:
    return _load_prompt().format(
        ticker=state["ticker"],
        as_of_date=state["as_of_date"],
    )


def _risk_mode() -> str:
    import os
    m = os.environ.get("RISK_MODE", "rules").strip().lower()
    return m if m in ("rules", "llm") else "rules"


def _rules_verdict(state: FuseState) -> dict:
    """Deterministic first vote + size from the zero-LLM trade plan."""
    from argos.plan import build_plan
    from argos.positions.service import get_settings
    if _is_backtest(state):
        # Past dates must not see today's account or open positions: size
        # against a fixed default account with an empty book (recorded below).
        from argos.positions.models import Settings
        settings = Settings()
        eq0 = float(settings.equity)
        plan_kw = {"book": {"sizing_equity": eq0, "cash_estimate": eq0,
                            "remaining_risk_budget": settings.max_open_risk_pct * eq0},
                   "open_positions": []}
    else:
        settings = get_settings()
        plan_kw = {}
    try:
        from argos.desk_arms import risk_hold
        if risk_hold() == "horizon":
            settings = settings.model_copy(update={"time_stop_bars": int(state.get("horizon_days") or 5)})
        plan = build_plan(state["ticker"], settings, as_of=state["as_of_date"], **plan_kw)
    except Exception as e:  # noqa: BLE001
        from argos.desk_arms import desk_style
        if desk_style() == "trader":  # no plan is not a reason to stand aside; _finalize sizes from the fallback
            return {"veto": False, "max_position_size": 0.0, "normal_size": 0.0, "mode": "rules",
                    "plan_flags": ["plan_unavailable"], "reasoning": f"Trade plan unavailable ({e})."}
        return {"veto": False, "max_position_size": 0.0, "mode": "rules",
                "reasoning": f"Rule-based risk: trade plan unavailable ({e}); no size approved.",
                "risk_factors": ["plan_unavailable"]}
    eq = float(settings.equity or 0.0)
    size = min(1.0, max(0.0, float(plan.get("notional") or 0.0) / eq)) if eq else 0.0
    high = [w for w in plan.get("warnings") or [] if w.get("severity") == "high"]
    veto_codes = {"zero_shares", "earnings_inside_hold"}
    veto = any(w.get("code") in veto_codes for w in high)
    from argos.desk_arms import desk_style
    trader = desk_style() == "trader"
    if trader:  # plan warnings become flags that shrink the size in _finalize
        veto = False
    factors = [w["code"] for w in (plan.get("warnings") or [])][:3]
    reasoning = (
        f"Rule-based risk (no LLM): plan sizes {plan.get('shares')} shares, "
        f"${plan.get('risk_dollars')} at risk, notional ${plan.get('notional')} "
        f"= {size:.1%} of ${eq:,.0f} equity. "
        + ("Vetoed: " + "; ".join(w["message"] for w in high if w.get("code") in veto_codes)
           if veto else "No hard risk flag.")
    )
    return {"veto": veto, "max_position_size": 0.0 if veto else round(size, 4),
            "reasoning": reasoning, "risk_factors": factors, "mode": "rules",
            "plan_id": plan.get("plan_id") or plan.get("id"),
            "account": "experiment_default" if plan_kw else "live_settings",
            "plan_hold_bars": int(settings.time_stop_bars),
            **({"normal_size": round(size, 4), "plan_flags": [w["code"] for w in high]} if trader else {})}


def _market() -> str:
    try:
        from argos.market import current_market
        return current_market()
    except Exception:  # noqa: BLE001
        return "nasdaq"


def _is_backtest(state) -> bool:
    """A run dated before the live session: every input must be as-of that date."""
    from argos.market_calendar import is_live_as_of
    return not is_live_as_of(state.get("as_of_date"), _market())


def _us_regime(as_of: str) -> dict | None:
    """Causal US regime (SPY trend, VIX percentile, sector breadth) as of the
    decision date — argos.regime uses only bars up to `as_of`."""
    try:
        from argos.regime import current_regime as us_regime
        r = us_regime(as_of)
        return r if r.get("ok") else None
    except Exception:  # noqa: BLE001
        return None


def risk_manager_node(state: FuseState) -> dict:
    """Run the Risk Manager agent."""
    agent_name = "risk_manager"
    logger.info(
        "Running %s for %s as of %s",
        agent_name,
        state["ticker"],
        state["as_of_date"],
    )

    if _risk_mode() == "rules":
        try:
            verdict_dict = _rules_verdict(state)
            return _finalize(state, verdict_dict, base_veto=bool(verdict_dict["veto"]),
                             prompts={"system": "", "user": "", "skipped": "rules_mode"})
        except Exception as e:  # noqa: BLE001
            error_msg = f"{agent_name} (rules) failed: {e}"
            logger.error(error_msg)
            return {"risk_verdict": None, "errors": [error_msg]}

    try:
        llm = get_llm(agent_name)
        structured_llm = llm.with_structured_output(RiskVerdict)
        system_prompt = _format_prompt(state)

        # Build context from debate outputs
        bull = state.get("bull_argument", {})
        bear = state.get("bear_argument", {})
        portfolio = state.get("portfolio_state", {})

        # Format debate transcript for context
        transcript = state.get("debate_transcript", [])
        transcript_text = ""
        if transcript:
            parts = []
            for entry in transcript:
                side = entry.get("side", "?").upper()
                pos = entry.get("position", "?")
                conf = entry.get("confidence", 0)
                evidence = entry.get("strongest_evidence", "")
                parts.append(f"[{side}] position={pos} confidence={conf:.2f}\n  Evidence: {evidence}")
            transcript_text = "\n\n".join(parts)

        user_message = (
            f"Risk review for {state['ticker']} as of {state['as_of_date']}.\n\n"
            f"## Bull Argument\n{bull}\n\n"
            f"## Bear Argument\n{bear}\n\n"
            f"## Debate Transcript\n{transcript_text or '(No transcript available)'}\n\n"
            f"## Portfolio State\n{portfolio or '(No portfolio state — first run)'}\n\n"
            f"Assess risk and render your verdict."
        )

        result: RiskVerdict = structured_llm.invoke([
            ("system", system_prompt),
            ("user", user_message),
        ])

        verdict_dict = result.model_dump()
        verdict_dict["mode"] = "llm"
        return _finalize(state, verdict_dict, base_veto=bool(result.veto),
                         prompts={"system": system_prompt, "user": user_message})

    except Exception as e:
        error_msg = f"{agent_name} node failed: {e}"
        logger.error(error_msg)
        return {
            "risk_verdict": None,
            "errors": [error_msg],
        }


def _finalize(state: FuseState, verdict_dict: dict, base_veto: bool, prompts: dict) -> dict:
    """Shared rule-vote panel for both modes."""
    agent_name = "risk_manager"
    # ── U9 + P5 + P7: augmented rule-voted veto ────────────────────
    # Vote panel now has 6 checks: LLM, mixed-debate, vol-ambiguity,
    # sector-cap, market-breadth, corporate-action-nearby. Threshold
    # scales with panel size (~1/3 must veto) — corporate-action is
    # always a HARD single-vote veto because ex-dates are certain.
    votes = _compute_rule_votes(state, verdict_dict)
    veto_count = sum(1 for v in votes if v["veto"])
    from argos.desk_arms import TRADER_MIN_SIZE_FRAC, desk_style, trader_size
    if desk_style() == "trader":
        # DESK_STYLE=trader: no veto; every fired vote and plan warning is a flag
        # that shrinks the size, never below TRADER_MIN_SIZE_FRAC of normal.
        flags = list(verdict_dict.get("plan_flags") or []) + [
            v["name"] for v in votes if v["veto"] and v["name"] not in ("plan", "llm")]
        verdict_dict.update(veto=False, veto_votes=votes, veto_count=veto_count, risk_flags=flags,
                            max_position_size=round(trader_size(float(verdict_dict.get("normal_size")
                                                                      or verdict_dict.get("max_position_size") or 0), flags), 4),
                            size_rule=f"normal x 0.75 per flag, floor {TRADER_MIN_SIZE_FRAC:.0%} of normal")
        verdict_dict["reasoning"] = (verdict_dict.get("reasoning") or "") + (
            f" Trader desk: {len(flags)} risk flag(s) ({', '.join(flags) or 'none'}) shrink the size "
            f"to {verdict_dict['max_position_size']:.1%}; no veto.")
        existing_prompts = dict(state.get("analyst_prompts") or {})
        return {"risk_verdict": verdict_dict,
                "analyst_prompts": {**existing_prompts, "risk_manager": prompts}}
    veto_threshold = _threshold_for(votes)
    corporate_action_veto = any(
        v["name"] == "corporate_action_nearby" and v["veto"] for v in votes
    )
    final_veto = veto_count >= veto_threshold or corporate_action_veto
    from argos.desk_arms import risk_veto_scope
    if risk_veto_scope() == "hard":
        # F1: only hard facts block. Rules mode's own veto is zero shares /
        # earnings inside the hold; an LLM risk veto is an opinion, so advisory.
        panel_veto = final_veto
        final_veto = corporate_action_veto or (verdict_dict.get("mode") == "rules" and base_veto)
        verdict_dict["veto_scope"] = "hard"
        verdict_dict["panel_veto_would_have_been"] = panel_veto
        verdict_dict["advisory_votes"] = [v["name"] for v in votes if v["veto"]]
        base_veto = final_veto  # keep the size cap; do not zero it for advisory votes
    verdict_dict["veto"] = final_veto
    verdict_dict["veto_votes"] = votes
    verdict_dict["veto_count"] = veto_count

    if not final_veto and base_veto:
        # LLM said veto but rules cleared → keep LLM's max_position_size cap
        # but allow the trade. Log the disagreement.
        logger.info("%s: LLM voted VETO but %d/4 rule votes agreed → trade proceeds (soft-vetoed)",
                    agent_name, veto_count)
    if final_veto and not base_veto:
        logger.info("%s: LLM approved but %d/4 rule votes triggered → HARD VETO",
                    agent_name, veto_count)
        verdict_dict["max_position_size"] = 0.0

    logger.info(
        "%s verdict: veto=%s (votes=%d/4), max_size=%.2f",
        agent_name, verdict_dict["veto"], veto_count, verdict_dict["max_position_size"],
    )

    existing_prompts = dict(state.get("analyst_prompts") or {})
    return {
        "risk_verdict": verdict_dict,
        "analyst_prompts": {
            **existing_prompts,
            "risk_manager": prompts,
        },
    }


def _compute_rule_votes(state: FuseState, llm_verdict: dict) -> list[dict]:
    """Four independent, cheap veto checks that run alongside the LLM.

    Each returns {name, veto, reason}. The final veto is majority-based
    rather than LLM-dictated — kills the "one grumpy LLM = no trade" failure
    mode seen in the 44-date backtest.
    """
    votes: list[dict] = []

    # Vote 1: the reviewer's own verdict (LLM, or the trade plan in rules mode)
    votes.append({
        "name": "llm" if llm_verdict.get("mode") != "rules" else "plan",
        "veto": bool(llm_verdict.get("veto")),
        "reason": (llm_verdict.get("reasoning") or "")[:120],
    })

    # Vote 2: mixed debate signal — bull and bear both weak & close in confidence
    bull = (state.get("bull_argument") or {}).get("confidence", 0.0)
    bear = (state.get("bear_argument") or {}).get("confidence", 0.0)
    gap = abs(bull - bear)
    mixed = (bull < 0.5 and bear < 0.5) or (gap < 0.15 and max(bull, bear) < 0.65)
    votes.append({
        "name": "debate_mixed",
        "veto": mixed,
        "reason": f"bull={bull:.2f} bear={bear:.2f} gap={gap:.2f}",
    })

    # Vote 3: volatile regime + weak conviction — refuse to trade when
    # volatility is high AND the composite bias is small.
    ts = state.get("technicals_signal") or {}
    snap = ts.get("indicator_snapshot") or {}
    # (defined here — vote 5 used to read `confluence` before vote 6 assigned
    # it, raising UnboundLocalError whenever the macro regime was risk_off)
    confluence = snap.get("confluence") or {}
    vol_regime = (snap.get("volatility") or {}).get("vol_regime")
    net_bias = abs(snap.get("net_bias_score") or 0.0)
    vol_ambiguous = (vol_regime == "high" and net_bias < 2.0)
    votes.append({
        "name": "vol_ambiguity",
        "veto": vol_ambiguous,
        "reason": f"vol_regime={vol_regime} |net_bias|={net_bias:.2f}",
    })

    # Vote 4: sector-concentration cap — refuse if this ticker's sector is
    # already >30% of portfolio equity.
    ps = state.get("portfolio_state") or {}
    sector_weights = ps.get("sector_weights_pct") or {}
    # Find the sector for this ticker from the position list, if we hold it
    ticker = state.get("ticker", "")
    ticker_sector = None
    for pos in ps.get("positions") or []:
        if pos.get("ticker") == ticker:
            ticker_sector = pos.get("sector")
            break
    concentrated = ticker_sector and sector_weights.get(ticker_sector, 0.0) > 30.0
    votes.append({
        "name": "sector_cap",
        "veto": bool(concentrated),
        "reason": (f"sector={ticker_sector} weight={sector_weights.get(ticker_sector, 0):.1f}%"
                   if ticker_sector else "no existing sector exposure"),
    })

    # Vote 5 (P11): macro regime hostile.
    # In risk_off regime, BUYs need 3/3 timeframe confluence. Any weaker
    # buy setup in risk_off = veto vote. SELLs are unimpeded (defensive
    # regime = short-friendly). Neutral/risk_on regimes never veto here.
    # Source: US markets → causal argos.regime as of the decision date.
    # Live NEPSE → macro_context (today's snapshot). A past NEPSE date has no
    # causal regime source, so the vote abstains rather than read today.
    macro_veto = False
    macro_reason = "no macro data"
    market = _market()
    us = _us_regime(state.get("as_of_date", "")) if market == "nasdaq" else None
    if market == "nasdaq":
        if us:
            regime = {"risk-off": "risk_off", "risk-on": "risk_on"}.get(us.get("label"), "neutral")
            reasons = [f"US regime as of {us.get('bar_date')}"] + list(us.get("reasons") or [])
        else:
            regime, reasons = ("neutral", ["US regime unavailable for this date"])
    elif _is_backtest(state):
        regime, reasons = ("neutral", ["no causal NEPSE regime for a past date"])
    else:
        try:
            from argos.data.macro_context import current_regime
            regime, reasons = current_regime()
        except Exception as e:  # noqa: BLE001
            regime, reasons = ("neutral", [f"macro fetch failed: {e}"])
    net_bias_val = (snap.get("net_bias_score") or 0.0) if snap else 0.0
    if regime == "risk_off" and net_bias_val > 0:
        n_bull_tf = (confluence or {}).get("n_bullish", 0)
        if n_bull_tf < 3:
            macro_veto = True
            macro_reason = (f"risk_off regime; BUY needs 3/3 TF confluence "
                            f"(got {n_bull_tf}/3). Reasons: {'; '.join(reasons[:2])}")
        else:
            macro_reason = f"risk_off but 3/3 TF bullish — allowed"
    else:
        macro_reason = f"regime={regime}"
    votes.append({
        "name": "macro_regime",
        "veto": macro_veto,
        "reason": macro_reason,
    })

    # Vote 6 (P5): market breadth hostile to direction.
    # Pull today's live NEPSE breadth. If A/D ratio < 0.3 (broad-market
    # rout) AND we're proposing a BUY without strong confluence, veto.
    # Mirror for very positive breadth + SELL.
    # US markets: sector breadth (# of the 11 SPDR sectors above SMA50) from
    # the same causal regime payload — hostile to a BUY at ≤ BREADTH_OFF (the
    # regime's own risk-off threshold), to a SELL at the mirror image
    # (≥ n − BREADTH_OFF). NEPSE: live A/D ratio, live runs only.
    ts = state.get("technicals_signal") or {}
    snap = ts.get("indicator_snapshot") or {}
    confluence = snap.get("confluence") or {}
    n_bull_tf = confluence.get("n_bullish", 0)
    n_bear_tf = confluence.get("n_bearish", 0)
    net_bias = snap.get("net_bias_score") or 0.0
    breadth_veto = False
    breadth_reason = "no breadth data"
    breadth = None
    ad_ratio = None
    if market == "nasdaq":
        b = (us or {}).get("breadth") or {}
        above, of = b.get("above_sma50"), b.get("of")
        if above is not None and of:
            from argos.regime import BREADTH_OFF
            if net_bias > 0 and above <= BREADTH_OFF and n_bull_tf < 3:
                breadth_veto = True
                breadth_reason = f"{above}/{of} sectors above SMA50, hostile to BUY (bull_tf {n_bull_tf}/3)"
            elif net_bias < 0 and above >= of - BREADTH_OFF and n_bear_tf < 3:
                breadth_veto = True
                breadth_reason = f"{above}/{of} sectors above SMA50, hostile to SELL (bear_tf {n_bear_tf}/3)"
            else:
                breadth_reason = f"{above}/{of} sectors above SMA50, not hostile"
    elif not _is_backtest(state):
        try:
            from argos.data.nepse_api import market_breadth
            breadth = market_breadth()
        except Exception:
            breadth = None
        ad_ratio = (breadth or {}).get("advance_decline_ratio")
    else:
        breadth_reason = "no causal NEPSE breadth for a past date"
    if ad_ratio is not None:
        # If proposing a BUY (net_bias>0) in broad rout AND < 3/3 TF confluence, veto
        if net_bias > 0 and ad_ratio < 0.3 and n_bull_tf < 3:
            breadth_veto = True
            breadth_reason = (f"A/D ratio {ad_ratio:.2f} hostile to BUY "
                              f"(bull_tf {n_bull_tf}/3)")
        elif net_bias < 0 and ad_ratio > 3.0 and n_bear_tf < 3:
            breadth_veto = True
            breadth_reason = (f"A/D ratio {ad_ratio:.2f} hostile to SELL "
                              f"(bear_tf {n_bear_tf}/3)")
        else:
            breadth_reason = f"A/D {ad_ratio:.2f} not hostile"
    votes.append({
        "name": "market_breadth",
        "veto": breadth_veto,
        "reason": breadth_reason,
    })

    # Vote 7 (P7): corporate action within 3 days — block new entries.
    # Book-close windows systematically drop 2-4% (dividend) to 5-10%
    # (rights) on ex-date. If we're entering close to an ex-date, we're
    # buying a known price drop unless we hold through the ex.
    try:
        from argos.data.corporate_actions import days_to_next_action
        next_action = days_to_next_action(ticker, state.get("as_of_date", ""))
    except Exception:
        next_action = None
    if next_action and next_action["days_until"] <= 3:
        votes.append({
            "name": "corporate_action_nearby",
            "veto": True,
            "reason": (f"{next_action['action_type']} in {next_action['days_until']}d "
                       f"(book_close {next_action['book_close_date']}, "
                       f"div_pct={next_action['cash_dividend_pct']}%)"),
        })
    else:
        votes.append({
            "name": "corporate_action_nearby",
            "veto": False,
            "reason": (f"next action in {next_action['days_until']}d ({next_action['action_type']})"
                       if next_action else "no upcoming action within 14d"),
        })

    return votes


def _threshold_for(votes: list[dict]) -> int:
    """Number of vetoes required for a final veto.

    Threshold scales with the number of live votes so adding new checks
    (P5 breadth was #5, P7 corp actions is now #6) doesn't tighten the
    barrier accidentally. Threshold = ceil(n/3).
    """
    return max(2, (len(votes) + 2) // 3)


def should_veto(state: FuseState) -> str:
    """Conditional edge: honors the augmented (rule-voted) verdict."""
    risk_verdict = state.get("risk_verdict")
    if risk_verdict and risk_verdict.get("veto", False):
        logger.info("Risk Manager VETOED (%d/4 votes) — short-circuiting to HOLD",
                    risk_verdict.get("veto_count", "?"))
        return "vetoed"
    return "approved"
