"""Deflated Sharpe ratio (P16) — Bailey & López de Prado (2014).

The problem: you try N variants of a strategy; the best one has a great
Sharpe by chance. Deflating corrects for the number of trials.

All quantities are PER-PERIOD (not annualized) inside the formula:

    SR̂      per-period Sharpe of the T returns
    σ̂(SR)  ≈ 1 / sqrt(T − 1)                         (SR estimator s.e. under the null)
    SR₀     = σ̂(SR) · ((1 − γ_EM)·Φ⁻¹(1 − 1/N) + γ_EM·Φ⁻¹(1 − 1/(N·e)))
                                                     (expected max SR of N null trials;
                                                      SR₀ = 0 when N = 1 → plain PSR)
    DSR     = Φ( (SR̂ − SR₀)·sqrt(T − 1) / sqrt(1 − γ₃·SR̂ + (γ₄ − 1)/4 · SR̂²) )

with γ₃ = skewness and γ₄ = (non-excess) kurtosis of the returns.

Fix (2026-11 audit): the previous version plugged the ANNUALIZED Sharpe into
this per-period formula, compared it with an unscaled z-value, and used
excess kurtosis where (γ₄ − 1) belongs — results were near-binary and
meaningless. Nothing consumed it before the rule backtests (reports/rules).
"""

from __future__ import annotations

import math
from statistics import NormalDist

PERIODS_PER_YEAR = 252


def sharpe_ratio(returns: list[float], periods_per_year: int = PERIODS_PER_YEAR) -> float:
    """Annualized Sharpe on a return series (rf = 0)."""
    if len(returns) < 2:
        return 0.0
    mean = sum(returns) / len(returns)
    var = sum((r - mean) ** 2 for r in returns) / (len(returns) - 1)
    sd = math.sqrt(var)
    if sd == 0:
        return 0.0
    return mean / sd * math.sqrt(periods_per_year)


def _moments(returns: list[float]) -> tuple[float, float, float, float]:
    """Return (mean, sd, skew, kurtosis) — kurtosis NOT excess (normal = 3)."""
    n = len(returns)
    if n < 3:
        return (0.0, 0.0, 0.0, 3.0)
    mean = sum(returns) / n
    var = sum((r - mean) ** 2 for r in returns) / n
    sd = math.sqrt(var)
    if sd == 0:
        return (mean, 0.0, 0.0, 3.0)
    skew = sum((r - mean) ** 3 for r in returns) / (n * sd ** 3)
    kurt = sum((r - mean) ** 4 for r in returns) / (n * sd ** 4)
    return (mean, sd, skew, kurt)


def expected_max_z(n_trials: int) -> float:
    if n_trials <= 1:
        return 0.0
    g = 0.5772156649015329  # Euler–Mascheroni
    nd = NormalDist()
    return (1 - g) * nd.inv_cdf(1 - 1.0 / n_trials) + g * nd.inv_cdf(1 - 1.0 / (n_trials * math.e))


def deflated_sharpe(returns: list[float], n_trials: int = 1,
                    periods_per_year: int = PERIODS_PER_YEAR) -> dict:
    """Deflated Sharpe probability for a PERIOD return series.

    Returns {"sharpe" (annualized), "sharpe_per_period", "sr0_per_period",
             "expected_max_sharpe" (annualized SR₀), "n_trials",
             "deflated_probability", "skew", "kurt", "verdict"}.
    """
    n = len(returns)
    if n < 10:
        return {"sharpe": 0.0, "expected_max_sharpe": 0.0, "n_trials": n_trials,
                "deflated_probability": 0.0, "verdict": "insufficient_data"}
    mean, sd, skew, kurt = _moments(returns)
    if sd == 0:
        return {"sharpe": 0.0, "expected_max_sharpe": 0.0, "n_trials": n_trials,
                "deflated_probability": 0.0, "verdict": "insufficient_data"}
    sr = mean / sd                                   # per period
    sr0 = expected_max_z(n_trials) / math.sqrt(n - 1)
    denom_inner = 1 - skew * sr + ((kurt - 1) / 4) * sr ** 2
    denom = math.sqrt(max(denom_inner, 1e-9))
    prob = NormalDist().cdf((sr - sr0) * math.sqrt(n - 1) / denom)
    verdict = "real" if prob > 0.95 else "borderline" if prob > 0.75 else "not_significant"
    ann = math.sqrt(periods_per_year)
    return {
        "sharpe": round(sr * ann, 3),
        "sharpe_per_period": round(sr, 5),
        "sr0_per_period": round(sr0, 5),
        "expected_max_sharpe": round(sr0 * ann, 3),
        "n_trials": n_trials,
        "deflated_probability": round(prob, 4),
        "skew": round(skew, 3),
        "kurt": round(kurt, 3),
        "verdict": verdict,
    }


__all__ = ["deflated_sharpe", "sharpe_ratio", "expected_max_z"]
