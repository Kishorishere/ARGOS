"""Rule-based Technicals analyst — the same AnalystSignal, zero tokens.

Why: the LLM Technicals analyst was handed an indicator snapshot that the
code had already scored (fired signals with weights, a net bias, a
multi-timeframe confluence score, a Kronos direction) and asked to restate
it. That cost ~7k prompt characters per decision for a verdict that is a
function of numbers we already have. This module computes that function
explicitly, so it is deterministic, auditable and free.

Mode switch (ablation arm, CLAUDE.md "ablations are mandatory"):
    TECHNICALS_MODE=rules   (default) this module
    TECHNICALS_MODE=llm     the original LLM synthesis in technicals.py

Scoring (documented thresholds — no tuning on outcomes was done):
    ind   = net_bias / max(bull + bear, 1)          ∈ [-1, 1]  daily indicator skew
    mtf   = confluence_score(...)["score"]          ∈ [-1, 1]  daily/weekly/monthly agreement
    kr    = Kronos direction_score                  ∈ [-1, 1]  (when available)
    score = 0.55·ind + 0.30·mtf + 0.15·kr          (no Kronos: 0.65·ind + 0.35·mtf)
    signal     bullish if score ≥ +0.15, bearish if ≤ −0.15, else neutral
    confidence 0.35 + 0.6·|score|, capped at 0.75;
               capped at 0.60 without Kronos and at 0.50 when Kronos
               contradicts the indicator side (the LLM prompt's own rules);
               neutral → 0.30.
The confidence is a heuristic, not a calibrated probability — the same
status the LLM's number had. Its calibration is measured like any other
agent's (reliability diagram over journals).
"""
from __future__ import annotations

from typing import Any, Optional

THRESH = 0.15
MODE_ENV = "TECHNICALS_MODE"


def mode() -> str:
    import os
    m = os.environ.get(MODE_ENV, "rules").strip().lower()
    return m if m in ("rules", "llm") else "rules"


def _clip(x: float, lo: float = -1.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def rule_signal(snapshot: Any, confluence: dict, kronos: Optional[dict]) -> dict:
    """Return an AnalystSignal-shaped dict (without indicator_snapshot)."""
    bull = float(getattr(snapshot, "composite_bull_score", 0.0) or 0.0)
    bear = float(getattr(snapshot, "composite_bear_score", 0.0) or 0.0)
    net = float(getattr(snapshot, "net_bias_score", 0.0) or 0.0)
    ind = _clip(net / max(bull + bear, 1.0))
    mtf = _clip(float((confluence or {}).get("score") or 0.0))
    kr = None
    if kronos and kronos.get("direction_score") is not None:
        kr = _clip(float(kronos["direction_score"]))

    score = 0.55 * ind + 0.30 * mtf + 0.15 * kr if kr is not None else 0.65 * ind + 0.35 * mtf
    if score >= THRESH:
        signal = "bullish"
    elif score <= -THRESH:
        signal = "bearish"
    else:
        signal = "neutral"

    caps = []
    if signal == "neutral":
        conf = 0.30
    else:
        conf = min(0.75, 0.35 + 0.6 * abs(score))
        if kr is None:
            conf = min(conf, 0.60)
            caps.append("no Kronos → cap 0.60")
        elif (kr > 0) != (ind > 0) and abs(kr) > 0.05:
            conf = min(conf, 0.50)
            caps.append("Kronos contradicts indicators → cap 0.50")

    fired = sorted(getattr(snapshot, "fired_signals", []) or [],
                   key=lambda s: -abs(s.contribution()))
    key_factors = [f"{s.indicator}: {s.direction} ({s.threshold or ''})".replace(" ()", "")
                   for s in fired[:4]]
    if confluence:
        key_factors.append(f"MTF confluence {mtf:+.2f} ({confluence.get('n_bullish', 0)} bull / "
                           f"{confluence.get('n_bearish', 0)} bear timeframes)")
    if kr is not None:
        key_factors.append(f"Kronos direction {kr:+.2f}")

    reasoning = (
        f"Rule-based synthesis (no LLM). Daily indicator skew {ind:+.2f} "
        f"(net {net:+.2f} of bull {bull:.2f} / bear {bear:.2f}, {len(fired)} signals fired), "
        f"multi-timeframe confluence {mtf:+.2f}"
        + (f", Kronos direction {kr:+.2f}" if kr is not None else ", Kronos unavailable")
        + f" → score {score:+.2f} vs ±{THRESH} → {signal}."
        + (f" Confidence {conf:.2f} ({'; '.join(caps)})." if caps else f" Confidence {conf:.2f}.")
    )
    return {
        "signal": signal, "confidence": round(conf, 3),
        "key_factors": key_factors[:6], "reasoning": reasoning,
        "mode": "rules",
        "rule_inputs": {"ind": round(ind, 4), "mtf": round(mtf, 4),
                        "kronos": None if kr is None else round(kr, 4), "score": round(score, 4)},
    }


__all__ = ["rule_signal", "mode", "THRESH"]
