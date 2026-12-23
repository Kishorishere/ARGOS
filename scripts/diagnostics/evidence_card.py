"""Evidence-card prototype: "the last N times this happened" for one ticker and date (zero tokens).

For every named setup that is true for the stock on the as-of date, print what
followed it in the past: on this stock and on all 244 stocks, against the plain
base rate. Only weeks whose outcome was already known on the as-of date are used.
This is the block proposed for the bull/bear prompt in BRAIN_V3_INVESTIGATION.md.

Run:  python scripts/diagnostics/evidence_card.py AMZN 2026-07-13
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from signal_census import H, load, setups  # noqa: E402

LAG = {"1w": 8, "1m": 32}          # calendar days until a week's forward return is known


def card(P: pd.DataFrame, S: dict, ticker: str, asof: str) -> str:
    asof_ts = pd.Timestamp(asof)
    today = np.flatnonzero(((P.ticker == ticker) & (P.date <= asof_ts) & (P.date > asof_ts - pd.Timedelta(days=6))).to_numpy())
    assert len(today), f"no panel row for {ticker} in the week ending {asof}"
    i = today[-1]
    active = [(k, m) for grp in ("stock", "market") for k, m in S[grp].items() if m[i]]
    L = [f"### Base rates for {ticker} as of {asof} (history only; outcomes known by this date)", ""]
    for h in ("1w", "1m"):
        y = P[f"fwd_{h}"].to_numpy()
        known = (P.date <= asof_ts - pd.Timedelta(days=LAG[h])).to_numpy() & np.isfinite(y)
        own = known & (P.ticker == ticker).to_numpy()
        b, c = H[h]["b"], H[h]["c"]
        def line(m: np.ndarray) -> str:
            r = y[m]
            return f"{len(r):,} | {100 * (r > 0).mean():.0f}% | {r.mean():+.1f}% | {100 * (r >= b).mean():.0f}% | {100 * (r <= -b).mean():.0f}% | {100 * (abs(r) >= c).mean():.0f}%" if len(r) >= 5 else f"{len(r)} | too few | | | |"
        L += [f"**Next {h}** (trade bands: +/-{b:g}% counts as a move, +/-{c:g}% as a big move)", "",
              "| Condition true today | where | times seen | up after | mean | rose past band | fell past band | big move |", "|---|---|---:|---:|---:|---:|---:|---:|",
              f"| (no condition: every week) | {ticker} | {line(own)} |", f"| (no condition: every week) | all stocks | {line(known)} |"]
        for k, m in active:
            L += [f"| {k} | {ticker} | {line(own & m)} |", f"| {k} | all stocks | {line(known & m)} |"]
        L.append("")
    return "\n".join(L)


if __name__ == "__main__":
    P = load().reset_index(drop=True)
    print(card(P, setups(P), sys.argv[1], sys.argv[2]))
