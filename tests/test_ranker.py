"""Monthly ranked book: top / bottom decile of the ranker's scores on the as-of week."""
import pandas as pd
import pytest

from argos.learn import ranker


def _table():
    rows = []
    for d, shift in (("2026-10-05", 0.0), ("2026-11-02", 0.0)):
        for i in range(20):
            rows.append({"ticker": f"T{i:02d}", "date": pd.Timestamp(d), "score": i / 19 + shift,
                         "universe": "main" if i % 2 else "mid", "r": float(i - 10), "rx": 0.0})
    return pd.DataFrame(rows)


def test_book_takes_top_and_bottom_decile_of_the_latest_week():
    b = ranker.book("2026-11-04", table=_table())
    assert b["as_of"] == "2026-11-02" and b["n"] == 20
    assert [x["ticker"] for x in b["long"]] == ["T19", "T18"]
    assert [x["ticker"] for x in b["short"]] == ["T00", "T01"]
    assert "r" not in b["long"][0]  # the realized return never enters a book


def test_book_filters_universe_and_refuses_stale_scores():
    b = ranker.book("2026-11-02", universe="mid", table=_table())
    assert b["n"] == 10 and all(int(x["ticker"][1:]) % 2 == 0 for x in b["long"] + b["short"])
    assert ranker.book("2026-11-20", table=_table()) is None  # newest scores are 18 days old


def test_history_scores_each_monthly_book_net_of_cost():
    h = ranker.history("2026-01-01", "2026-12-31", table=_table(), cost=0.2)
    # long T18,T19 (r 8, 9) minus short T00,T01 (r -10, -9) = 8.5 + 9.5 = 18, minus 0.2
    assert [p["spread_net"] for p in h["periods"]] == pytest.approx([17.8, 17.8])
    assert h["mean_net"] == pytest.approx(17.8) and h["n"] == 2 and h["share_positive"] == 1.0
