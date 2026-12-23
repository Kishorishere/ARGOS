"""Valuation and earnings growth against 3-month and 12-month returns (zero tokens).

P/E is the one valuation number the debaters see, as a bare level. Question:
does earnings yield (E/P, the inverse of P/E) or EPS growth say anything about
the next quarter or year, across stocks ("which stock?") or against the stock's
own history ("when?")?  TTM EPS = last four reported quarters known at the
as-of close (Yahoo earnings history, split-adjusted "street" EPS).

Output: reports/signal_census/valuation.{md,json}
"""
from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from signal_census import ERAS, OUT, PANEL, block_counts, cs_ic, ts_ic  # noqa: E402
from argos.learn import base_rates  # noqa: E402


def main() -> None:
    P = pickle.load(open(PANEL / "panel.pkl", "rb"))          # local caches built by signal_panel_build.py
    px = pickle.load(open(PANEL / "prices.pkl", "rb"))
    ev = pickle.load(open(PANEL / "events.pkl", "rb"))["earnings"]
    rows = []
    for t, g in P.groupby("ticker"):
        e = ev.get(t)
        if e is None or not len(e):
            continue
        e = e[~e.index.duplicated(keep="first")].sort_index()
        e = e[e["Reported EPS"].notna()]
        when = pd.DatetimeIndex(e.index.tz_convert("America/New_York").tz_localize(None).normalize()) + pd.Timedelta(days=1)   # usable from the next session
        eps = pd.Series(e["Reported EPS"].to_numpy(), index=when)
        ttm = eps.rolling(4).sum()
        yoy = ((eps - eps.shift(4)) / eps.shift(4).abs()).clip(-3, 3) * 100
        c = px[t]["Adj Close"]
        f1y = (c.shift(-252) / c - 1) * 100
        d = g[["ticker", "date", "close", "fwd_3m", "fwdx_3m"]].copy()
        pos = np.clip(ttm.index.searchsorted(d["date"].to_numpy(), side="right") - 1, 0, None)
        ok = (ttm.index[0] <= d["date"]).to_numpy()
        d["ey"] = base_rates.earnings_yield(d, e)            # the rule the desk's evidence card uses
        d["eps_yoy"] = np.where(ok, yoy.to_numpy()[pos], np.nan)
        d["fwd_1y"] = f1y.reindex(d["date"]).to_numpy()
        rows.append(d)
    D = pd.concat(rows).sort_values(["date", "ticker"]).reset_index(drop=True)
    spy = px["SPY"]["Adj Close"]
    D["fwdx_1y"] = D["fwd_1y"] - ((spy.shift(-252) / spy - 1) * 100).reindex(D["date"]).to_numpy()
    feats, lab = ["ey", "eps_yoy"], {"ey": "earnings yield (E/P = 1 / P/E)", "eps_yoy": "EPS growth, year on year"}
    res, L = {"n": int(D["ey"].notna().sum())}, ["# Valuation and growth at long horizons (zero tokens)", "",
          f"{int(D['ey'].notna().sum()):,} stock-weeks with a trailing-twelve-month EPS known at the as-of close, {D.ticker.nunique()} stocks, 2010-2026. "
          "Positive IC for earnings yield means cheap stocks (low P/E) did better.", "",
          "| Signal | horizon | which stock? cross-sec IC (t) | 2010-15 | 2016-20 | 2021-26 | when? within-stock IC [95% CI] |", "|---|---|---|---:|---:|---:|---|"]
    for h, step, tgt, tgtx in (("3m", 13, "fwd_3m", "fwdx_3m"), ("12m", 52, "fwd_1y", "fwdx_1y")):
        ic = cs_ic(D, feats, tgtx)
        ts = ts_ic(D, feats, tgt, step)
        for f in feats:
            s = ic[f].dropna()
            n_eff = len(s) / step
            t = float(s.mean() / (s.std(ddof=1) / np.sqrt(n_eff)))
            eras = {e: float(s[a:b].mean()) for e, (a, b) in ERAS.items()}
            res[f"{f}:{h}"] = {"cs_ic": float(s.mean()), "t": t, "eras": eras, "ts": ts.get(f)}
            v = ts.get(f) or {"rho": float("nan"), "ci": [float("nan")] * 2}
            L.append(f"| {lab[f]} | {h} | {s.mean():+.3f} ({t:+.1f}) | " + " | ".join(f"{eras[e]:+.3f}" for e in ERAS) + f" | {v['rho']:+.3f} [{v['ci'][0]:+.3f}, {v['ci'][1]:+.3f}] |")
    # Past-only version of "when?": the full-history rank above centres on future data, which flatters any price-level signal.
    D = D.sort_values(["ticker", "date"]).reset_index(drop=True)
    D["ey_pct"] = D.groupby("ticker")["ey"].transform(lambda x: x.expanding(min_periods=104).rank(pct=True))
    L += ["", "Past-only check: each stock's earnings yield ranked against its own earlier history only (at least 2 years).", "",
          "| Horizon | cheap vs own past (top fifth): n, mean %, share up | dear vs own past (bottom fifth): n, mean %, share up | every week: mean %, share up | cheap minus dear, pts [95% CI] | 2010-19 | 2020-26 |", "|---|---|---|---|---|---:|---:|"]
    for h, step, tgt in (("3m", 13, "fwd_3m"), ("12m", 52, "fwd_1y")):
        y, x = D[tgt].to_numpy(), D["ey_pct"].to_numpy()
        ok = np.isfinite(y) & np.isfinite(x)
        ch, de = ok & (x >= 0.8), ok & (x <= 0.2)
        dc, u = pd.factorize(D["date"], sort=True)
        cnt = block_counts(len(u), step, B=400)
        agg = lambda m, v: np.bincount(dc[m], v, len(u))
        with np.errstate(divide="ignore", invalid="ignore"):
            diff = (cnt @ agg(ch, y[ch])) / (cnt @ agg(ch, np.ones(ch.sum()))) - (cnt @ agg(de, y[de])) / (cnt @ agg(de, np.ones(de.sum())))
        ci = [float(np.nanpercentile(diff, 2.5)), float(np.nanpercentile(diff, 97.5))]
        era = {}
        for tag, a0, b0 in (("2010-19", "2010-01-01", "2019-12-31"), ("2020-26", "2020-01-01", "2026-12-31")):
            k = ((D["date"] >= a0) & (D["date"] <= b0)).to_numpy()
            era[tag] = float(y[ch & k].mean() - y[de & k].mean())
        res[f"past_only:{h}"] = {"n_cheap": int(ch.sum()), "cheap_mean": float(y[ch].mean()), "cheap_up": float((y[ch] > 0).mean()), "n_dear": int(de.sum()),
                                 "dear_mean": float(y[de].mean()), "dear_up": float((y[de] > 0).mean()), "all_mean": float(y[ok].mean()), "all_up": float((y[ok] > 0).mean()),
                                 "diff": float(y[ch].mean() - y[de].mean()), "ci": ci, "eras": era}
        L.append(f"| {h} | {ch.sum():,}, {y[ch].mean():+.1f}, {100 * (y[ch] > 0).mean():.0f}% | {de.sum():,}, {y[de].mean():+.1f}, {100 * (y[de] > 0).mean():.0f}% | "
                 f"{y[ok].mean():+.1f}, {100 * (y[ok] > 0).mean():.0f}% | {y[ch].mean() - y[de].mean():+.1f} [{ci[0]:+.1f}, {ci[1]:+.1f}] | {era['2010-19']:+.1f} | {era['2020-26']:+.1f} |")
    (OUT / "valuation.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (OUT / "valuation.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
