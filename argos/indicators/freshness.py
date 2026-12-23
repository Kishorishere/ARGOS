"""Signal freshness / age-decay (P14).

A threshold signal that fires TODAY is a fresher setup than one that has
been true for three weeks: "RSI crossed below 30 today" against "RSI has
been under 30 since the 3rd". Fresh signals get a small boost, lingering
ones decay: `mult = exp(-age / 5)`, floored at 0.15.

`age` is the number of consecutive bars, immediately before this one, on
which the same signal already fired. It is read from the bars themselves
(`engine._earlier_keys`), so a date gets the same weights in a backtest,
in a live run, and whatever was run before it.

Until 2026-12-11 the age was "calendar days since this function last saw
the signal", kept in data/signal_freshness.json. In a weekly backtest that
was always 7 or 14 days, so every repeated signal was multiplied by 0.25
or 0.15, and the result depended on the order of the runs. That file is
no longer read or written.
"""

from __future__ import annotations

import math

HALF_LIFE_BARS = 5
MAX_BOOST = 1.20    # freshest signals boosted 20%
MIN_MULT = 0.15     # stale signals never fully silenced
# exp(-age / 5) reaches the floor here, so looking further back changes nothing
MAX_AGE = math.ceil(-HALF_LIFE_BARS * math.log(MIN_MULT))


def signal_key(sig) -> str:
    """An "RSI(14) bullish <30" firing is a different event from "RSI(14) bearish >70"."""
    return f"{sig.indicator} {sig.direction} {sig.threshold or ''}"


def freshness_multiplier(age: int | None) -> float:
    """Boost fresh (age 0-1), decay stale (age > 3).

    age 0     → 1.20  (fired today = boost)
    age 1     → 1.10
    age 3     → 0.55
    age 5     → 0.37
    age 8     → 0.20
    age >=10  → floor
    """
    if age is None or age <= 0:
        return MAX_BOOST
    if age <= 1:
        return 1.10
    return max(MIN_MULT, math.exp(-age / HALF_LIFE_BARS))


def apply_freshness(fired_signals: list, earlier: list[set[str]]) -> list:
    """Scale each fired signal's weight by how long it has already been firing.

    `earlier[k]` holds the keys of the signals that fired k+1 bars ago (most
    recent bar first). Returns NEW ThresholdSignal copies.
    """
    out = []
    for sig in fired_signals:
        key = signal_key(sig)
        age = next((k for k, keys in enumerate(earlier) if key not in keys), len(earlier))
        mult = freshness_multiplier(age)
        out.append(sig.model_copy(update={
            "weight": sig.weight * mult,
            "note": f"{sig.note} [fresh×{mult:.2f}, age={age}]" if age else sig.note,
        }))
    return out
