"""Part N: the LLM event reader on the move-size forecast (offline, 0 tokens)."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]


def _load():
    if "event_forecast" in sys.modules:
        return sys.modules["event_forecast"]
    spec = importlib.util.spec_from_file_location("event_forecast", REPO / "scripts" / "event_forecast.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["event_forecast"] = mod
    spec.loader.exec_module(mod)
    return mod


DATES = ["2026-05-25", "2026-06-01", "2026-06-08", "2026-06-15", "2026-12-07"]


def _table():
    rows = []
    for t in ("AAA", "BBB", "CCC", "NVDA", "AMD"):
        for i, d in enumerate(DATES):
            rows.append({"ticker": t, "date": pd.Timestamp(d), "r": np.nan if d == "2026-12-07" else 1.0 + i,
                         "rx": 0.0, "p_dir": 0.5, "p_up": 0.3, "p_dn": 0.2, "p_big": 0.15})
    return pd.DataFrame(rows)


def _panel():
    t = _table()[["ticker", "date"]].copy()
    t["bars_to_earn"], t["bars_since_earn"], t["last_ear"], t["last_surprise"] = 3.0, 30.0, -7.4, 3.1
    return t


def test_rows_draw_fresh_tickers_in_the_window_by_a_fixed_seed():
    ef = _load()
    a = ef.select_rows(2, 2, table=_table(), panel=_panel())
    assert len(a) == 4
    assert {r["ticker"] for r in a} <= {"AAA", "BBB", "CCC"}
    assert sorted({r["date"] for r in a}) == ["2026-06-01", "2026-06-08"]
    assert a == ef.select_rows(2, 2, table=_table(), panel=_panel())
    every = ef.select_rows(9, 9, table=_table(), panel=_panel())
    assert {r["ticker"] for r in every} == {"AAA", "BBB", "CCC"}          # desk tickers and Part M's are never drawn
    assert "2026-12-07" not in {r["date"] for r in every}                  # no outcome yet, no row
    assert every[0]["bars_to_earn"] == 3.0 and every[0]["r"] is not None


def _item(t, h, name="Acme"):
    return {"datetime": t, "headline": f"{name} {h}", "summary": "", "source": "Wire"}


def test_headlines_stop_at_the_new_york_close_drop_repeats_and_number_newest_first():
    ef = _load()
    items = [_item("2026-06-01T20:01:00Z", "after the bell"), _item("2026-06-01T19:59:00Z", "before the bell"),
             _item("2026-05-29T14:00:00Z", "investor day on Thursday"), _item("2026-05-28T14:00:00Z", "BEFORE the bell"),
             _item("2026-05-28T13:00:00Z", "unrelated", name="Other Co")]
    heads, meta = ef.headlines("ACME", "2026-06-01", fetch=lambda *a, **k: {"items": [dict(i) for i in items]}, name="Acme")
    assert [h["headline"] for h in heads] == ["Acme before the bell", "Acme investor day on Thursday"]
    assert [h["id"] for h in heads] == ["H1", "H2"]
    assert meta == {"in_window": 5, "after_close": 1, "not_about_the_company": 1, "repeats": 1, "shown": 2}
    winter, _ = ef.headlines("ACME", "2026-11-30", fetch=lambda *a, **k: {"items": [_item("2026-11-30T20:30:00Z", "late")]},
                             name="Acme")
    assert [h["headline"] for h in winter] == ["Acme late"]                 # 16:00 New York is 21:00 UTC in winter
    with pytest.raises(RuntimeError):
        ef.headlines("ACME", "2026-06-01", fetch=lambda *a, **k: {"items": [], "error": "finnhub_fetch_failed: 429"}, name="Acme")


def test_calendar_says_whether_an_earnings_report_falls_inside_next_week():
    ef = _load()
    row = {"bars_to_earn": 3.0, "bars_since_earn": 2.0, "last_ear": -7.4, "last_surprise": 3.1}
    text = ef.calendar(row)
    assert "in 3 sessions" in text and "inside the five sessions" in text
    assert "2 sessions ago" in text and "-7.4%" in text and "+3.1%" in text
    later = ef.calendar({"bars_to_earn": 8.0, "bars_since_earn": 40.0, "last_ear": 1.0, "last_surprise": 0.0})
    assert "in 8 sessions" in later and "after the five sessions" in later and "ago" not in later
    assert "none expected" in ef.calendar({"bars_to_earn": float("nan"), "bars_since_earn": float("nan")})


ROW = {"ticker": "ACME", "date": "2026-06-01", "p_up": 0.22, "p_dn": 0.17, "p_big": 0.07,
       "bars_to_earn": 30.0, "bars_since_earn": 40.0, "last_ear": 1.0, "last_surprise": 0.0}
HEADS = [{"id": "H1", "date": "2026-06-01", "source": "Wire", "headline": "Acme investor day on Thursday"}]


def test_the_two_llm_arms_differ_only_by_the_headline_block():
    ef = _load()
    s1, u1 = ef.messages(ROW, "N1", HEADS)
    s0, u0 = ef.messages(ROW, "N0", None)
    assert s1 == s0
    assert "P(rise of 2% or more) = 0.22" in u0 and "P(fall of 2% or more) = 0.17" in u0 and "P(move of 5% or more either way) = 0.07" in u0
    assert "H1 | 2026-06-01 | Wire | Acme investor day on Thursday" in u1
    assert "Headlines: none given." in u0
    assert u1.split("Headlines")[0] == u0.split("Headlines")[0]
    sr, ur = ef.messages(ROW, "R", None)
    assert "ACME" in ur and "2026-06-01" in ur and "0.22" not in ur      # the probe sees no forecast


def test_inconsistent_numbers_are_repaired_before_the_rule_decides():
    ef = _load()
    p = ef.repair({"p_up": 0.7, "p_dn": 0.5, "p_big": 0.9})
    assert p["p_up"] + p["p_dn"] == pytest.approx(1.0) and p["p_up"] == pytest.approx(0.7 / 1.2)
    assert p["p_big"] == pytest.approx(0.9)
    assert ef.repair({"p_up": 0.2, "p_dn": 0.1, "p_big": 0.5})["p_big"] == pytest.approx(0.3)
    assert ef.decide(p) == "buy"
    assert ef.decide(ef.repair({"p_up": 0.2, "p_dn": 0.1, "p_big": 0.05})) == "hold"


def test_scores_pair_each_arm_with_the_model_on_the_same_rows():
    ef = _load()
    r = [3.0, -3.0, 0.5, 6.0]
    model = [{"p_up": 0.3, "p_dn": 0.2, "p_big": 0.1}] * 4
    perfect = [{"p_up": 1.0, "p_dn": 0.0, "p_big": 0.0}, {"p_up": 0.0, "p_dn": 1.0, "p_big": 0.0},
               {"p_up": 0.0, "p_dn": 0.0, "p_big": 0.0}, {"p_up": 1.0, "p_dn": 0.0, "p_big": 1.0}]
    assert ef.brier(perfect, r) == [0.0, 0.0, 0.0, 0.0]
    m = ef.brier(model, r)
    assert m[2] == pytest.approx(((0.3 ** 2) + (0.2 ** 2) + (0.1 ** 2)) / 3)
    assert ef.soft(["buy", "sell", "hold", "hold"], r) == [1, 1, 1, 0]
    s = ef.paired(m, ef.brier(perfect, r), ["d1", "d1", "d2", "d2"])
    assert s["diff"] == pytest.approx(-np.mean(m)) and s["lo"] <= s["diff"] <= s["hi"]


def test_router_serves_the_event_reader_from_the_pinned_model(monkeypatch):
    from argos import model_router as mr
    assert "event_reader" in mr.AGENT_MODEL_MAP and "event_reader" in mr.MAX_OUTPUT_TOKENS
    monkeypatch.setenv("LLM_ROUTE", "openai")
    assert mr.get_model_config("event_reader").model_name == mr.openai_model()


def test_recall_controls_take_each_famous_tickers_biggest_week_of_each_earlier_year():
    ef = _load()
    rows = []
    for t in ("NVDA", "AAA"):
        for d, r in (("2024-03-04", 3.0), ("2024-07-15", -12.0), ("2025-01-27", 9.0), ("2025-04-07", -4.0), ("2026-06-01", 30.0)):
            rows.append({"ticker": t, "date": pd.Timestamp(d), "r": r, "rx": 0.0, "p_dir": 0.5, "p_up": 0.3, "p_dn": 0.2, "p_big": 0.15})
    c = ef.select_controls(table=pd.DataFrame(rows), tickers=("NVDA",))
    assert [(x["ticker"], x["date"], x["r"]) for x in c] == [("NVDA", "2024-07-15", -12.0), ("NVDA", "2025-01-27", 9.0)]
