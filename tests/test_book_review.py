"""C1 harness: monthly books, picks with outcomes, a prompt without the future, the kept-vs-dropped test."""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import book_review as br  # noqa: E402


def _table():
    rows = []
    for d in ("2026-01-05", "2026-01-12", "2026-02-02", "2026-03-02"):
        for i in range(20):
            rows.append({"ticker": f"T{i:02d}", "date": pd.Timestamp(d), "score": float(i), "universe": "mid",
                         "r": float(i), "rx": 0.0})
    return pd.DataFrame(rows)


def test_book_dates_are_monthly_and_need_known_outcomes():
    t = _table()
    assert br.book_dates(t, "2026-01-01", "2026-12-31") == ["2026-01-05", "2026-02-02", "2026-03-02"]
    t.loc[t.date == "2026-03-02", "r"] = float("nan")
    assert br.book_dates(t, "2026-01-01", "2026-12-31") == ["2026-01-05", "2026-02-02"]


def test_picks_sides_and_outcome_relative_to_the_universe():
    p = br.picks(_table(), "2026-01-05", frac=0.1)
    longs = [x for x in p if x["side"] == "long"]
    shorts = [x for x in p if x["side"] == "short"]
    assert [x["ticker"] for x in longs] == ["T19", "T18"] and [x["ticker"] for x in shorts] == ["T00", "T01"]
    assert longs[0]["outcome"] == pytest.approx(19 - 9.5)   # universe mean of r = 9.5
    assert shorts[0]["outcome"] == pytest.approx(-(0 - 9.5))


def test_prompt_shows_the_side_and_never_the_outcome():
    pick = br.picks(_table(), "2026-01-05", frac=0.1)[0]
    s, u = br.messages(pick, {"r21": 3.0, "r63": -5.0, "bars_to_earn": 4}, [{"id": "H1", "date": "2026-01-04",
                                                                            "source": "x", "headline": "Deal"}])
    assert "LONG" in u and "H1" in u and "Deal" in u
    assert "outcome" not in u and "19.0" not in u


def test_kept_minus_dropped_with_permutation():
    rows = []
    for d in ("a", "b", "c", "d"):
        rows += [{"date": d, "decision": "drop", "outcome": -5.0}] + [{"date": d, "decision": "keep", "outcome": 1.0}] * 9
    res = br.kept_vs_dropped(rows, n_perm=2000)
    assert res["diff"] == pytest.approx(6.0) and res["n_drop"] == 4 and res["p"] < 0.01
    assert br.kept_vs_dropped(rows[:3] + [{"date": "a", "decision": "keep", "outcome": 0.0}], n_perm=100)["verdict"] == "inconclusive"
