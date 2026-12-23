"""Rule-based pre-gate — decides, with ZERO LLM calls, whether today is
worth convening the committee at all.

Position in the graph: after exit_manager (open positions are always
reviewed), BEFORE the three analysts. The older LLM edge gate sat after
the analysts + forecast, so the analyst tokens were always spent; and in
the gated journals it proceeded 17/17 times — it never saved anything.

Proceed when ANY of these hold (each recorded as a reason):
  * we hold the position (manage mode)          → always review
  * caller forced the committee (`force_committee`)
  * a technical / scheduled / news trigger fired
  * |net_bias_score| ≥ PREGATE_MIN_ABS_BIAS     (indicator composite skew)
  * RSI(14) ≤ 30 or ≥ 70                         (stretched)
  * volume z-score(20) ≥ PREGATE_MIN_VOLUME_Z     (unusual participation)
  * |close z-score(20)| ≥ 2                       (price outside its band)

Otherwise → HOLD ("selective abstention"), journalled with every check's
value so the skip is auditable and the gate's recall can be measured.

Toggle: PREGATE_ENABLED=0 restores the old always-convene behaviour (the
ablation arm for gate_on vs gate_off comparisons).

COMMITTEE_GATE=move_size replaces the trigger rules above with one measured
number: convene only when the walk-forward move-size forecast says a trade
could beat HOLD (argos.learn.move_size). The forecast is put in the state and
the journal on every run, whichever gate is in use.
"""
from __future__ import annotations

import logging
import os
from typing import Any

from argos.state import FuseState

logger = logging.getLogger(__name__)

MIN_ABS_BIAS = float(os.environ.get("PREGATE_MIN_ABS_BIAS", "2.0"))
MIN_VOLUME_Z = float(os.environ.get("PREGATE_MIN_VOLUME_Z", "2.0"))
RSI_LOW, RSI_HIGH = 30.0, 70.0
CLOSE_Z_ABS = 2.0


def _enabled() -> bool:
    return os.environ.get("PREGATE_ENABLED", "1").strip().lower() not in ("0", "false", "no", "off")


def _num(d: dict | None, *path: str) -> float | None:
    cur: Any = d
    for k in path:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(k)
    try:
        return float(cur) if cur is not None else None
    except (TypeError, ValueError):
        return None


def _triggers(ticker: str, as_of: str, bars: list[dict],
              include_network: bool = True) -> tuple[list[dict], list[str]]:
    """Cheap triggers only: technical (on the loaded bars), scheduled
    (earnings calendar), news (Finnhub). The EDGAR Form-4 'fundamental'
    trigger is too slow for the hot path and is left to the dashboard."""
    fired: list[dict] = []
    errors: list[str] = []
    try:
        from argos.triggers import technical
        fired += [t.to_dict() for t in technical.check_bars(ticker, as_of, bars)]
    except Exception as e:  # noqa: BLE001
        errors.append(f"technical: {e}")
    for name in (("scheduled", "news") if include_network else ()):
        try:
            mod = __import__(f"argos.triggers.{name}", fromlist=["check"])
            fired += [t.to_dict() for t in mod.check(ticker, as_of)]
        except Exception as e:  # noqa: BLE001
            errors.append(f"{name}: {e}")
    return fired, errors


def evaluate(state: FuseState) -> dict:
    """Pure function: return the pre-gate verdict dict for this state."""
    ticker = state["ticker"]
    as_of = state["as_of_date"]
    if not _enabled():
        return {"proceed": True, "source": "pregate", "reasons": ["pregate disabled"],
                "checks": {}}

    reasons: list[str] = []
    if state.get("force_committee"):
        reasons.append("forced by caller")

    try:
        from argos.nodes.exit_manager import _find_open_position
        if _find_open_position(state):
            reasons.append("open position — always review")
    except Exception:  # noqa: BLE001
        pass

    bars = (state.get("ohlcv_window") or {}).get("ohlcv") or []
    checks: dict[str, Any] = {"n_bars": len(bars)}
    if bars:
        from argos.indicators.engine import compute_snapshot
        snap = compute_snapshot(bars, ticker=ticker, as_of_date=as_of).model_dump()
        bias = _num(snap, "net_bias_score")
        rsi = _num(snap, "momentum", "rsi_14")
        vz = _num(snap, "volume", "volume_z_20")
        cz = _num(snap, "volatility", "close_z_20")
        checks.update({"net_bias_score": bias, "rsi_14": rsi,
                       "volume_z_20": vz, "close_z_20": cz})
        if bias is not None and abs(bias) >= MIN_ABS_BIAS:
            reasons.append(f"indicator composite skew {bias:+.2f} (|≥{MIN_ABS_BIAS}|)")
        if rsi is not None and (rsi <= RSI_LOW or rsi >= RSI_HIGH):
            reasons.append(f"RSI(14) stretched at {rsi:.1f}")
        if vz is not None and vz >= MIN_VOLUME_Z:
            reasons.append(f"volume spike z={vz:.1f}")
        if cz is not None and abs(cz) >= CLOSE_Z_ABS:
            reasons.append(f"close outside 20d band z={cz:+.1f}")
    else:
        reasons.append("no OHLCV — cannot pre-screen, proceeding")

    # `pregate_technical_only` (watchlist scans / screener): skip the per-ticker
    # earnings-calendar + Finnhub calls; callers handle earnings separately.
    if state.get("pregate_technical_only"):
        fired, trig_errors = _triggers(ticker, as_of, bars, include_network=False)
    else:
        fired, trig_errors = _triggers(ticker, as_of, bars)
    checks["triggers"] = [{"kind": t.get("kind"), "direction": t.get("direction"),
                           "detail": t.get("detail")} for t in fired]
    if trig_errors:
        checks["trigger_errors"] = trig_errors
    for t in fired:
        reasons.append(f"trigger {t.get('kind')}: {t.get('detail')}")

    proceed = bool(reasons)
    if not proceed:
        reasons = ["no trigger fired and no indicator extreme — nothing notable today"]
    return {"proceed": proceed, "source": "pregate", "reasons": reasons[:10],
            "checks": checks}


def _move_size_verdict(state: FuseState, forecast: dict | None) -> dict:
    """COMMITTEE_GATE=move_size. Fails open: no forecast means convene."""
    reasons: list[str] = []
    if state.get("force_committee"):
        reasons.append("forced by caller")
    try:
        from argos.nodes.exit_manager import _find_open_position
        if _find_open_position(state):
            reasons.append("open position — always review")
    except Exception:  # noqa: BLE001
        pass
    if forecast is None:
        reasons.append("no move-size forecast for this stock and date — cannot judge, convening")
    else:
        numbers = (f"P(up beyond the band) {forecast['p_up']:.0%}, P(down beyond the band) {forecast['p_dn']:.0%}, "
                   f"P(beyond the critical level) {forecast['p_big']:.0%} over {forecast['horizon']}")
        if forecast["gate_open"]:
            reasons.insert(0, f"move-size gate open: {numbers}")
    proceed = bool(reasons)
    if not proceed:
        reasons = [f"move-size gate closed: {numbers}. HOLD is the call most likely to be scored right"]
    return {"proceed": proceed, "source": "move_size_gate", "reasons": reasons, "checks": {"move_size": forecast}}


def pregate_node(state: FuseState) -> dict:
    from argos import desk_arms
    from argos.learn import move_size
    forecast = move_size.forecast(state["ticker"], state["as_of_date"],
                                  desk_arms.horizon_key(state.get("horizon_days")))
    verdict = (_move_size_verdict(state, forecast) if desk_arms.committee_gate() == "move_size"
               else evaluate(state))
    logger.info("Pre-gate %s for %s @ %s — %s",
                "PROCEED" if verdict["proceed"] else "SKIP",
                state.get("ticker"), state.get("as_of_date"),
                "; ".join(verdict["reasons"])[:160])
    return {"pregate_verdict": verdict, "move_size": forecast}


def should_skip_committee(state: FuseState) -> str:
    v = state.get("pregate_verdict") or {}
    return "proceed" if v.get("proceed", True) else "skip"


def pregate_hold(state: FuseState) -> dict:
    """HOLD with zero LLM calls. Same FinalDecision shape as every other
    HOLD so evaluators need no special case; the gate_verdict mirrors the
    pre-gate so the UI can say why the committee wasn't convened."""
    v = state.get("pregate_verdict") or {}
    reasons = v.get("reasons") or []
    return {
        "gate_verdict": {"proceed": False, "source": v.get("source", "pregate"), "confidence": 0.0,
                         "triggers": [], "reasons": reasons,
                         "reasoning": "; ".join(reasons)},
        "final_decision": {
            "action": "hold",
            "confidence": 0.0,
            "position_size": 0.0,
            "rationale": "Pre-gate: no notable setup — committee not convened. "
                         + "; ".join(reasons),
            "dissent_notes": "Rule-based pre-gate short-circuit — no LLM calls on this bar.",
        },
    }


__all__ = ["evaluate", "pregate_node", "should_skip_committee", "pregate_hold"]
