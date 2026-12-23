"""Inside the move-size gate, which simple direction rule (if any) beats HOLD? (zero tokens)

Gate (Part L addendum G): 0.55 x (p_up + p_dn) > 1 - p_big, probabilities from the
walk-forward model in signal_ml.py (each year predicted by a model trained on
earlier years). Six fixed direction rules are scored on the gated weeks only.
Output: reports/signal_census/gate_direction.{md,json}
"""
from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from signal_census import OUT, PANEL, block_counts, load  # noqa: E402

RULES = {"always BUY": lambda m: np.ones(len(m)), "always SELL": lambda m: -np.ones(len(m)),
         "reversal: against last week's move": lambda m: -np.sign(m.r5), "momentum: with last month's move": lambda m: np.sign(m.r21),
         "trend: BUY above the 200-day average, SELL below": lambda m: np.sign(m.d_sma200),
         "model's own direction (larger of p_up, p_dn)": lambda m: np.where(m.p_up > m.p_dn, 1.0, -1.0)}


def ci(dates: pd.Series, v: np.ndarray, step: int) -> list[float]:
    dc, u = pd.factorize(dates, sort=True)
    cnt = block_counts(len(u), step, B=400)
    with np.errstate(divide="ignore", invalid="ignore"):
        b = (cnt @ np.bincount(dc, v, len(u))) / (cnt @ np.bincount(dc, np.ones(len(v)), len(u)))
    return [float(np.nanpercentile(b, 2.5)), float(np.nanpercentile(b, 97.5))]


def main() -> None:
    P = load()
    o = pickle.load(open(PANEL / "ml_oos.pkl", "rb"))          # local cache written by signal_ml.py
    res, L = {}, ["# Direction rules inside the move-size gate (zero tokens)", "",
                  "Gated weeks only, out of sample 2016-2026, 244 stocks. 'Minus HOLD' is the difference in desk soft accuracy on those weeks; brackets are 95% intervals, dates resampled in blocks.", ""]
    for h, b, c, step in (("1w", 2.0, 5.0, 1), ("1m", 4.0, 10.0, 4)):
        m = o[h].merge(P[["ticker", "date", "r5", "r21", "d_sma200"]], on=["ticker", "date"], how="left").dropna(subset=["r", "r5", "r21", "d_sma200"])
        m = m[0.55 * (m.p_up + m.p_dn) > 1 - m.p_big].reset_index(drop=True)
        r = m.r.to_numpy()
        hold = (np.abs(r) < c).astype(float)
        yr = m.date.dt.year
        L += [f"## Next {h}: {len(m):,} gated stock-weeks; HOLD is right on {100 * hold.mean():.1f}% of them; {100 * (r > 0).mean():.1f}% rose", "",
              "| Direction rule | direction right | scored correct | minus HOLD, pts [95% CI] | mean signed return % [95% CI] | minus HOLD by era: 2016-19 / 2020-23 / 2024-26 |", "|---|---:|---:|---|---|---|"]
        for name, fn in RULES.items():
            a = np.array(fn(m), float)      # copy: pandas 3 hands out read-only views
            a[a == 0] = 1.0
            ok = np.where(a > 0, r >= b, r <= -b).astype(float)
            d = ok - hold
            eras = [100 * d[((yr >= lo) & (yr <= hi)).to_numpy()].mean() for lo, hi in ((2016, 2019), (2020, 2023), (2024, 2026))]
            cd, cr = ci(m["date"], d, step), ci(m["date"], a * r, step)
            res[f"{h}:{name}"] = {"n": int(len(m)), "dir_right": float((np.sign(r) == a).mean()), "correct": float(ok.mean()), "minus_hold": float(d.mean()), "ci": cd,
                                  "mean_signed": float((a * r).mean()), "ci_ret": cr, "eras": eras}
            L.append(f"| {name} | {100 * (np.sign(r) == a).mean():.1f}% | {100 * ok.mean():.1f}% | {100 * d.mean():+.1f} [{100 * cd[0]:+.1f}, {100 * cd[1]:+.1f}] | "
                     f"{(a * r).mean():+.2f} [{cr[0]:+.2f}, {cr[1]:+.2f}] | {eras[0]:+.1f} / {eras[1]:+.1f} / {eras[2]:+.1f} |")
        L.append("")
    (OUT / "gate_direction.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (OUT / "gate_direction.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
