"""Monthly ranked book: which stocks are likely to beat the others over the next month.

The edge hunt (docs/plan/edge_hunt.md) found no reliable one-stock direction signal, but a cross-sectional
ranker that holds up out of sample: a LightGBM trained on the 244-stock panel, applied unchanged to 184
mid-caps it never saw, earned +1.31% per month net of 0.20% cost long its top decile and short its bottom
decile (2016-2026, 95% CI [+0.55, +2.10], positive in all three eras; reports/edge_hunt/replication.md).

Scores are precomputed, out of sample, by scripts/diagnostics/rank_table.py into a local table (the same
pattern as argos.learn.move_size). Zero LLM calls. To use it for a new week, refresh the panels
(signal_panel_build.py / edge_replicate.py --build) and rerun rank_table.py.
"""
from __future__ import annotations

import hashlib
import os
import pickle
from pathlib import Path
from typing import Optional

import pandas as pd

DEFAULT_TABLE = Path(__file__).resolve().parents[2] / "data" / "cache" / "signal_panel" / "rank_oos.pkl"
MAX_AGE_DAYS = 6          # a weekly score serves the week it was made for
DECILE = 0.10
COST_PCT = 0.20           # per long-short spread per month, as in the edge hunt
EVIDENCE = ("Out-of-sample long-short, top minus bottom decile, 1 month: +1.31%/month net on 184 unseen mid-caps "
            "2016-2026 [95% CI +0.55, +2.10]; +1.21% on the 244 training-universe stocks (walk-forward). "
            "It ranks stocks against each other; it does not forecast the market's direction.")


def load_table(horizon: str = "1m") -> Optional[pd.DataFrame]:
    path = Path(os.environ.get("RANK_TABLE") or DEFAULT_TABLE)
    if not path.exists():
        return None
    raw = path.read_bytes()
    t = pickle.loads(raw).get(horizon)  # local cache written by scripts/diagnostics/rank_table.py on this machine
    if t is not None:
        t.attrs["table"] = f"{path.name}:{hashlib.sha256(raw).hexdigest()[:12]}"
    return t


def _select(t: pd.DataFrame, universe: str) -> pd.DataFrame:
    return t if universe == "all" else t[t["universe"] == universe]


def book(as_of: str, universe: str = "all", frac: float = DECILE, table: Optional[pd.DataFrame] = None) -> Optional[dict]:
    """Long the top `frac`, short the bottom `frac` of the newest scores at or before as_of; None if stale."""
    t = load_table() if table is None else table
    if t is None:
        return None
    d = pd.Timestamp(as_of)
    t = _select(t, universe)
    rows = t[(t["date"] <= d) & (t["date"] >= d - pd.Timedelta(days=MAX_AGE_DAYS))].dropna(subset=["score"])
    if rows.empty:
        return None
    day = rows["date"].max()
    g = rows[rows["date"] == day].sort_values("score", ascending=False).reset_index(drop=True)
    n, k = len(g), max(1, int(round(len(g) * frac)))
    g["rank_pct"] = 1 - g.index / max(n - 1, 1)

    def pick(x: pd.DataFrame) -> list[dict]:
        return [{"ticker": r.ticker, "score": round(float(r.score), 5), "rank_pct": round(float(r.rank_pct), 4),
                 "universe": r.universe} for r in x.itertuples()]
    return {"as_of": day.strftime("%Y-%m-%d"), "universe": universe, "n": n, "frac": frac,
            "long": pick(g.head(k)), "short": pick(g.tail(k).iloc[::-1]),
            "table": t.attrs.get("table"), "evidence": EVIDENCE}


def history(start: str, end: str, universe: str = "all", frac: float = DECILE, cost: float = COST_PCT,
            table: Optional[pd.DataFrame] = None) -> dict:
    """Realized net spread of each monthly book (dates at least 28 days apart) between start and end."""
    t = load_table() if table is None else table
    t = _select(t, universe).dropna(subset=["score", "r"])
    dates, last = [], None
    for d in sorted(t["date"][(t["date"] >= start) & (t["date"] <= end)].unique()):
        if last is None or d - last >= pd.Timedelta(days=28):
            dates.append(d)
            last = d
    periods = []
    for d in dates:
        g = t[t["date"] == d].sort_values("score", ascending=False)
        k = max(1, int(round(len(g) * frac)))
        spread = g.head(k)["r"].mean() - g.tail(k)["r"].mean()
        periods.append({"date": pd.Timestamp(d).strftime("%Y-%m-%d"), "n": len(g),
                        "long_mean": float(g.head(k)["r"].mean()), "short_mean": float(g.tail(k)["r"].mean()),
                        "spread_net": float(spread - cost)})
    x = [p["spread_net"] for p in periods]
    return {"universe": universe, "n": len(x), "cost_pct": cost, "periods": periods,
            "mean_net": sum(x) / len(x) if x else None,
            "share_positive": sum(v > 0 for v in x) / len(x) if x else None}
