"""S1: rank within sectors (docs/plan/edge_hunt.md). Zero tokens.

    python scripts/diagnostics/sector_pairs.py   -> reports/edge_hunt/sector_pairs.md
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
from argos.learn import ranker  # noqa: E402
from argos.positions.sectors import sector_of  # noqa: E402
from book_review import book_dates  # noqa: E402

FRAC, COST, MIN_SECTOR = 0.10, 0.20, 5


def book(g: pd.DataFrame, within_sector: bool) -> pd.DataFrame:
    """Picks for one date: side and outcome (vs sector mean if within_sector, else vs universe mean)."""
    g = g.copy()
    if within_sector:
        size = g.groupby("sector").ticker.transform("size")
        g.loc[size < MIN_SECTOR, "sector"] = "Other"
        g["pct"] = g.groupby("sector").score.rank(pct=True)
        g["bench"] = g.groupby("sector").r.transform("mean")
    else:
        g["pct"], g["bench"] = g.score.rank(pct=True), g.r.mean()
    k = max(1, int(round(len(g) * FRAC)))
    g = g.sort_values(["pct", "score"], ascending=False)
    lg, sh = g.head(k).assign(side=1), g.tail(k).assign(side=-1)
    out = pd.concat([lg, sh])
    out["outcome"] = out.side * (out.r - out.bench)
    return out


def run(universe: str) -> dict:
    t = ranker.load_table()
    t = t[t.universe == universe].dropna(subset=["score", "r"]).copy()
    t["sector"] = t.ticker.map({x: sector_of(x) for x in t.ticker.unique()})
    res = {}
    for name, ws in (("current (vs universe)", False), ("within sector (vs sector)", True)):
        rows = []
        for d in book_dates(t, "2016-01-01", "2026-12-31", universe=universe):
            b = book(t[t.date == pd.Timestamp(d)], ws)
            rows.append({"date": d, "acc": float((b.outcome > 0).mean()),
                         "spread": float(b[b.side == 1].r.mean() - b[b.side == -1].r.mean() - COST),
                         "n_sectors": int(b.sector.nunique())})
        res[name] = pd.DataFrame(rows)
    return res


def boot_diff(a: np.ndarray, b: np.ndarray, n: int = 2000, seed: int = 0) -> list[float]:
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(a), (n, len(a)))
    d = b[idx].mean(1) - a[idx].mean(1)
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def main() -> None:
    L = ["# S1: rank within sectors (pre-registered in docs/plan/edge_hunt.md)", "",
         "Monthly books 2016-2026, top/bottom 10%, same ranker scores. Accuracy = share of picks that beat (long) or trail "
         "(short) their benchmark: the whole universe for the current book, their own sector for the within-sector book. "
         "Spread = longs minus shorts, net of 0.20%. Intervals: bootstrap over months.", "",
         "| universe | book | months | pick accuracy | net spread % / month | months spread > 0 |", "|---|---|---:|---:|---:|---:|"]
    verdicts = []
    for u in ("mid", "main"):
        r = run(u)
        for name, df in r.items():
            L.append(f"| {u} | {name} | {len(df)} | {100 * df.acc.mean():.1f}% | {df.spread.mean():+.2f} | {100 * (df.spread > 0).mean():.0f}% |")
        a, b = (r[k] for k in r)
        ci = boot_diff(a.acc.to_numpy(), b.acc.to_numpy())
        cs = boot_diff(a.spread.to_numpy(), b.spread.to_numpy())
        verdicts.append(f"- {u}: accuracy within-sector minus current {100 * (b.acc.mean() - a.acc.mean()):+.1f} pts "
                        f"[{100 * ci[0]:+.1f}, {100 * ci[1]:+.1f}]; spread {b.spread.mean() - a.spread.mean():+.2f} "
                        f"[{cs[0]:+.2f}, {cs[1]:+.2f}]" + (f" -> **{'PASS' if ci[0] > 0 else 'FAIL'}** (primary)" if u == "mid" else " (secondary)"))
    L += [""] + verdicts
    out = REPO / "reports" / "edge_hunt" / "sector_pairs.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
