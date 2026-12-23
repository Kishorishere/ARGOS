"""Evidence card of measured base rates (BRAIN_V3_INVESTIGATION.md, change 4.4)."""
import numpy as np
import pandas as pd
import pytest

from argos.learn import base_rates as br

WEEKS = pd.date_range("2025-09-01", periods=40, freq="W-MON")
AS_OF = WEEKS[30].strftime("%Y-%m-%d")


def _panel():
    rows = []
    for t, drift in (("AAA", 1.0), ("BBB", -1.0)):
        for i, d in enumerate(WEEKS):
            r = drift + (6.0 if i % 4 == 0 else 0.0)        # every 4th week is a big one
            rows.append({"ticker": t, "date": d, "fwd_1w": 99.0 if i >= 29 else r, "fwd_1m": np.nan, "hot": i % 4 == 0})
    return pd.DataFrame(rows)


P = _panel()
S = {"Hot week": P["hot"].to_numpy(), "Never true": np.zeros(len(P), dtype=bool)}


def test_card_lists_the_base_rate_then_each_condition_true_today_for_the_stock_and_for_all():
    rows = br.card_rows(P, S, "AAA", WEEKS[32].strftime("%Y-%m-%d"), "1w")     # week 32 is a hot week
    assert [(r["id"], r["condition"], r["where"]) for r in rows] == [
        ("E1", "every week (base rate)", "AAA"), ("E2", "every week (base rate)", "all stocks"),
        ("E3", "Hot week", "AAA"), ("E4", "Hot week", "all stocks")]
    quiet = br.card_rows(P, S, "AAA", AS_OF, "1w")                              # week 30 is not
    assert [r["condition"] for r in quiet] == ["every week (base rate)"] * 2


def test_card_counts_only_outcomes_already_known_on_the_decision_date():
    own, everyone = br.card_rows(P, S, "AAA", AS_OF, "1w")[:2]
    # weeks 0..28: the week before the decision is still open, and later weeks carry the 99 sentinel
    assert own["n"] == 29 and everyone["n"] == 58
    assert own["mean"] == pytest.approx(1.0 + 6.0 * 8 / 29) and own["mean"] < 10
    assert own["up"] == pytest.approx(1.0) and everyone["up"] == pytest.approx((29 + 8) / 58)
    assert own["rose_past_band"] == pytest.approx(8 / 29) and own["big"] == pytest.approx(8 / 29)
    assert everyone["fell_past_band"] == pytest.approx(0.0)


def test_card_gives_no_rate_on_fewer_than_five_cases():
    early = br.card_rows(P, S, "AAA", WEEKS[12].strftime("%Y-%m-%d"), "1w")     # hot weeks known by then: 0, 4, 8
    hot_own = next(r for r in early if r["condition"] == "Hot week" and r["where"] == "AAA")
    assert hot_own["n"] == 3 and hot_own["up"] is None


def test_no_card_for_a_stock_or_a_date_the_panel_does_not_cover():
    assert br.card_rows(P, S, "ZZZ", AS_OF, "1w") is None
    assert br.card_rows(P, S, "AAA", "2027-03-01", "1w") is None


def test_rendered_card_has_citable_ids_and_says_how_to_read_it():
    text = br.render(br.card_rows(P, S, "AAA", WEEKS[32].strftime("%Y-%m-%d"), "1w"), "AAA", "1w")
    assert "E3 | Hot week | AAA |" in text and "E1 | every week (base rate) | AAA |" in text
    assert "+/-2%" in text and "+/-5%" in text and "base rate" in text.splitlines()[-1].lower()


def test_real_setups_are_defined_on_panel_columns_only():
    cols = ["r1", "r5", "r21", "rsi14", "rsi2", "bb_pctb", "z20", "d_sma200", "gc", "hi20", "lo20", "d_52wh", "macd_hist",
            "stoch_k", "vol_z20", "rv_pct252", "mom_12_1", "bars_to_earn", "ear_recent", "sur_recent", "grade_net5",
            "pt_rev21", "vix", "spy_d_sma200", "spy_r5"]
    Q = pd.DataFrame({c: [0.0, 100.0] for c in cols}).assign(date=pd.Timestamp("2026-06-01"), ticker=["A", "B"])
    got = br.setups(Q)
    assert len(got) == 44 and got["RSI(14) above 70 (overbought)"].tolist() == [False, True]
    assert all(v.dtype == bool and len(v) == 2 for v in got.values())


def test_card_reports_the_sessions_to_the_next_earnings_report(monkeypatch):
    Q = P.assign(bars_to_earn=7.0)
    monkeypatch.setattr(br, "_panel", lambda: (Q, S, "panel.pkl:test"))
    card = br.card("AAA", AS_OF, "1w")
    assert card["sessions_to_earnings"] == 7 and card["panel"] == "panel.pkl:test" and card["rows"][0]["id"] == "E1"
    assert card["text"].startswith("What followed each condition")
    assert br.card("AAA", AS_OF, "1d") is None            # no outcome history at that horizon


def test_journal_record_carries_the_card():
    from argos.journal import build_record
    rec = build_record("AAA", "2026-06-01", {"final_decision": {"action": "hold"}, "evidence_card": {"rows": []}}, {}, 0.0, "test")
    assert rec["evidence_card"] == {"rows": []}
    assert build_record("AAA", "2026-06-01", {"final_decision": {"action": "hold"}}, {}, 0.0, "test")["evidence_card"] is None


# ── Slow evidence on 1-month decisions only (change 4.7) ─────────────────────

def _valuation_inputs(trend: float, weeks: int = 160):
    dates = pd.date_range("2020-01-06", periods=weeks, freq="W-MON")
    close = 100 * (1 + trend) ** np.arange(weeks)
    g = pd.DataFrame({"ticker": "VVV", "date": dates, "close": close})
    q = pd.date_range("2019-01-31", "2023-12-31", freq="QE", tz="America/New_York")
    e = pd.DataFrame({"Reported EPS": 1.0}, index=q)
    return g, e


def test_earnings_yield_is_ranked_against_the_stocks_own_earlier_weeks():
    g, e = _valuation_inputs(0.01)
    dear = br.own_valuation(g, e, g.date.iloc[150].strftime("%Y-%m-%d"))
    assert dear["fifth"] == "dear" and dear["pct"] < 0.2 and dear["pe"] == pytest.approx(g.close.iloc[150] / 4.0, rel=1e-6)
    g2, e2 = _valuation_inputs(-0.01)
    assert br.own_valuation(g2, e2, g2.date.iloc[150].strftime("%Y-%m-%d"))["fifth"] == "cheap"


def test_own_valuation_ignores_later_weeks_and_needs_two_years():
    g, e = _valuation_inputs(0.01)
    as_of = g.date.iloc[150].strftime("%Y-%m-%d")
    later = g.copy()
    later.loc[later.index > 150, "close"] = 1e-3          # the future makes the stock look absurdly cheap
    assert br.own_valuation(later, e, as_of) == br.own_valuation(g, e, as_of)
    assert br.own_valuation(g, e, g.date.iloc[60].strftime("%Y-%m-%d")) is None


@pytest.mark.parametrize("as_of, shown, hidden", [
    ("2019-06-03", ["no measured record before this date"], ["2010-2019", "2020-2026"]),
    ("2024-06-03", ["+2.1 points in 2010-2019"], ["2020-2026", "[95% CI"]),
    ("2027-06-07", ["+2.1 points in 2010-2019", "+2.1 points in 2020-2026", "+2.3 points [95% CI +0.5, +3.9]"], ["no measured record"]),
])
def test_valuation_line_shows_only_the_record_known_on_the_date(as_of, shown, hidden):
    text = br.valuation_text({"pct": 0.9, "fifth": "cheap", "pe": 12.5, "ey": 8.0}, as_of)
    assert text.startswith("V1 | ") and "cheapest fifth" in text and "P/E 12.5" in text and "no one-week reading" in text
    assert all(s in text for s in shown) and not any(h in text for h in hidden)


def test_insider_line_states_the_published_effect_and_its_limits():
    text = br.insider_text({"window_days": 90, "purchases": 2, "buyers": 1, "purchase_value_usd": 1.25e6, "sales": 5, "sellers": 3})
    assert text.startswith("I1 | ") and "2 open-market purchases by 1 insider" in text and "$1.2M" in text
    assert "5 open-market sales by 3 insiders" in text and "sales carry no information" in text and "after 2007" in text
    assert br.insider_text(None).startswith("I1 | Insider filings not available")


def test_slow_evidence_is_on_one_month_decisions_only(monkeypatch):
    monkeypatch.setattr(br, "_panel", lambda: (P, S, "panel.pkl:test"))
    monkeypatch.setattr(br, "slow_evidence", lambda ticker, as_of: {"valuation": None, "insiders": None,
                                                                    "text": "V1 | slow line\nI1 | slow line"})
    month, week = br.card("AAA", AS_OF, "1m"), br.card("AAA", AS_OF, "1w")
    assert "V1 | slow line" in month["text"] and month["slow"]["insiders"] is None
    assert "V1 |" not in week["text"] and "slow" not in week


def test_journal_records_the_base_rate_data_switches():
    from argos.journal import _run_config
    env = _run_config({})["env"]
    assert {"DEBATE_EVIDENCE", "BASE_RATE_PANEL", "BASE_RATE_EVENTS", "CARD_LEAN"} <= set(env)


# ── Leans on the desk's bands with a 95% margin (CARD_LEAN=band; BRAIN_V3_INVESTIGATION.md 4.0b, fixes 1 and 2) ──

def test_band_variance_is_clustered_by_week_so_stocks_moving_together_add_no_information():
    rows = {(r["condition"], r["where"]): r for r in br.card_rows(P, S, "AAA", AS_OF, "1w")}
    own, both = rows[(br.BASE, "AAA")], rows[(br.BASE, "all stocks")]
    x = np.array([1.0 if i % 4 == 0 else 0.0 for i in range(29)])     # weeks 0-28 are known; every 4th ended past +2%
    assert own["band_var"] == pytest.approx(x.var() / len(x))
    assert both["n"] == 2 * own["n"] and both["band_var"] == pytest.approx(own["band_var"])   # the two stocks move together


def test_band_lean_counts_a_line_only_beyond_its_margin_and_at_least_five_points():
    base = {"rose_past_band": 0.40, "fell_past_band": 0.30, "band_var": 0.0}

    def line(up, dn, var):
        return {"rose_past_band": up, "fell_past_band": dn, "band_var": var}
    big = br.band_lean(line(0.50, 0.30, 0.0004), base)                 # +10 points, margin 1.96 x 2 points
    assert big["lean_pts"] == pytest.approx(10.0) and big["margin_pts"] == pytest.approx(3.92) and big["verdict"] == "counts"
    assert br.band_lean(line(0.30, 0.40, 0.0004), base)["lean_pts"] == pytest.approx(-20.0)
    assert br.band_lean(line(0.43, 0.30, 0.0), base)["verdict"] == "too small"          # real, but 3 points
    assert br.band_lean(line(0.30, 0.40, 0.02), base)["verdict"] == "within noise"      # -20 points, margin 27.7
    assert br.band_lean({"rose_past_band": None, "fell_past_band": None, "band_var": None}, base) is None


def test_band_card_prints_each_lean_for_a_buy_and_for_a_sell_with_its_margin():
    rows = br.card_rows(P, S, "AAA", WEEKS[32].strftime("%Y-%m-%d"), "1w")
    text = br.render(rows, "AAA", "1w", lean="band")
    lines = text.splitlines()
    assert "lean for a buy | lean for a sell | 95% margin | reads as" in lines[1] and "| rose |" not in lines[1]
    assert lines[2].startswith("E1 | every week (base rate) | AAA | 31 |") and lines[2].endswith("| base | base | | base")
    hot = next(s for s in lines if s.startswith("E3 | Hot week | AAA |"))
    assert hot.endswith("| +67.7 | -67.7 | ±16.5 | counts")      # 8 of 8 hot weeks ended past +2%, 10 of 31 weeks did
    assert "5 points" in lines[-1] and "same week" in lines[-1]
    assert br.render(rows, "AAA", "1w") == br.render(rows, "AAA", "1w", lean="rose")


def test_card_follows_the_lean_switch_without_a_stale_cache(monkeypatch):
    monkeypatch.setattr(br, "_panel", lambda: (P, S, "panel.pkl:test"))
    as_of = WEEKS[32].strftime("%Y-%m-%d")
    monkeypatch.delenv("CARD_LEAN", raising=False)
    rose = br.card("AAA", as_of, "1w")
    monkeypatch.setenv("CARD_LEAN", "band")
    band = br.card("AAA", as_of, "1w")
    assert rose["lean"] == "rose" and "95% margin" not in rose["text"]
    assert band["lean"] == "band" and "95% margin" in band["text"] and band["rows"] == rose["rows"]


BROWS = [
    {"id": "E1", "condition": br.BASE, "where": "NVDA", "n": 600, "up": 0.55,
     "rose_past_band": 0.40, "fell_past_band": 0.30, "band_var": 0.0002},
    {"id": "E2", "condition": br.BASE, "where": "all stocks", "n": 90000, "up": 0.54,
     "rose_past_band": 0.38, "fell_past_band": 0.32, "band_var": 0.00001},
    {"id": "E3", "condition": "Down 10%+ in the last week", "where": "NVDA", "n": 60, "up": 0.47,
     "rose_past_band": 0.30, "fell_past_band": 0.45, "band_var": 0.0004},
    {"id": "E4", "condition": "Down 10%+ in the last week", "where": "all stocks", "n": 5000, "up": 0.56,
     "rose_past_band": 0.40, "fell_past_band": 0.32, "band_var": 0.00005},
]
BMOVE = {"p_up": 0.28, "p_dn": 0.40, "p_big": 0.43, "horizon": "1w"}


def test_band_support_scores_cited_lines_on_the_bands_and_treats_m1_as_the_starting_point():
    text = "\n".join(f"{r['id']} | {r['condition']}" for r in BROWS) + "\nM1 | move-size"
    card = {"rows": BROWS}
    bull = br.cited_support(["E3", "E4", "M1", "E1"], "bull", card, BMOVE, text, lean="band")
    assert bull["lean"] == "band" and bull["valid"] == ["E3", "E4", "M1", "E1"]
    assert {d["id"]: (d["lean_pts"], d["margin_pts"], d["verdict"]) for d in bull["scored"]} == {
        "E3": (-25.0, 4.8, "counts"), "E4": (2.0, 1.5, "too small")}
    assert bull["counting"] == [] and bull["mean_lean_pts"] == -11.5       # E3 counts, but against a buy
    bear = br.cited_support(["E3", "M1"], "bear", card, BMOVE, text, lean="band")
    assert bear["counting"] == ["E3"] and bear["scored"][0]["lean_pts"] == 25.0
    assert br.cited_support(["E3"], "bull", card, BMOVE, text)["scored"][0]["lean_pts"] == -8.0   # default: share that rose
