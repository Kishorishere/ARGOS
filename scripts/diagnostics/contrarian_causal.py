"""Robustness check on the contrarian finding of signal_census.py section B.

The within-stock IC there ranks each feature over the stock's FULL history, which
centres the predictor with future data (a Stambaugh-type bias that manufactures
mean reversion for price-level predictors). Here each reading is ranked against
the stock's OWN PAST ONLY (expanding window, at least 2 years), the forward
return is left raw, and no per-stock intercept is estimated.

Output: reports/signal_census/contrarian_causal.{md,json}
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
from signal_census import H, LABEL, OUT, block_counts, load  # noqa: E402

FEATS = ["d_sma200", "d_52wh", "d_sma50", "rsi14", "r63", "r21", "r5", "z20", "vix", "spy_d_sma200"]


def ci_ratio(dates: pd.Series, num: np.ndarray, den: np.ndarray, step: int) -> list[float]:
    dc, u = pd.factorize(dates, sort=True)
    counts = block_counts(len(u), step, B=400)
    sn, sd = np.bincount(dc, num, len(u)), np.bincount(dc, den, len(u))
    with np.errstate(divide="ignore", invalid="ignore"):
        v = (counts @ sn) / (counts @ sd)
    return [float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))]


def main() -> None:
    P = load().sort_values(["ticker", "date"]).reset_index(drop=True)
    res, L = {}, ["# Contrarian signals with past-only ranking (zero tokens)", "",
                  "Each reading is its percentile within the same stock's earlier history only (expanding, >= 104 weeks). "
                  "Rule tested: BUY when the reading is in the stock's lowest fifth so far, SELL when in its highest fifth "
                  "(reversed for VIX, where high = fear = buy). Brackets: 95% CI, whole dates resampled in blocks.", ""]
    pct = {}
    for f in FEATS:
        pct[f] = P.groupby("ticker")[f].transform(lambda s: s.expanding(min_periods=104).rank(pct=True))
    for h in ("1w", "1m"):
        step, y = H[h]["step"], P[f"fwd_{h}"].to_numpy()
        L += [f"## Next {h}", "",
              "| Reading | rank corr. with next return (past-only) | BUY signals: share up [CI] vs all weeks | mean % | SELL signals: share down [CI] vs all weeks | mean % | long-short mean signed % per trade [CI] | 2010-19 | 2020-26 |",
              "|---|---:|---|---:|---|---:|---|---:|---:|"]
        for f in FEATS:
            x = pct[f].to_numpy()
            sgn = 1.0 if f == "vix" else -1.0               # contrarian: low reading -> buy (VIX: high -> buy)
            ok = np.isfinite(x) & np.isfinite(y)
            rho = float(stats.spearmanr(sgn * x[ok], y[ok])[0])
            buy = ok & ((x <= 0.2) if sgn < 0 else (x >= 0.8))
            sell = ok & ((x >= 0.8) if sgn < 0 else (x <= 0.2))
            d = P["date"]
            up_b, dn_s = (y[buy] > 0).astype(float), (y[sell] < 0).astype(float)
            signed = np.r_[y[buy], -y[sell]]
            dd = pd.concat([d[buy], d[sell]])
            eras = {}
            for tag, a, b in (("2010-19", "2010-01-01", "2019-12-31"), ("2020-26", "2020-01-01", "2026-12-31")):
                k = ((dd >= a) & (dd <= b)).to_numpy()
                eras[tag] = float(signed[k].mean()) if k.sum() else np.nan
            r = {"rho": rho, "n_buy": int(buy.sum()), "n_sell": int(sell.sum()), "buy_up": float(up_b.mean()), "buy_up_ci": ci_ratio(d[buy], up_b, np.ones(buy.sum()), step),
                 "base_up": float((y[ok] > 0).mean()), "buy_mean": float(y[buy].mean()), "sell_down": float(dn_s.mean()),
                 "sell_down_ci": ci_ratio(d[sell], dn_s, np.ones(sell.sum()), step), "sell_mean": float(y[sell].mean()),
                 "ls": float(signed.mean()), "ls_ci": ci_ratio(dd, signed, np.ones(len(signed)), step), "eras": eras}
            res[f"{h}:{f}"] = r
            L.append(f"| {LABEL[f]} | {rho:+.3f} | {100 * r['buy_up']:.1f}% [{100 * r['buy_up_ci'][0]:.0f}, {100 * r['buy_up_ci'][1]:.0f}] vs {100 * r['base_up']:.1f}% | {r['buy_mean']:+.2f} | "
                     f"{100 * r['sell_down']:.1f}% [{100 * r['sell_down_ci'][0]:.0f}, {100 * r['sell_down_ci'][1]:.0f}] vs {100 * (1 - r['base_up']):.1f}% | {r['sell_mean']:+.2f} | "
                     f"{r['ls']:+.2f} [{r['ls_ci'][0]:+.2f}, {r['ls_ci'][1]:+.2f}] | {eras['2010-19']:+.2f} | {eras['2020-26']:+.2f} |")
        L.append("")
    (OUT / "contrarian_causal.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (OUT / "contrarian_causal.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
