"""Regression tests for the 2026-11 audit fix batch (all offline)."""
from __future__ import annotations

import json
import operator
import threading
import time
from typing import Annotated, TypedDict

import numpy as np
import pandas as pd
import pytest


# ── Sizing: Kelly units + fixed-fractional risk ────────────────────────────

def _inp(**kw):
    from argos.portfolio.sizing import SizingInputs
    base = dict(action="buy", net_bias_score=2.5, kronos_direction=0.0,
                kronos_short_pct=None, atr_pct=2.0, bull_conf=0.7, bear_conf=0.4,
                judge_confidence=0.6, judge_side="bull", risk_max_position_size=0.4)
    base.update(kw)
    return SizingInputs(**base)


def test_sizing_not_100x_too_small():
    from argos.portfolio.sizing import compute_size
    out = compute_size(_inp())
    # Old code produced ~0.2–0.8% for comparable inputs; fixed code sizes in
    # whole percent of equity.
    assert out["size"] >= 0.02
    assert out["size"] <= 0.25


def test_sizing_risk_rule_scales_inverse_with_atr():
    from argos.portfolio.sizing import compute_size
    lo = compute_size(_inp(atr_pct=1.5))
    hi = compute_size(_inp(atr_pct=6.0))
    assert hi["risk_size"] == pytest.approx(lo["risk_size"] / 4, abs=1e-3)
    assert hi["stop_distance_pct"] == pytest.approx(0.12)


def test_sizing_wrong_sign_edge_is_zero():
    from argos.portfolio.sizing import compute_size
    assert compute_size(_inp(net_bias_score=-2.0))["size"] == 0.0


def test_sizing_kronos_unavailable_not_floored():
    from argos.portfolio.sizing import compute_size
    out = compute_size(_inp(kronos_available=False))
    assert out["kronos_used"] is False
    # geo-mean over 2 parts, not dragged down by a 0.05 Kronos floor
    assert out["conviction_mult"] > 0.3


def test_sizing_hold_is_zero():
    from argos.portfolio.sizing import compute_size
    assert compute_size(_inp(action="hold"))["size"] == 0.0


# ── Token accounting across LangGraph's parallel worker threads ────────────

def test_token_counter_sees_parallel_analysts():
    from langgraph.graph import END, START, StateGraph
    from argos import token_usage as tu

    class S(TypedDict):
        x: Annotated[list, operator.add]

    def mk(name):
        def node(_s):
            time.sleep(0.05)
            tu.record(name, "test/model", 100, 10)
            return {"x": [threading.get_ident()]}
        return node

    g = StateGraph(S)
    for n in ("fundamentals", "sentiment", "technicals"):
        g.add_node(n, mk(n))
        g.add_edge(START, n)
        g.add_edge(n, END)
    tu.start_decision()
    g.compile().invoke({"x": []})
    snap = tu.snapshot()
    assert {k.split("/")[0] for k in snap} == {"fundamentals", "sentiment", "technicals"}
    assert tu.totals()["total_tokens"] == 330


# ── Budget ─────────────────────────────────────────────────────────────────

def test_budget_daily_and_per_decision(tmp_path, monkeypatch):
    from argos import budget, token_usage as tu
    monkeypatch.setattr(budget, "SPEND_DIR", tmp_path)
    monkeypatch.setenv("ARGOS_SPEND_LOG_DISABLED", "")
    monkeypatch.setenv("DAILY_TOKEN_BUDGET", "1000")
    monkeypatch.setenv("PER_DECISION_TOKEN_CAP", "500")
    tu.start_decision()
    budget.check_before_call("x")                    # nothing spent yet
    tu.record("bull", "m", 400, 150)                 # 550 this decision, logged
    assert budget.used_today() == 550
    with pytest.raises(budget.BudgetExceeded, match="per-decision"):
        budget.check_before_call("bear")
    tu.start_decision()
    tu.record("bull", "m", 400, 100)                 # day total 1050 ≥ 1000
    with pytest.raises(budget.BudgetExceeded, match="daily"):
        budget.check_before_call("bear")
    assert budget.remaining_today() == 0


# ── News: as_of pinning drops look-ahead headlines ─────────────────────────

def test_news_as_of_filters_future_items(tmp_path, monkeypatch):
    from argos.data import news

    monkeypatch.setattr(news, "CACHE_DIR", tmp_path)
    monkeypatch.setenv("FINNHUB_API_KEY", "test")
    seen = {}

    class R:
        def raise_for_status(self):
            pass

        def json(self):
            from datetime import datetime, timezone
            ts = lambda s: int(datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp())
            return [
                {"headline": "before", "datetime": ts("2024-03-11T15:00:00")},
                {"headline": "same day", "datetime": ts("2024-03-12T20:00:00")},
                {"headline": "FUTURE", "datetime": ts("2024-03-13T09:00:00")},
            ]

    def fake_get(url, params=None, timeout=None):
        seen.update(params)
        return R()

    monkeypatch.setattr(news.requests, "get", fake_get)
    out = news.recent_news("NVDA", days=7, as_of="2024-03-12")
    assert seen["to"] == "2024-03-12" and seen["from"] == "2024-03-05"
    heads = [i["headline"] for i in out["items"]]
    assert "FUTURE" not in heads and heads == ["same day", "before"]


def test_sentiment_abstains_without_llm_when_no_news(monkeypatch):
    from argos.data import news
    from argos.nodes import sentiment

    monkeypatch.setattr(news, "recent_news",
                        lambda *a, **k: {"items": [], "from": "x", "to": "y"})

    def boom(_name):
        raise AssertionError("LLM must not be called with zero headlines")

    monkeypatch.setattr(sentiment, "get_llm", boom)
    out = sentiment.sentiment_node({"ticker": "NVDA", "as_of_date": "2024-03-12"})
    assert out["sentiment_signal"]["signal"] == "neutral"
    assert out["sentiment_signal"]["confidence"] == 0.0


# ── EDGAR point-in-time fundamentals ───────────────────────────────────────

def _fact(start, end, val, filed, form="10-Q"):
    return {"start": start, "end": end, "val": val, "filed": filed, "form": form}


def _companyfacts():
    rev_old_tag = [_fact("2019-10-28", "2020-01-26", 3.1e9, "2020-02-20")]
    rev = [
        _fact("2022-10-31", "2023-01-29", 6.05e9, "2023-02-24", "10-K"),
        _fact("2023-01-30", "2023-04-30", 7.19e9, "2023-05-26"),
        _fact("2023-05-01", "2023-07-30", 13.51e9, "2023-08-28"),
        _fact("2023-07-31", "2023-10-29", 18.12e9, "2023-11-21"),
        _fact("2023-01-30", "2024-01-28", 60.92e9, "2024-02-21", "10-K"),
        # restated/reported later than our as_of → must be invisible
        _fact("2024-01-29", "2024-04-28", 26.04e9, "2024-05-29"),
    ]
    return {"entityName": "Test Corp", "facts": {"us-gaap": {
        "RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": rev_old_tag}},
        "Revenues": {"units": {"USD": rev}},
    }}}


def test_xbrl_point_in_time_and_tag_switch(monkeypatch):
    from argos.fundamentals import us_xbrl
    import argos.data.edgar as edgar

    monkeypatch.setattr(edgar, "ticker_to_cik", lambda t: 1045810)
    monkeypatch.setattr(us_xbrl, "_companyfacts", lambda cik: _companyfacts())
    monkeypatch.setattr(us_xbrl, "split_factor_after", lambda t, a: 1.0)

    f = us_xbrl.point_in_time_fundamentals("NVDA", "2024-03-12")
    assert f["ok"]
    # newest tag wins (not the 2020-era RevenueFromContract... tag)
    # and Q4 is derived as FY − 9M: 60.92 − (7.19 + 13.51 + 18.12) = 22.10
    assert f["latest_quarter_end"] == "2024-01-28"
    assert f["latest_quarter_derived"] is True
    assert f["revenue_q"] == pytest.approx(22.10e9, rel=1e-6)
    # the May-2024 filing is not visible on 2024-03-12
    assert f["revenue_ttm"] == pytest.approx(60.92e9, rel=1e-6)

    early = us_xbrl.point_in_time_fundamentals("NVDA", "2024-02-20")
    assert early["latest_quarter_end"] == "2023-10-29"


# ── Pre-gate ───────────────────────────────────────────────────────────────

def _bars(n=300, vol=0.004, seed=3, shock=None):
    rng = np.random.default_rng(seed)
    r = rng.normal(0, vol, n)
    if shock is not None:
        r[-5:] = shock
    close = 100 * np.exp(np.cumsum(r))
    dates = pd.bdate_range("2023-01-02", periods=n).strftime("%Y-%m-%d")
    return [{"date": dates[i], "open": close[i], "high": close[i] * 1.003,
             "low": close[i] * 0.997, "close": close[i], "volume": 1_000_000}
            for i in range(n)]


def test_pregate_disabled_always_proceeds(monkeypatch):
    from argos.nodes import pregate
    monkeypatch.setenv("PREGATE_ENABLED", "0")
    v = pregate.evaluate({"ticker": "X", "as_of_date": "2024-06-03", "ohlcv_window": {}})
    assert v["proceed"] is True


def test_pregate_proceeds_on_extreme_and_records_reasons(monkeypatch):
    from argos.nodes import pregate
    monkeypatch.setenv("PREGATE_ENABLED", "1")
    monkeypatch.setattr(pregate, "_triggers", lambda t, a, b: ([], []))
    bars = _bars(shock=-0.04)       # five −4% days → RSI washed out
    v = pregate.evaluate({"ticker": "X", "as_of_date": bars[-1]["date"],
                          "ohlcv_window": {"ohlcv": bars}, "portfolio_state": {}})
    assert v["proceed"] is True
    assert any("RSI" in r or "band" in r or "skew" in r for r in v["reasons"])


def test_pregate_skip_produces_zero_token_hold(monkeypatch):
    from argos.nodes import pregate
    monkeypatch.setattr(pregate, "evaluate", lambda s: {
        "proceed": False, "source": "pregate", "reasons": ["quiet"], "checks": {}})
    state = {"ticker": "X", "as_of_date": "2024-06-03"}
    state.update(pregate.pregate_node(state))
    assert pregate.should_skip_committee(state) == "skip"
    out = pregate.pregate_hold(state)
    assert out["final_decision"]["action"] == "hold"
    assert out["gate_verdict"]["source"] == "pregate"


# ── Analog engine: no look-ahead, declustered ──────────────────────────────

def _history(n=1500, seed=11):
    rng = np.random.default_rng(seed)
    close = 50 * np.exp(np.cumsum(rng.normal(0.0003, 0.015, n)))
    idx = pd.bdate_range("2015-01-02", periods=n)
    vol = rng.integers(800_000, 1_200_000, n).astype(float)
    return pd.DataFrame({"open": close, "high": close * 1.01, "low": close * 0.99,
                         "close": close, "volume": vol}, index=idx)


def test_analogs_only_use_outcomes_known_at_as_of():
    from argos.analog import find_analogs
    h = _history()
    as_of = h.index[-1]
    out = find_analogs("SYN", as_of.strftime("%Y-%m-%d"), k=25, history=h)
    assert out["k"] == 25
    pos = {ts: i for i, ts in enumerate(h.index)}
    q = pos[as_of]
    idxs = sorted(pos[pd.Timestamp(m["date"])] for m in out["matches"])
    assert all(i <= q - 20 for i in idxs), "analog whose 20d outcome was unknown at as_of"
    assert all(b - a > 5 for a, b in zip(idxs, idxs[1:])), "not declustered"
    # every match has a realized 20d outcome
    assert all(m["fwd_20"] is not None for m in out["matches"])


def test_analogs_scaling_ignores_future(monkeypatch):
    from argos.analog import find_analogs
    h = _history()
    cut = h.index[1200].strftime("%Y-%m-%d")
    a = find_analogs("SYN", cut, k=20, history=h)
    b = find_analogs("SYN", cut, k=20, history=h.iloc[:1201])
    assert [m["date"] for m in a["matches"]] == [m["date"] for m in b["matches"]]


# ── Forward ledger ─────────────────────────────────────────────────────────

def test_ledger_excludes_backfill_and_keeps_latest(tmp_path, monkeypatch):
    from argos import ledger
    d = tmp_path / "live" / "nasdaq" / "NVDA"
    d.mkdir(parents=True)
    rows = [
        {"attempt_id": "a1", "ticker": "NVDA", "date": "2026-11-16",
         "attempted_at": "2026-11-16T14:00:00+00:00", "final_decision": {"action": "hold"}},
        {"attempt_id": "a2", "ticker": "NVDA", "date": "2026-11-16",
         "attempted_at": "2026-11-16T18:00:00+00:00", "final_decision": {"action": "buy"}},
        # backfilled weeks later → not a forward test
        {"attempt_id": "a3", "ticker": "NVDA", "date": "2026-10-01",
         "attempted_at": "2026-11-16T18:00:00+00:00", "final_decision": {"action": "buy"}},
    ]
    (d / "NVDA_2026-11-16.jsonl").write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    monkeypatch.setattr(ledger, "LIVE_ROOTS", [tmp_path / "live"])
    entries, stats = ledger.collect_entries()
    assert [e["attempt_id"] for e in entries] == ["a2"]
    assert stats["excluded_backfill"] == 1


def test_ledger_correctness_rules():
    from argos.ledger import _correct
    assert _correct("buy", 0.01) is True and _correct("buy", -0.01) is False
    assert _correct("sell", -0.01) is True
    assert _correct("hold", 0.05) is None and _correct("buy", None) is None


# ── Judge anonymization is reproducible ────────────────────────────────────

def test_judge_anonymization_deterministic():
    from argos.nodes.judge import _anonymized_pair
    bull, bear = {"side": "bull"}, {"side": "bear"}
    maps = {_anonymized_pair(bull, bear, "NVDA|2024-03-12")[2] for _ in range(20)}
    assert len(maps) == 1


# ── Earnings trigger severity ──────────────────────────────────────────────

def test_earnings_trigger_severity(monkeypatch):
    from datetime import datetime
    from argos.triggers import scheduled
    monkeypatch.setattr(scheduled, "_historical_earnings_dates",
                        lambda t: [datetime(2024, 2, 21)])
    hi = scheduled.check("NVDA", "2024-02-20")
    med = scheduled.check("NVDA", "2024-02-17")
    assert hi and hi[0].severity == "high"
    assert med and med[0].severity == "medium"
    assert scheduled.check("NVDA", "2024-02-22") == []
