"""Does the desk's rule-based technical score predict anything? (zero tokens)

Uses the clean composite from tech_composite_panel.py (freshness decay off) on
45 tickers, weekly from 2021, and the desk's own +/-0.15 threshold.
Output: reports/signal_census/tech_score.{md,json}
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
from signal_census import OUT, PANEL, block_counts, load  # noqa: E402


def ci_mean(dates: pd.Series, v: np.ndarray, step: int) -> list[float]:
    dc, u = pd.factorize(dates, sort=True)
    cnt = block_counts(len(u), step, B=400)
    with np.errstate(divide="ignore", invalid="ignore"):
        b = (cnt @ np.bincount(dc, v, len(u))) / (cnt @ np.bincount(dc, np.ones(len(v)), len(u)))
    return [float(np.nanpercentile(b, 2.5)), float(np.nanpercentile(b, 97.5))]


def main() -> None:
    P = load()
    T = P.dropna(subset=["tech_score"]).copy()
    res = {"n": int(len(T)), "tickers": int(T.ticker.nunique())}
    L = ["# The desk's technical score as a predictor (zero tokens)", "",
         f"{len(T):,} stock-weeks, {T.ticker.nunique()} tickers, {T.date.min().date()} to {T.date.max().date()}. Score = 0.65 x indicator net + 0.35 x multi-timeframe agreement "
         "(the no-Kronos formula), freshness decay switched off. Positive = the analyst says bullish.", "",
         "| Component | rank corr. with the PAST week | with the NEXT week [95% CI] | with the NEXT month [95% CI] |", "|---|---:|---|---|"]
    def rho_ci(a: str, b: str, step: int) -> tuple[float, list[float]]:
        d = T[["date", a, b]].dropna()
        r = float(stats.spearmanr(d[a], d[b])[0])
        rng, dates, g = np.random.default_rng(0), d["date"].unique(), {k: v for k, v in d.groupby("date")}
        bl = max(step, 1)
        vals = []
        for _ in range(300):                                   # moving blocks of dates
            starts = rng.integers(0, len(dates) - bl + 1, int(np.ceil(len(dates) / bl)))
            s = pd.concat([g[dates[j]] for st in starts for j in range(st, st + bl)])
            vals.append(stats.spearmanr(s[a], s[b])[0])
        return r, [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]
    for c, name in (("tech_score", "final technical score"), ("tech_ind", "indicator net (bull minus bear weights)"), ("tech_mtf", "multi-timeframe agreement"),
                    ("tech_ind_weekly_muted", "indicator net as the weekly backtests saw it (decay 0.25)")):
        past = float(stats.spearmanr(T[c], T["r5"], nan_policy="omit")[0])
        r1, c1 = rho_ci(c, "fwd_1w", 1)
        r4, c4 = rho_ci(c, "fwd_1m", 4)
        res[c] = {"past": past, "fwd_1w": r1, "ci_1w": c1, "fwd_1m": r4, "ci_1m": c4}
        L.append(f"| {name} | {past:+.3f} | {r1:+.3f} [{c1[0]:+.3f}, {c1[1]:+.3f}] | {r4:+.3f} [{c4[0]:+.3f}, {c4[1]:+.3f}] |")
    L += ["", "Calls at the desk's own threshold (score >= +0.15 bullish, <= -0.15 bearish):", "",
          "| Horizon | call | n | share of weeks | went the called way [95% CI] | same-direction base rate, all weeks | mean return after % | all weeks mean % | big move after (>= critical) | all weeks |", "|---|---|---:|---:|---|---:|---:|---:|---:|---:|"]
    for h, step, crit in (("1w", 1, 5.0), ("1m", 4, 10.0)):
        d = T.dropna(subset=[f"fwd_{h}"])
        y = d[f"fwd_{h}"].to_numpy()
        for call, m, way in (("bullish", (d.tech_score >= 0.15).to_numpy(), 1), ("bearish", (d.tech_score <= -0.15).to_numpy(), -1), ("neutral", (d.tech_score.abs() < 0.15).to_numpy(), 0)):
            hit = (np.sign(y[m]) == way).astype(float) if way else np.full(m.sum(), np.nan)
            ci = ci_mean(d["date"][m], hit, step) if way else [np.nan, np.nan]
            base = float((np.sign(y) == way).mean()) if way else np.nan
            res[f"{h}:{call}"] = {"n": int(m.sum()), "share": float(m.mean()), "hit": float(np.nanmean(hit)) if way else None, "ci": ci, "base": base,
                                  "mean": float(y[m].mean()), "all_mean": float(y.mean()), "big": float((abs(y[m]) >= crit).mean()), "all_big": float((abs(y) >= crit).mean())}
            L.append(f"| {h} | {call} | {m.sum():,} | {100 * m.mean():.0f}% | " + (f"{100 * np.nanmean(hit):.1f}% [{100 * ci[0]:.0f}, {100 * ci[1]:.0f}]" if way else "n/a") +
                     f" | " + (f"{100 * base:.1f}%" if way else "n/a") + f" | {y[m].mean():+.2f} | {y.mean():+.2f} | {100 * (abs(y[m]) >= crit).mean():.0f}% | {100 * (abs(y) >= crit).mean():.0f}% |")
    (OUT / "tech_score.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (OUT / "tech_score.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
