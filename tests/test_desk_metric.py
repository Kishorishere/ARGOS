import numpy as np
import pandas as pd
import pytest

from argos.eval.desk_metric import (Band, baselines, bands, correct, correct_path, label,
                                    load_profile, score, scorecard, scorecard_md, zone_of)

B1W = Band("1w", 5, 2.0, 5.0, 3.0)


def _prices(closes, highs=None, lows=None):
    idx = pd.bdate_range("2025-01-01", periods=len(closes))
    c = np.array(closes, dtype=float)
    return pd.DataFrame({"Open": c, "High": highs if highs is not None else c,
                         "Low": lows if lows is not None else c, "Close": c}, index=idx)


def test_zones_and_soft_scoring():
    assert [zone_of(r, 2, 5) for r in (6, 5, 3, 1.9, 0, -1.9, -3, -5, -9)] == \
        ["UP", "UP", "GRAY+", "FLAT", "FLAT", "FLAT", "GRAY-", "DOWN", "DOWN"]
    assert correct("buy", "UP") and correct("sell", "DOWN") and correct("hold", "FLAT")
    assert not correct("hold", "UP") and not correct("buy", "FLAT") and not correct("buy", "DOWN")
    # soft gray: hold ok, right-way trade ok, wrong-way trade fails
    assert correct("hold", "GRAY+") and correct("buy", "GRAY+") and not correct("sell", "GRAY+")
    assert correct("strict" and "hold", "GRAY-", "strict") and not correct("sell", "GRAY-", "strict")
    assert correct("buy", "GRAY+", "exclude") is None


def test_path_label_stop_before_target():
    # +6% close after 5 bars, but bar 1 dips -4% (stop 3%) before the rally
    p = _prices([100, 99, 101, 103, 104, 106], lows=[100, 96, 101, 103, 104, 106])
    lab = label(p, p.index[0], B1W)
    assert lab["zone"] == "UP" and lab["long_stopped"] and not lab["long_target_first"]
    assert correct("buy", lab["zone"]) is True          # close-only: success
    assert correct_path("buy", lab) is False            # desk booking: stopped out first


def test_score_and_baselines():
    zones = ["UP", "UP", "FLAT", "FLAT", "DOWN", "GRAY+"]
    acts = ["buy", "hold", "hold", "buy", "sell", "buy"]
    s = score(acts, zones, n_boot=50)
    assert s["n"] == 6 and abs(s["accuracy"] - 4 / 6) < 1e-9
    assert s["up_capture"] == 0.5 and s["down_capture"] == 1.0 and s["flat_respect"] == 0.5
    assert s["missed_big_moves"] == 1 and s["wrong_way"] == 0
    b = baselines(zones, mix=s["mix"], n_random=20)
    assert abs(b["always_hold"]["accuracy"] - 3 / 6) < 1e-9  # FLAT x2 + GRAY+ (soft)


def test_default_profile_loads():
    bd = bands(load_profile("default_swing"))
    assert bd["1w"].hold_band_pct == 2.0 and bd["1w"].critical_pct == 5.0 and bd["1m"].bars == 21


# ── Decision scorecard (BRAIN_V3_INVESTIGATION.md, change 4.2) ───────────────

R10 = [6.0, -3.0, 1.0, -7.0, 0.5, 8.0, -1.0, 3.0, -6.0, 0.0]
A10 = ["buy", "buy", "sell", "sell", "hold", "hold", "hold", "hold", "hold", "hold"]


def test_scorecard_separates_direction_from_timing():
    c = scorecard(A10, R10, B1W, n_boot=200, n_shuffle=200)
    assert c["n"] == 10 and c["coverage"] == pytest.approx(0.4)
    # buy +6 and sell -7 are right and reach the band; buy -3 and sell +1 are wrong
    t = c["trades"]
    assert (t["n"], t["direction_right"], t["reached_band"]) == (4, 2, 2)
    assert t["mean_signed_return_pct"] == pytest.approx((6 - 3 - 1 + 7) / 4)
    assert t["direction_right_ci95"][0] < 0.5 < t["direction_right_ci95"][1]
    # holds on 0.5, 8, -1, 3, -6, 0: four stayed inside the critical level; of all ten weeks, six did
    h = c["holds"]
    assert (h["n"], h["inside_critical"]) == (6, 4)
    assert h["all_weeks_inside_critical_share"] == pytest.approx(0.6)
    assert c["accuracy"] == pytest.approx(0.6)
    assert c["big_moves"] == {"n": 4, "caught": 2, "missed_while_holding": 2, "wrong_way": 1}


def test_scorecard_has_four_fixed_baselines_on_the_same_rows():
    c = scorecard(A10, R10, B1W, n_boot=200, n_shuffle=0)
    b = c["baselines"]
    assert b["always_hold"] == pytest.approx(0.6)      # |r| < 5
    assert b["always_buy"] == pytest.approx(0.3)       # r >= +2: 6, 8, 3
    assert b["always_sell"] == pytest.approx(0.3)      # r <= -2: -3, -7, -6
    assert b["perfect_sign"] == pytest.approx(0.6)     # knows every sign, always trades: right when |r| >= 2
    d = c["vs_always_hold"]
    assert d["diff_pts"] == pytest.approx(0.0) and d["ci95"][0] <= 0.0 <= d["ci95"][1]


def test_scorecard_shuffle_says_whether_the_trades_were_placed_better_than_chance():
    # every trade sits on a big move, the right way: dealing the same calls at random does worse
    r = [6, -6, 7, -8] + [0.5] * 16
    acts = ["buy", "sell", "buy", "sell"] + ["hold"] * 16
    c = scorecard(acts, r, B1W, n_boot=0, n_shuffle=500)
    s = c["shuffled"]
    assert c["big_moves"]["caught"] == 4 and s["caught_expected"] < 1.5 and s["p_caught"] < 0.02
    assert s["accuracy"] < c["accuracy"] and s["p_accuracy"] < 0.02


def test_scorecard_intervals_resample_whole_dates():
    r, acts = [6, -6, 3, -3, 0.5, 1], ["buy"] * 6
    same_day = scorecard(acts, r, B1W, dates=["2026-06-01"] * 6, n_boot=200, n_shuffle=0)["trades"]
    lo, hi = same_day["mean_signed_return_ci95"]
    assert lo == pytest.approx(hi) and lo == pytest.approx(same_day["mean_signed_return_pct"])
    lo, hi = scorecard(acts, r, B1W, n_boot=200, n_shuffle=0)["trades"]["mean_signed_return_ci95"]
    assert lo < hi                                       # no dates given: every row is its own date


def test_scorecard_with_no_trades_reports_the_abstention_only():
    c = scorecard(["hold"] * 4, [0.5, 6, -1, 3], B1W, n_boot=50, n_shuffle=50)
    assert c["coverage"] == 0 and c["trades"]["n"] == 0 and c["trades"]["mean_signed_return_pct"] is None
    assert c["holds"]["inside_critical"] == 3 and c["shuffled"] is None


def test_scorecard_table_has_one_row_per_arm():
    lines = scorecard_md({"desk": scorecard(A10, R10, B1W, n_boot=50, n_shuffle=50),
                          "always hold": scorecard(["hold"] * 10, R10, B1W, n_boot=50, n_shuffle=50)})
    assert lines[0].startswith("| Arm |") and "always-HOLD" in lines[0] and "knows every sign" in lines[0]
    assert len(lines) == 4 and lines[2].startswith("| desk | 10 |") and lines[3].startswith("| always hold | 10 |")
    assert all(x.count("|") == lines[0].count("|") for x in lines)
