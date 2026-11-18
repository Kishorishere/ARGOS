"""M5: rule backtester mechanics, rules, metrics, deflated Sharpe, replay exits (offline)."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest


def _df(opens, closes=None, highs=None, lows=None, start="2020-01-01"):
    n = len(opens)
    closes = closes or opens
    idx = pd.bdate_range(start, periods=n)
    return pd.DataFrame({"Open": opens, "High": highs or [max(o, c) for o, c in zip(opens, closes)],
                         "Low": lows or [min(o, c) for o, c in zip(opens, closes)], "Close": closes}, index=idx)


def test_next_open_fill_and_costs_known_answer():
    from argos.strategies.backtest import run_backtest
    df = _df([100, 100, 110, 120, 120], closes=[100, 105, 115, 120, 120])
    sig = pd.DataFrame({"want": [1, 1, 0, 0, 0]}, index=df.index)   # decide buy at close d0, sell at close d2
    bt = run_backtest(df, sig, cost_bps=10)
    # buy at open d1 = 100 × 1.001, sell at open d3 = 120 × 0.999
    t = bt.trades[0]
    assert t["entry"] == df.index[1].strftime("%Y-%m-%d") and t["exit"] == df.index[3].strftime("%Y-%m-%d")
    assert t["ret"] == pytest.approx(120 * 0.999 / (100 * 1.001) - 1)
    assert bt.nav.iloc[-1] == pytest.approx(120 * 0.999 / (100 * 1.001))
    assert bt.nav.iloc[0] == 1.0                                     # no position on the signal day itself


def test_stop_gap_fills_at_open_not_stop():
    from argos.strategies.backtest import run_backtest
    n = 30
    o = [100.0] * n
    c = [100.0] * n
    h = [101.0] * n
    l = [99.0] * n
    o[22], c[22], h[22], l[22] = 90.0, 90.0, 91.0, 89.0                # gap down through the stop
    df = _df(o, c, h, l)
    want = [0] * 20 + [1] * 10
    sig = pd.DataFrame({"want": want, "stop_atr": 2.0}, index=df.index)
    bt = run_backtest(df, sig, cost_bps=0)
    stop_trades = [t for t in bt.trades if t["reason"] == "stop"]
    assert stop_trades and stop_trades[0]["ret"] == pytest.approx(90 / 100 - 1)   # filled at the 90 open
    # no re-entry after the stop while the rule stays long
    assert len([t for t in bt.trades if t["reason"] != "open"]) == 1


def test_rules_have_no_lookahead():
    from argos.strategies.rules import RULES
    rng = np.random.default_rng(1)
    close = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, 900)))
    df = _df(list(close), list(close), list(close * 1.01), list(close * 0.99))
    for name, fn in RULES.items():
        full = fn(df)["want"]
        cut = fn(df.iloc[:600])["want"]
        pd.testing.assert_series_equal(full.iloc[:600], cut, check_names=False, obj=name)


def test_faber_decides_at_month_end_and_holds_through_month():
    from argos.strategies.rules import faber_10m
    idx = pd.bdate_range("2019-01-01", "2021-12-31")
    close = pd.Series(np.linspace(100, 200, len(idx)), index=idx)
    df = pd.DataFrame({"Open": close, "High": close, "Low": close, "Close": close})
    want = faber_10m(df)["want"]
    months = want.groupby(want.index.to_period("M")).nunique()
    # within any month after the first decision the exposure is constant
    assert (months.iloc[12:] == 1).all()
    assert want.iloc[-1] == 1                                         # uptrend → long


def test_gate_blocks_new_entries_only():
    from argos.strategies.rules import gate_by_regime
    idx = pd.bdate_range("2020-01-01", periods=6)
    sig = pd.DataFrame({"want": [0, 1, 1, 1, 0, 1]}, index=idx)
    lab = pd.Series(["risk-on", "risk-off", "risk-off", "risk-on", "risk-on", "risk-off"], index=idx)
    out = gate_by_regime(sig, lab)["want"].tolist()
    assert out == [0, 0, 0, 1, 0, 0]


def test_deflated_sharpe_units_and_trials():
    from argos.validation.deflated_sharpe import deflated_sharpe
    rng = np.random.default_rng(5)
    good = list(rng.normal(0.0008, 0.01, 2000))      # ~1.27 annual Sharpe
    noise = list(rng.normal(0.0, 0.01, 2000))
    g1, g6 = deflated_sharpe(good, 1), deflated_sharpe(good, 6)
    assert 0.9 < g1["sharpe"] < 1.7
    assert g1["deflated_probability"] > 0.99
    assert g6["deflated_probability"] < g1["deflated_probability"]   # more trials → harder
    n = deflated_sharpe(noise, 6)
    assert n["deflated_probability"] < 0.75 and n["verdict"] != "real"
    assert deflated_sharpe(good, 1)["expected_max_sharpe"] == 0.0


def test_perf_and_paired_bootstrap_shapes():
    from argos.strategies.report import paired_vs_bh, perf, sharpe_ci
    idx = pd.bdate_range("2019-01-01", periods=500)
    rng = np.random.default_rng(9)
    a = pd.Series(np.cumprod(1 + rng.normal(0.0005, 0.01, 500)), index=idx)
    b = pd.Series(np.cumprod(1 + rng.normal(0.0005, 0.01, 500)), index=idx)
    p = perf(a)
    assert p["max_dd"] <= 0 and p["n_days"] == 499
    lo, hi = sharpe_ci(a)
    assert lo < p["sharpe"] < hi
    vs = paired_vs_bh(a, a)
    assert vs["sharpe_diff"] == pytest.approx(0) and vs["sharpe_diff_ci95"] == pytest.approx([0, 0], abs=1e-9)
    assert "p_rule_better" in paired_vs_bh(a, b)


def test_replay_honors_exits(tmp_path):
    import json
    from argos.simulate import replay
    d = tmp_path / "X"
    d.mkdir()
    days = pd.bdate_range("2024-01-01", periods=40)
    bars = [{"date": x.strftime("%Y-%m-%d"), "open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0}
            for x in days]
    bars[25]["low"] = 90.0                                           # stop level touched between decisions
    recs = [
        {"date": bars[20]["date"], "ohlcv_summary": {"last_close": 100.0},
         "final_decision": {"action": "buy", "position_size": 0.5, "confidence": 0.7,
                            "stop_loss_pct": 0.05, "take_profit_pct": 0.2}},
        {"date": bars[30]["date"], "ohlcv_summary": {"last_close": 100.0},
         "final_decision": {"action": "hold", "position_size": 0.0, "confidence": 0.5}},
    ]
    for r in recs:
        (d / f"X_{r['date']}.jsonl").write_text(json.dumps(r), encoding="utf-8")
    legacy = replay(d, "X", 1000.0)
    honored = replay(d, "X", 1000.0, honor_exits=True, daily_bars=bars)
    assert legacy["return_pct"] == pytest.approx(0.0, abs=0.05)      # stop never applied
    assert honored["return_pct"] < -2.0                              # 50% size × −5% stop ≈ −2.5%


def test_rule_forward_records_are_idempotent_and_scored_separately(tmp_path, monkeypatch):
    from argos import ledger
    from argos.data import ohlcv_loader
    from argos.strategies import forward

    idx = pd.bdate_range("2022-01-03", periods=400)
    close = pd.Series(np.linspace(100, 160, 400), index=idx)
    frame = pd.DataFrame({"Open": close, "High": close + 1, "Low": close - 1, "Close": close, "Volume": 1e6})
    monkeypatch.setattr(ohlcv_loader, "_history_frames", lambda tickers: {t: frame for t in tickers})
    monkeypatch.setattr(forward, "RULES_DIR", tmp_path / "rules")
    a = forward.record_rule_signals(["ZZZ"])
    b = forward.record_rule_signals(["ZZZ"])
    assert a["written"] == 3 and b["written"] == 0 and b["skipped"] == 3

    # a committee record for the same ticker/date must not be overwritten by rule records
    live = tmp_path / "live" / "nasdaq" / "ZZZ"
    live.mkdir(parents=True)
    import json
    from datetime import datetime, timezone
    d = datetime.now().strftime("%Y-%m-%d")       # made today → a genuine forward record
    (live / f"ZZZ_{d}.jsonl").write_text(json.dumps({
        "attempt_id": "c1", "ticker": "ZZZ", "date": d,
        "attempted_at": datetime.now(timezone.utc).isoformat(), "final_decision": {"action": "hold"}}))
    monkeypatch.setattr(ledger, "LIVE_ROOTS", [tmp_path / "live", tmp_path / "rules"])
    entries, _ = ledger.collect_entries()
    srcs = sorted(e["source"] for e in entries)
    # rule records are dated idx[-1] but "attempted" today → only kept if within the lag window;
    # the committee entry is always kept and never merged with rule entries
    assert "committee" in srcs
    s = ledger.summary(entries=entries, stats={}, cache={"scores": {}})
    assert s["n_total"] == 1 and "committee" in s["by_source"]
