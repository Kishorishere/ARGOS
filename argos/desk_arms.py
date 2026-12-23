"""Decision-layer experiment switches (docs/plan/2026-12-08_decision_autopsy_plan.md, Part C).

Every switch defaults to the legacy behaviour, so an unset environment
reproduces the HEAD pipeline exactly (same prompts, same tool schema).

  PM_ACTIONS        long_only (default) | long_short
                    F0: from flat, SELL means "open a short".
  RISK_VETO_SCOPE   panel (default) | hard
                    F1: only hard facts (corporate action inside the hold,
                    zero shares, earnings inside the hold) short-circuit to
                    HOLD; the other rule votes go to the PM as advisory flags.
  PM_BANDS          "" (default, off) | <trader profile name>, e.g. default_swing
                    F3: the PM sees the trader's HOLD band and critical move
                    for its horizon, how it will be scored, and must give a
                    probability for each zone.
  RISK_HOLD         settings (default) | horizon
                    F2b: the risk plan's hold length (earnings-inside-hold veto,
                    time stop) is the decision horizon (5 bars for 1w) instead
                    of the account's time_stop_bars (20). Found 2026-12-08: an
                    earnings date 20 sessions out vetoed a 1-week trade.
  PM_DECISION_RULE  llm (default) | zone_bayes
                    zone_bayes (needs PM_BANDS): the final action is the one
                    with the highest expected desk score under the PM's own
                    zone probabilities. No tuned threshold:
                      E[buy]  = p_up + p_gray_up
                      E[sell] = p_down + p_gray_down
                      E[hold] = p_flat + p_gray_up + p_gray_down
                    Ties go to HOLD. The LLM's own action is journalled.

Information-layer ("brain v2") switches, Part J of the plan:

  BRAIN_KRONOS      legacy (default) | tier | hint
                    The 5-day Kronos move is read against this stock's normal
                    5-day move (z = forecast / sigma5). |z| < 0.25 -> ignore,
                    < 0.75 -> hint, else strong. Replaces the 2%-saturated
                    direction_score and the raw-number evidence block.
                    hint (change 4.5, after the negative Part L test): the same
                    reading, but a strong tier counts as a hint (score +-0.5),
                    Kronos adds at most KRONOS_HINT_MAX log-odds to any forecast
                    probability, never sets a band centre, and the PM and the
                    debaters see its measured record instead of an instruction.
  BRAIN_FUND        legacy (default) | horizon_gate
                    Below a 3-month horizon, fundamentals apply only when a
                    10-Q/10-K was filed inside the horizon's look-back.
  BRAIN_NEWS        legacy (default) | priced_in
                    Each headline carries the stock's move since it was
                    published; news the price has already reacted to is not
                    a forward signal.

Move-size switches (BRAIN_V3_INVESTIGATION.md, change 4.3). The forecast itself
(argos/learn/move_size.py) is journalled with every decision whatever these say:

  COMMITTEE_GATE    legacy (default) | move_size
                    move_size: the committee convenes only when the measured
                    chance of a move beyond the band is high enough that a
                    trade could beat HOLD; otherwise HOLD with zero LLM calls.
                    Replaces the trigger rules of the pre-gate (PREGATE_ENABLED
                    is then ignored). No forecast for the stock -> convene.
  PM_ZONE_PRIOR     none (default) | move_size
                    move_size (needs PM_BANDS): the PM is shown the measured
                    zone probabilities as its starting point and may move
                    them only for evidence it names.
  FORECAST_BAND     legacy (default) | calibrated
                    The forecast node's p10/p90 band is 1.2 x ATR x sqrt(t),
                    which held 90% of outcomes on 183,158 stock-weeks instead
                    of 80%. calibrated uses 0.9.

Evidence switches (BRAIN_V3_INVESTIGATION.md, change 4.4):

  DEBATE_EVIDENCE   legacy (default) | card
                    card: the debaters get, in place of the indicator dump, what
                    followed each condition that is true today in the past
                    (argos/learn/base_rates.py), the move-size forecast, the
                    earnings date, and Kronos as a size against the stock's normal
                    move with its measured record. A stock outside the history
                    panel keeps the dump.
  CARD_LEAN         rose (default) | band        (BRAIN_V3_INVESTIGATION.md 4.0b, fixes 1 and 2)
                    band: each card line shows its lean on the desk's bands (share
                    of weeks past the band up minus down, against the base rate of
                    the same place) for a buy and for a sell, with a 95% margin
                    clustered by week; it counts only beyond its margin and at
                    least 5 points. M1 is the starting point, not support. The judge
                    rules only on lines that count, else 'tie'.
"""
from __future__ import annotations

import os
from typing import Any, Optional

ZONES = ("p_up", "p_gray_up", "p_flat", "p_gray_down", "p_down")


def desk_style() -> str:
    """DESK_STYLE=trader: a desk that wants to trade. Shorts on, plan hold = the
    decision horizon, PM zone probabilities from the move-size prior; risk flags
    shrink the size (never to zero) and HOLD only when neither side has a
    positive expected return after costs. Legacy is the default."""
    return _choice("DESK_STYLE", ("legacy", "trader"))


def trader_pm() -> str:
    """TRADER_PM=prior: no LLM, the move-size zone prior decides (0 tokens)."""
    return _choice("TRADER_PM", ("llm", "prior"))


TRADER_MIN_SIZE_FRAC = 0.25   # a flagged trade keeps at least 25% of its normal size
TRADER_FLAG_SHRINK = 0.75     # each risk flag multiplies the size by this
TRADER_FALLBACK_SIZE = 0.10   # normal size when the plan gives none
TRADER_COST_PCT = 0.10        # round-trip cost, % of notional (US)


def trader_size(normal: float, flags: list) -> float:
    normal = normal if normal and normal > 0 else TRADER_FALLBACK_SIZE
    return max(normal * TRADER_MIN_SIZE_FRAC, normal * TRADER_FLAG_SHRINK ** len(flags))


def zone_means(closes, bars: int, hold_band: float, critical: float) -> dict:
    """Mean forward `bars`-day return (%) inside each zone, from the closes given
    (pass only history up to the decision date). Empty zone -> its midpoint."""
    c = [float(x) for x in closes]
    r = [(c[i + bars] / c[i] - 1) * 100 for i in range(len(c) - bars)]
    mid = {"p_up": 1.5 * critical, "p_gray_up": (hold_band + critical) / 2, "p_flat": 0.0,
           "p_gray_down": -(hold_band + critical) / 2, "p_down": -1.5 * critical}
    zone = {"UP": "p_up", "GRAY+": "p_gray_up", "FLAT": "p_flat", "GRAY-": "p_gray_down", "DOWN": "p_down"}
    from argos.eval.desk_metric import zone_of
    got: dict = {k: [] for k in ZONES}
    for x in r:
        got[zone[zone_of(x, hold_band, critical)]].append(x)
    return {k: (sum(v) / len(v) if v else mid[k]) for k, v in got.items()}


def trader_action(zp: dict, means: dict, cost_pct: float = TRADER_COST_PCT) -> tuple[str, dict]:
    """Buy or sell, whichever has the higher expected return after cost; HOLD
    only when neither is positive."""
    p = normalize(zp)
    if p is None:
        return "hold", {"reason": "zone_probs all zero"}
    e = sum(p[k] * means[k] for k in ZONES)
    exp = {"buy": e - cost_pct, "sell": -e - cost_pct}
    side = max(exp, key=exp.get)
    action = side if exp[side] > 0 else "hold"
    return action, {"expected_move_pct": round(e, 4), "expected_return_pct": {k: round(v, 4) for k, v in exp.items()},
                    "cost_pct": cost_pct, "p_rise": round(p["p_up"] + p["p_gray_up"], 4),
                    "p_fall": round(p["p_down"] + p["p_gray_down"], 4),
                    "zone_means_pct": {k: round(v, 3) for k, v in means.items()},
                    "probs_normalized": {k: round(v, 4) for k, v in p.items()}}


def pm_actions() -> str:
    if desk_style() == "trader":
        return "long_short"
    v = os.environ.get("PM_ACTIONS", "long_only").strip().lower()
    return v if v in ("long_only", "long_short") else "long_only"


def risk_veto_scope() -> str:
    v = os.environ.get("RISK_VETO_SCOPE", "panel").strip().lower()
    return v if v in ("panel", "hard") else "panel"


def risk_hold() -> str:
    if desk_style() == "trader":
        return "horizon"
    v = os.environ.get("RISK_HOLD", "settings").strip().lower()
    return v if v in ("settings", "horizon") else "settings"


def pm_bands_profile() -> Optional[str]:
    v = os.environ.get("PM_BANDS", "").strip()
    return v or ("default_swing" if desk_style() == "trader" else None)


def pm_decision_rule() -> str:
    v = os.environ.get("PM_DECISION_RULE", "llm").strip().lower()
    if v == "zone_bayes" and not pm_bands_profile():
        return "llm"  # the rule needs zone probabilities
    return v if v in ("llm", "zone_bayes") else "llm"


def _choice(name: str, options: tuple[str, ...]) -> str:
    v = os.environ.get(name, options[0]).strip().lower()
    return v if v in options else options[0]


def brain_kronos() -> str:
    return _choice("BRAIN_KRONOS", ("legacy", "tier", "hint"))


def brain_fund() -> str:
    return _choice("BRAIN_FUND", ("legacy", "horizon_gate"))


def brain_news() -> str:
    return _choice("BRAIN_NEWS", ("legacy", "priced_in"))


def committee_gate() -> str:
    return _choice("COMMITTEE_GATE", ("legacy", "move_size"))


def pm_zone_prior() -> str:
    if desk_style() == "trader":
        return "move_size"
    return _choice("PM_ZONE_PRIOR", ("none", "move_size"))


def forecast_band_mult() -> float:
    """Half-width of the forecast node's p10/p90 band, in ATR x sqrt(sessions)."""
    return {"legacy": 1.2, "calibrated": 0.9}[_choice("FORECAST_BAND", ("legacy", "calibrated"))]


def debate_evidence() -> str:
    return _choice("DEBATE_EVIDENCE", ("legacy", "card"))


def card_lean() -> str:
    return _choice("CARD_LEAN", ("rose", "band"))


def arm_signature() -> dict[str, Any]:
    """Journalled with every decision so an arm is never ambiguous."""
    return {"pm_actions": pm_actions(), "risk_veto_scope": risk_veto_scope(), "risk_hold": risk_hold(),
            "pm_bands": pm_bands_profile(), "pm_decision_rule": pm_decision_rule(),
            "brain_kronos": brain_kronos(), "brain_fund": brain_fund(), "brain_news": brain_news(),
            "committee_gate": committee_gate(), "pm_zone_prior": pm_zone_prior(),
            "forecast_band": _choice("FORECAST_BAND", ("legacy", "calibrated")),
            "debate_evidence": debate_evidence(), "card_lean": card_lean(),
            "desk_style": desk_style(), "trader_pm": trader_pm()}


# Set on the 65 dev decisions (RKLB, SMCI, CRWD 2026-06-01..08-24) on 2026-12-11, before
# any test date was run: |z| < 0.25 hit 44% (n=18), |z| >= 0.25 hit ~64% (n=47).
KRONOS_TIER_CUTS = (0.25, 0.75)


def kronos_tier(forecast: Optional[dict], closes: list[float]) -> Optional[dict]:
    """Read the Kronos 5-day forecast against the stock's normal 5-day move."""
    import numpy as np
    swing = (forecast or {}).get("swing_horizon_pct")
    if swing is None or len(closes) < 21:
        return None
    lr = np.diff(np.log(np.asarray(closes[-61:], dtype=float)))
    sigma5 = float(lr.std() * np.sqrt(5) * 100)
    if sigma5 <= 0:
        return None
    z = float(swing) / sigma5
    lo, hi = KRONOS_TIER_CUTS
    tier = "ignore" if abs(z) < lo else "hint" if abs(z) < hi else "strong"
    score = {"ignore": 0.0, "hint": 0.5, "strong": 1.0}[tier] * (1 if z > 0 else -1)
    return {"swing_pct": round(float(swing), 3), "sigma5_pct": round(sigma5, 3), "z": round(z, 3),
            "tier": tier, "score": score, "cuts": list(KRONOS_TIER_CUTS)}


# The size of the other hints in the forecast node (trend alignment 0.2, 0.25 x weekly bias).
KRONOS_HINT_MAX = 0.2


def kronos_logodds(x: float) -> float:
    """What Kronos adds to a forecast's log-odds; BRAIN_KRONOS=hint caps it."""
    return max(-KRONOS_HINT_MAX, min(KRONOS_HINT_MAX, x)) if brain_kronos() == "hint" else x


def read_kronos(forecast: Optional[dict], closes: list[float]) -> Optional[dict]:
    """BRAIN_KRONOS tier / hint: read the forecast against the stock's normal move (in place)."""
    mode = brain_kronos()
    kt = kronos_tier(forecast, closes) if forecast and mode != "legacy" else None
    if kt:
        forecast["direction_score_legacy"] = forecast.get("direction_score")
        # hint: the strongest reading counts as a hint, never as a primary signal
        forecast["direction_score"] = kt["score"] if mode == "tier" else max(-0.5, min(0.5, kt["score"]))
        forecast["tier"] = kt
    return forecast


def kronos_text(forecast: dict, as_of: str) -> str:
    """The Kronos block the PM and the debaters see for a forecast read by read_kronos."""
    return kronos_card_text(forecast, [], as_of) if brain_kronos() == "hint" else kronos_tier_text(forecast["tier"])


def kronos_tier_text(kt: dict) -> str:
    side = "UP" if kt["z"] > 0 else "DOWN"
    meaning = {
        "ignore": "NOISE for this stock: not evidence either way. Do not cite it for or against a trade.",
        "hint": f"a HINT {side}: use as a tiebreaker when the other evidence is mixed.",
        "strong": f"a STRONG {side} signal: treat it as a primary directional input; "
                  f"overriding it needs specific contrary evidence.",
    }[kt["tier"]]
    return (f"### Kronos 5-day forecast, read against this stock's normal move\n"
            f"- Forecast 5-day move: {kt['swing_pct']:+.2f}%\n"
            f"- This stock's normal 5-day move (1 sd, last 60 sessions): +-{kt['sigma5_pct']:.2f}%\n"
            f"- Size relative to normal: z = {kt['z']:+.2f} -> tier {kt['tier'].upper()}\n"
            f"- Meaning: {meaning}\n"
            f"- Kronos has no measured skill below 5 days; do not use it for a 1-2 day call.")


# Pooled rank correlation of the Kronos 5-day forecast with the realised next-week return
# (reports/kronos_rank/summary.md): first forecast date, last forecast date, n, rho, 95% CI, which stocks.
KRONOS_RECORD = (
    ("2025-09-01", "2026-05-25", 936, -0.051, -0.147, 0.052, "24 stocks"),
    ("2026-06-01", "2026-11-30", 286, 0.24, 0.08, 0.38, "the 11 stocks it was first read on"),
    ("2026-06-01", "2026-11-30", 338, -0.027, -0.162, 0.098, "13 other stocks, same weeks"),
)


def kronos_card_text(forecast: Optional[dict], closes: list[float], as_of: str) -> str:
    """Evidence-card line K1: the forecast against the stock's normal move, with the record known on the date."""
    from datetime import date, timedelta
    swing = (forecast or {}).get("swing_horizon_pct")
    if swing is None:
        return "### Kronos 5-day price forecast\n(Not available)"
    kt = (forecast or {}).get("tier") or kronos_tier(forecast, closes)
    size = (f", {kt['z']:+.2f} times this stock's normal 5-day move (1 sd over the last 60 sessions: +-{kt['sigma5_pct']:.2f}%)"
            if kt else " (this stock's normal 5-day move is not available)")
    # a window counts once its last forecast's week is over on the decision date (no look-ahead in a backtest)
    known = [w for w in KRONOS_RECORD if date.fromisoformat(as_of) >= date.fromisoformat(w[1]) + timedelta(days=7)]
    record = [f"- {rho:+.2f} [95% CI {lo:+.2f}, {hi:+.2f}] on {n} forecasts, {who}, {a} to {b}"
              for a, b, n, rho, lo, hi, who in known] or ["- no measured record before this date"]
    return "\n".join([
        "### Kronos 5-day price forecast",
        f"K1 | Kronos forecasts a 5-day move of {float(swing):+.2f}%{size}",
        "Its measured record as known on this date (rank correlation between the forecast and the next week's return "
        "across stocks; 0 means no information):",
        *record,
        "Not a proven direction signal: a tiebreaker at most, never the main reason for a trade."])


def horizon_key(horizon_days: Optional[int]) -> str:
    """Map the PM's hold length to the profile horizon it is scored on."""
    h = int(horizon_days or 5)
    if h <= 2:
        return "1d"
    if h <= 10:
        return "1w"
    if h <= 63:
        return "1m"
    return "1y"


def bands_block(profile_name: str, horizon_days: Optional[int], long_short: bool,
                prior: Optional[dict] = None, prior_rule: str = "strict") -> tuple[str, dict]:
    """Prompt block that tells the PM the trader's bands and the scoring.

    `prior` (PM_ZONE_PRIOR=move_size): measured zone probabilities the PM starts from."""
    from argos.eval.desk_metric import bands, load_profile, profile_hash
    prof = load_profile(profile_name)
    hk = horizon_key(horizon_days)
    b = bands(prof)[hk]
    hb, cr = b.hold_band_pct, b.critical_pct
    sell_line = ("SELL (open a short) is right on DOWN, acceptable on GRAY-."
                 if long_short else
                 "SELL is not available (long-only); on a likely DOWN move, HOLD is the best you can do.")
    text = (
        f"## Trader's bands for this decision (profile `{profile_name}`, horizon {hk} = {b.bars} trading days)\n"
        f"Move measured close-to-close over the next {b.bars} trading day(s).\n"
        f"  UP      : >= +{cr}%\n"
        f"  GRAY+   : +{hb}% .. +{cr}%\n"
        f"  FLAT    : -{hb}% .. +{hb}%   (the HOLD band)\n"
        f"  GRAY-   : -{cr}% .. -{hb}%\n"
        f"  DOWN    : <= -{cr}%\n"
        f"How this decision is scored: BUY is right on UP, acceptable on GRAY+. {sell_line} "
        f"HOLD is right on FLAT and acceptable on GRAY+/GRAY-. A trade the wrong way is a failure, "
        f"and a HOLD in an UP or DOWN period is a missed move, also a failure.\n"
    )
    if prior:
        text += (
            f"Measured starting point for zone_probs (a model fitted only on earlier years, no LLM; "
            f"its size forecasts were close to what happened on 126,226 past stock-weeks, and it has "
            f"almost no skill on direction):\n"
            f"  UP {prior['p_up']:.0%} | GRAY+ {prior['p_gray_up']:.0%} | FLAT {prior['p_flat']:.0%} | "
            f"GRAY- {prior['p_gray_down']:.0%} | DOWN {prior['p_down']:.0%}\n"
            + ("Give zone_probs (sum to 1). Start from these numbers. Move probability between zones only "
               "for a specific piece of evidence above that this model cannot see (news, an event, a filing), "
               "and name that evidence and the zones it moved in your rationale. With no such evidence, "
               "return the measured numbers unchanged.\n"
               if prior_rule == "strict" else
               "Give zone_probs (sum to 1). Start from these numbers and move probability between zones "
               "where the committee's evidence above gives a reason; name the agent and the zones it "
               "moved in your rationale.\n")
        )
    else:
        text += (
            f"Give zone_probs: your honest probability for each of the five zones (sum to 1). "
            f"Base them on the evidence above, including how far this stock usually moves in "
            f"{b.bars} day(s) (ATR / realized volatility). Do not just copy any single forecast.\n"
        )
    meta = {"profile": profile_name, "profile_hash": profile_hash(prof), "horizon": hk,
            "hold_band_pct": hb, "critical_pct": cr, "bars": b.bars}
    return text, meta


def normalize(zp: dict) -> Optional[dict]:
    vals = {k: max(0.0, float(zp.get(k) or 0.0)) for k in ZONES}
    tot = sum(vals.values())
    if tot <= 0:
        return None
    return {k: v / tot for k, v in vals.items()}


def zone_bayes(zp: dict, long_short: bool) -> tuple[str, dict]:
    """Action with the highest expected soft desk score; ties -> hold."""
    p = normalize(zp)
    if p is None:
        return "hold", {"reason": "zone_probs all zero"}
    exp = {"buy": p["p_up"] + p["p_gray_up"],
           "hold": p["p_flat"] + p["p_gray_up"] + p["p_gray_down"]}
    if long_short:
        exp["sell"] = p["p_down"] + p["p_gray_down"]
    best = max(exp.values())
    action = "hold" if exp["hold"] >= best - 1e-9 else max(exp, key=exp.get)
    return action, {"expected_score": {k: round(v, 4) for k, v in exp.items()},
                    "probs_normalized": {k: round(v, 4) for k, v in p.items()},
                    "probs_sum_raw": round(sum(float(zp.get(k) or 0) for k in ZONES), 4)}
