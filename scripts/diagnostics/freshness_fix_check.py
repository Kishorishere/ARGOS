"""What the freshness fix (BRAIN_V3_INVESTIGATION.md, change 4.1) does to the technical verdict (zero tokens).

Compares, on the same stock-weeks, the desk's technical score with freshness
switched off (tech_composite.pkl) and with the fixed engine, where a signal's
age is read from the bars (tech_composite_fresh.pkl, `tech_composite_panel.py
--fresh`, the 15 desk tickers). Same +/-0.15 threshold as the desk.
Output: reports/signal_census/freshness_fix.{md,json}
"""
from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
from signal_census import OUT, PANEL  # noqa: E402

TH = 0.15


def call(s: pd.Series) -> np.ndarray:
    return np.where(s >= TH, "bullish", np.where(s <= -TH, "bearish", "neutral"))


def rho_ci(d: pd.DataFrame, a: str, b: str, step: int, B: int = 300) -> tuple[float, list[float]]:
    d = d[["date", a, b]].dropna()
    r = float(stats.spearmanr(d[a], d[b])[0])
    rng, dates, g = np.random.default_rng(0), d["date"].unique(), {k: v for k, v in d.groupby("date")}
    vals = []
    for _ in range(B):                                       # moving blocks of dates
        starts = rng.integers(0, len(dates) - step + 1, int(np.ceil(len(dates) / step)))
        s = pd.concat([g[dates[j]] for st in starts for j in range(st, st + step)])
        vals.append(stats.spearmanr(s[a], s[b])[0])
    return r, [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


def main() -> None:
    off = pickle.load(open(PANEL / "tech_composite.pkl", "rb"))            # local caches written by tech_composite_panel.py
    on = pickle.load(open(PANEL / "tech_composite_fresh.pkl", "rb"))
    P = pickle.load(open(PANEL / "panel.pkl", "rb"))[["ticker", "date", "r5", "fwd_1w", "fwd_1m"]]
    D = (off[["ticker", "date", "tech_score"]].rename(columns={"tech_score": "score_off"})
         .merge(on[["ticker", "date", "tech_score"]].rename(columns={"tech_score": "score_fixed"}), on=["ticker", "date"])
         .merge(P, on=["ticker", "date"], how="left"))
    D["call_off"], D["call_fixed"] = call(D.score_off), call(D.score_fixed)
    differ = (D.call_off != D.call_fixed)
    res = {"n": int(len(D)), "tickers": int(D.ticker.nunique()), "calls_differ": int(differ.sum()),
           "crosstab": pd.crosstab(D.call_off, D.call_fixed).to_dict()}
    L = ["# The freshness fix and the technical verdict (zero tokens)", "",
         f"{len(D):,} stock-weeks, {D.ticker.nunique()} desk tickers, {D.date.min().date()} to {D.date.max().date()}. "
         "'Off' = freshness switched off; 'fixed' = the engine as the desk now runs it (a signal's age read from the bars). "
         f"Verdict at the desk's +/-{TH} threshold.", "",
         f"Verdicts that differ: {differ.sum():,} of {len(D):,} ({100 * differ.mean():.1f}%).", "",
         "| freshness off (rows), fixed (columns) | bearish | neutral | bullish |", "|---|---:|---:|---:|"]
    ct = pd.crosstab(D.call_off, D.call_fixed).reindex(index=["bearish", "neutral", "bullish"], columns=["bearish", "neutral", "bullish"], fill_value=0)
    L += [f"| {i} | " + " | ".join(f"{v:,}" for v in ct.loc[i]) + " |" for i in ct.index]
    L += ["", "| Score | rank corr. with the PAST week | with the NEXT week [95% CI] | with the NEXT month [95% CI] |", "|---|---:|---|---|"]
    for c, name in (("score_off", "freshness off"), ("score_fixed", "fixed engine")):
        past = float(stats.spearmanr(D[c], D["r5"], nan_policy="omit")[0])
        r1, c1 = rho_ci(D, c, "fwd_1w", 1)
        r4, c4 = rho_ci(D, c, "fwd_1m", 4)
        res[c] = {"past": past, "fwd_1w": r1, "ci_1w": c1, "fwd_1m": r4, "ci_1m": c4}
        L.append(f"| {name} | {past:+.3f} | {r1:+.3f} [{c1[0]:+.3f}, {c1[1]:+.3f}] | {r4:+.3f} [{c4[0]:+.3f}, {c4[1]:+.3f}] |")
    L += ["", "Calls that went the called way over the next week (gross close-to-close sign):", "",
          "| Score | bullish calls: n, rose | bearish calls: n, fell |", "|---|---|---|"]
    d = D.dropna(subset=["fwd_1w"])
    for k, name in (("call_off", "freshness off"), ("call_fixed", "fixed engine")):
        bu, be = d[d[k] == "bullish"], d[d[k] == "bearish"]
        res[k] = {"bull_n": len(bu), "bull_rose": float((bu.fwd_1w > 0).mean()), "bear_n": len(be), "bear_fell": float((be.fwd_1w < 0).mean())}
        L.append(f"| {name} | {len(bu):,}, {100 * (bu.fwd_1w > 0).mean():.0f}% | {len(be):,}, {100 * (be.fwd_1w < 0).mean():.0f}% |")
    L.append(f"| all weeks | rose {100 * (d.fwd_1w > 0).mean():.0f}% | fell {100 * (d.fwd_1w < 0).mean():.0f}% |")
    (OUT / "freshness_fix.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (OUT / "freshness_fix.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
