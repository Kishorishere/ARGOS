"""Kelly-fractional position sizing (U2).

The 44-date backtest showed position sizes 0.03-0.12 uncorrelated with
signal quality — the weakest signal got the biggest size (0.12) while the
strongest got 0.05. This module computes a SIZE from evidence: expected
edge (basis points move Kronos + composite bias imply), realized volatility
(ATR%), and multi-agent agreement.

Formula (fractional Kelly, capped by risk manager):

    kelly_frac      = μ_H / σ²_H   (decimal units — see compute_size)
    conviction_mult = geo_mean(|net_bias|/5, agent_agreement[, |kronos_dir|])
    raw_size        = FRACTION_OF_KELLY * kelly_frac * conviction_mult
    final_size      = clip( raw_size, 0, min(risk_max, HARD_CAP) )

`FRACTION_OF_KELLY` defaults to 0.25 (quarter-Kelly) — full Kelly is too
aggressive for a noisy free-tier LLM signal. Kelly's variance assumption
also breaks in fat-tailed markets; halving avoids blow-ups.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any


FRACTION_OF_KELLY = 0.25   # quarter Kelly — the standard conservative default
HARD_CAP = 0.25            # never risk more than 25% of equity in one trade
MIN_ATR_PCT = 0.3          # sanity floor so we don't divide-by-tiny


@dataclass
class SizingInputs:
    """Everything the sizer needs, pulled from FuseState in the node."""
    action: str                # "buy" | "sell" | "hold"
    net_bias_score: float      # from indicator_composite
    kronos_direction: float    # from calibrated Kronos, in [-1, +1]
    kronos_short_pct: float | None
    atr_pct: float | None      # from IndicatorSnapshot.volatility
    bull_conf: float
    bear_conf: float
    judge_confidence: float    # 0.5 = coin flip; higher = judge more sure
    judge_side: str            # "bull" | "bear" | "tie"
    risk_max_position_size: float
    # Added with the units fix (defaults keep old call sites working):
    realized_vol_20d_ann: float | None = None   # percent, e.g. 52.5
    horizon_days: int = 5                       # intended hold
    kronos_available: bool | None = None        # None → infer from inputs


def _geo_mean(*xs: float) -> float:
    """Geometric mean, robust to zero-input (returns 0 if any is 0)."""
    if any(x <= 0 for x in xs):
        return 0.0
    return math.exp(sum(math.log(x) for x in xs) / len(xs))


def _agent_agreement(bull: float, bear: float, judge_side: str, judge_conf: float,
                     action: str) -> float:
    """How aligned are our three internal voters (bull / bear / judge)?

    Returns 0..1. 1.0 = perfect alignment on action; 0.0 = maximally split.
    """
    # Convert everyone's vote into a signed opinion in [-1, +1]:
    #   +1 = strongly wants BUY, -1 = strongly wants SELL
    if action == "buy":
        bull_op = bull * 1
        bear_op = -bear
        judge_op = (judge_conf if judge_side == "bull"
                    else -judge_conf if judge_side == "bear" else 0)
    elif action == "sell":
        bull_op = -bull
        bear_op = bear * 1
        judge_op = (-judge_conf if judge_side == "bull"
                    else judge_conf if judge_side == "bear" else 0)
    else:
        return 0.0
    ops = [bull_op, bear_op, judge_op]
    # Positive-agreement fraction: how much of the total-magnitude points
    # the way we're actually trading?
    positive = sum(max(o, 0) for o in ops)
    magnitude = sum(abs(o) for o in ops) + 1e-9
    return positive / magnitude


# Fixed-fractional risk: lose at most this share of equity if the stop hits.
RISK_PER_TRADE = 0.01
# Initial stop distance in ATRs (also written to the decision as stop_loss_pct).
STOP_ATR_MULT = 2.0

# Trading days per year (annualized vol → daily vol).
TRADING_DAYS = 252
# For roughly normal daily returns, mean true range ≈ 1.4 × daily σ.
ATR_TO_SIGMA = 1.4
# A composite-bias / Kronos edge is a short-lived signal: we let it
# accumulate for at most this many days of the intended hold.
EDGE_PERSIST_DAYS = 5


def compute_size(inp: SizingInputs) -> dict[str, Any]:
    """Fractional-Kelly size + full breakdown for the journal.

    Units (the bug this replaces): Kelly is f* = μ/σ² with μ and σ² in the
    SAME decimal units. The old code divided an edge in percent by ATR% squared
    (percent²), which understates f* by 100× — every BUY came out at
    0.1–0.8% of capital.

      σ_daily  = realized_vol_20d_ann / √252   (fallback ATR% / 1.4)
      μ_H      = daily_edge × min(H, EDGE_PERSIST_DAYS)
      σ²_H     = σ_daily² × H
      f*       = μ_H / σ²_H
      risk     = RISK_PER_TRADE / (STOP_ATR_MULT × ATR%)
      size     = min(risk, FRACTION_OF_KELLY × f*) × conviction  → capped

    When Kronos is unavailable it is dropped from BOTH the edge and the
    conviction geo-mean (it used to enter as a 0.05 floor and crush size).
    """
    if inp.action == "hold":
        return {"size": 0.0, "reason": "hold action → no position"}

    atr = max(inp.atr_pct or 1.0, MIN_ATR_PCT)  # percent
    if inp.realized_vol_20d_ann and inp.realized_vol_20d_ann > 0:
        sigma_d = inp.realized_vol_20d_ann / 100.0 / math.sqrt(TRADING_DAYS)
        sigma_src = "realized_vol_20d"
    else:
        sigma_d = atr / 100.0 / ATR_TO_SIGMA
        sigma_src = "atr_proxy"
    H = max(1, int(inp.horizon_days or 5))

    kronos_ok = inp.kronos_available
    if kronos_ok is None:
        kronos_ok = bool(inp.kronos_direction) or inp.kronos_short_pct is not None

    # ── Daily edge (decimal) ─────────────────────────────────────────
    #   bias: ±5 net_bias → ±0.5%/day ; Kronos: dir ±1 → ±0.3%, short_pct shrunk 50%
    bias_component = inp.net_bias_score * 0.1            # percent
    kronos_component = 0.0
    if kronos_ok:
        kronos_component = inp.kronos_direction * 0.3
        if inp.kronos_short_pct is not None:
            kronos_component += inp.kronos_short_pct * 0.5
    edge_pct = bias_component + kronos_component          # percent per day
    mu_h = (edge_pct / 100.0) * min(H, EDGE_PERSIST_DAYS)
    var_h = (sigma_d ** 2) * H

    kelly = mu_h / (var_h + 1e-12)
    kelly_signed = max(kelly, 0.0) if inp.action == "buy" else max(-kelly, 0.0)

    # ── Conviction multiplier ────────────────────────────────────────
    agreement = _agent_agreement(inp.bull_conf, inp.bear_conf,
                                 inp.judge_side, inp.judge_confidence, inp.action)
    bias_conv = min(abs(inp.net_bias_score) / 5.0, 1.0)
    parts = [max(bias_conv, 0.05), max(agreement, 0.05)]
    if kronos_ok:
        parts.append(max(abs(inp.kronos_direction), 0.05))
    conviction = _geo_mean(*parts)

    # ── Primary: fixed-fractional risk to an ATR stop, × conviction ───
    # The composite→edge mapping above is NOT calibrated (audit 2026-11:
    # no measured directional skill), so Kelly alone would size most trades
    # at the hard cap. Kelly stays as an upper bound (and zeroes size when
    # the edge points the wrong way); the trader-standard "risk 1% to the
    # stop" rule sets the size.
    stop_distance = STOP_ATR_MULT * atr / 100.0
    risk_size = RISK_PER_TRADE / max(stop_distance, 1e-6)
    kelly_cap = FRACTION_OF_KELLY * kelly_signed
    raw_size = min(risk_size, kelly_cap) * conviction

    # ── Phase E adjustments ────────────────────────────────────────────
    # P20: drawdown circuit-breaker — scale entire size by DD state
    try:
        from argos.risk.drawdown import drawdown_state
        dd = drawdown_state()
        dd_scale = dd.size_scale
        dd_status = dd.status
        dd_reason = dd.reason
    except Exception:
        dd_scale, dd_status, dd_reason = (1.0, "normal", "n/a")

    raw_size = raw_size * dd_scale

    final = max(0.0, min(raw_size, inp.risk_max_position_size, HARD_CAP))

    return {
        "size": round(final, 4),
        "edge_pct": round(edge_pct, 3),
        "variance_pct2": round((sigma_d * 100) ** 2, 3),
        "kelly_signed": round(kelly_signed, 4),
        "conviction_mult": round(conviction, 4),
        "agent_agreement": round(agreement, 4),
        "atr_pct_used": round(atr, 3),
        "sigma_daily": round(sigma_d, 5),
        "stop_distance_pct": round(stop_distance, 4),
        "risk_per_trade": RISK_PER_TRADE,
        "risk_size": round(risk_size, 4),
        "kelly_cap": round(kelly_cap, 4),
        "sigma_source": sigma_src,
        "horizon_days": H,
        "mu_horizon": round(mu_h, 5),
        "var_horizon": round(var_h, 6),
        "kronos_used": kronos_ok,
        "risk_cap": round(inp.risk_max_position_size, 4),
        "hard_cap": HARD_CAP,
        "fraction_of_kelly": FRACTION_OF_KELLY,
        # P20 audit
        "dd_scale": dd_scale,
        "dd_status": dd_status,
        "dd_reason": dd_reason,
    }
