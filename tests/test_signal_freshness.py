"""P14 freshness: a signal's age is read from the bars, never from a state file.

Found 2026-12-11: the age came from data/signal_freshness.json, so the technical
verdict for a date depended on which dates had been run before it.
"""
import math

import numpy as np
import pandas as pd
import pytest

from argos.indicators import compute_snapshot, freshness
from argos.indicators.schemas import ThresholdSignal


def _records(close, start="2024-01-02"):
    dates = pd.bdate_range(start, periods=len(close))
    return [{"date": str(d.date()), "open": float(c) - 0.1, "high": float(c) + 0.5,
             "low": float(c) - 0.5, "close": float(c), "volume": 1e6} for d, c in zip(dates, close)]


UPTREND = _records(100 + np.linspace(0, 40, 260))   # trend signals fire on every late bar


def _weights(snap):
    return {(s.indicator, s.direction, s.threshold): round(s.weight, 9) for s in snap.fired_signals}


@pytest.fixture(autouse=True)
def _no_real_state_file(tmp_path, monkeypatch):
    # the legacy implementation wrote here; raising=False so the test outlives it
    monkeypatch.setattr(freshness, "FRESHNESS_PATH", tmp_path / "state.json", raising=False)
    monkeypatch.setattr(freshness, "_STATE", None, raising=False)


def test_a_date_gets_the_same_weights_whatever_was_run_before_it():
    alone = _weights(compute_snapshot(UPTREND, "T", UPTREND[-1]["date"]))
    compute_snapshot(UPTREND[:-5], "T", UPTREND[-6]["date"])        # the week before, run in between
    again = _weights(compute_snapshot(UPTREND, "T", UPTREND[-1]["date"]))
    assert alone and again == alone


def test_a_condition_that_has_held_for_weeks_is_marked_stale():
    snap = compute_snapshot(UPTREND, "T", UPTREND[-1]["date"])
    assert any("age=10" in s.note for s in snap.fired_signals)


def test_age_is_the_run_of_bars_on_which_the_signal_already_fired():
    sig = ThresholdSignal(indicator="RSI(14)", threshold="<30", direction="bullish", weight=1.0)
    key = freshness.signal_key(sig)
    fresh, = freshness.apply_freshness([sig], [set(), {key}])          # fired two bars ago, not yesterday
    three, = freshness.apply_freshness([sig], [{key}, {key}, {key}, set()])
    stale, = freshness.apply_freshness([sig], [{key}] * freshness.MAX_AGE)
    assert fresh.weight == pytest.approx(1.20)
    assert three.weight == pytest.approx(math.exp(-3 / 5))
    assert stale.weight == pytest.approx(0.15)
