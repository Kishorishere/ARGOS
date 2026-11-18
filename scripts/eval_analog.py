"""Walk-forward evaluation of the historical-analog engine (zero LLM calls).

Question: does "the last K similar setups went up X% of the time" carry
any information about the NEXT 5 days beyond the unconditional base rate?

For each ticker and each weekly as_of in [start, end]:
  * analogs are searched only among days whose 20d outcome was known at
    as_of (argos.analog.analogs_at enforces this);
  * signal = analog 5d p_up − base-rate 5d p_up (both from pre-as_of data);
  * realized = actual 5d forward return from as_of.

Reports per ticker and pooled: n, Spearman rank-IC(signal, realized) with a
bootstrap 95% CI, and the hit rate of sign(signal) vs sign(realized) when
|signal| ≥ 0.10, against the "always up" base.

Usage:
  python scripts/eval_analog.py --tickers NVDA TSLA ORCL KO --start 2016-01-01 --end 2025-10-31
Writes reports/analog/summary.json and summary.md.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from argos.analog import _history, analogs_at, compute_features  # noqa: E402

OUT = REPO_ROOT / "reports" / "analog"


def _spearman(a: np.ndarray, b: np.ndarray) -> float:
    ra = pd.Series(a).rank().to_numpy()
    rb = pd.Series(b).rank().to_numpy()
    if np.std(ra) == 0 or np.std(rb) == 0:
        return float("nan")
    return float(np.corrcoef(ra, rb)[0, 1])


def _boot_ci(a: np.ndarray, b: np.ndarray, n: int = 1000, seed: int = 7) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n):
        idx = rng.integers(0, len(a), len(a))
        vals.append(_spearman(a[idx], b[idx]))
    vals = [v for v in vals if not np.isnan(v)]
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))) if vals else (float("nan"),) * 2


def _summarize(rows: list[dict]) -> dict:
    if not rows:
        return {"n": 0}
    sig = np.array([r["signal"] for r in rows])
    real = np.array([r["realized_5d"] for r in rows])
    ic = _spearman(sig, real)
    lo, hi = _boot_ci(sig, real)
    strong = np.abs(sig) >= 0.10
    hit = float((np.sign(sig[strong]) == np.sign(real[strong])).mean()) if strong.any() else None
    return {
        "n": int(len(rows)),
        "rank_ic": round(ic, 4),
        "rank_ic_ci95": [round(lo, 4), round(hi, 4)],
        "n_strong": int(strong.sum()),
        "hit_rate_strong": None if hit is None else round(hit, 4),
        "always_up_rate": round(float((real > 0).mean()), 4),
        "mean_realized_when_signal_pos": round(float(real[sig > 0].mean()), 5) if (sig > 0).any() else None,
        "mean_realized_when_signal_neg": round(float(real[sig < 0].mean()), 5) if (sig < 0).any() else None,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tickers", nargs="+", default=["NVDA", "TSLA", "ORCL", "KO"])
    ap.add_argument("--start", default="2016-01-01")
    ap.add_argument("--end", default="2025-10-31")
    ap.add_argument("--k", type=int, default=30)
    args = ap.parse_args()

    per: dict[str, dict] = {}
    pooled: list[dict] = []
    for t in args.tickers:
        df = _history(t, (pd.Timestamp(args.end) + pd.Timedelta(days=40)).strftime("%Y-%m-%d"))
        feats = compute_features(df)
        dates = feats.index[(feats.index >= args.start) & (feats.index <= args.end)]
        weekly = pd.Series(dates, index=dates).groupby(dates.to_period("W")).first()
        rows = []
        for ts in weekly:
            q = feats.index.get_loc(ts)
            realized = feats.iloc[q]["fwd_5"]
            if pd.isna(realized):
                continue
            try:
                _, cand, _, picked = analogs_at(feats, q, args.k)
            except ValueError:
                continue
            a_up = float((feats.loc[picked, "fwd_5"] > 0).mean())
            b_up = float((cand["fwd_5"] > 0).mean())
            rows.append({"ticker": t, "date": ts.strftime("%Y-%m-%d"),
                         "signal": a_up - b_up, "realized_5d": float(realized)})
        per[t] = _summarize(rows)
        pooled += rows
        print(t, per[t])

    summary = {"question": "Does analog 5d p_up minus base rate rank next-5d returns?",
               "start": args.start, "end": args.end, "k": args.k, "cadence": "weekly",
               "per_ticker": per, "pooled": _summarize(pooled)}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    lines = ["# Historical-analog walk-forward (zero LLM)", "",
             f"Weekly as_of {args.start} → {args.end}, k={args.k}. Signal = analog 5d p_up − base 5d p_up "
             "(both from data before as_of). Rank-IC = Spearman(signal, realized 5d return).", "",
             "| Ticker | n | rank-IC | 95% CI | n(|sig|≥0.10) | hit rate (strong) | always-up |",
             "|---|---:|---:|---|---:|---:|---:|"]
    for t, r in {**per, "POOLED": summary["pooled"]}.items():
        if not r.get("n"):
            continue
        lines.append(f"| {t} | {r['n']} | {r['rank_ic']:+.3f} | [{r['rank_ic_ci95'][0]:+.3f}, {r['rank_ic_ci95'][1]:+.3f}] | "
                     f"{r['n_strong']} | {'' if r['hit_rate_strong'] is None else f'{r['hit_rate_strong']:.1%}'} | {r['always_up_rate']:.1%} |")
    lines += ["", "A CI that straddles 0 means no demonstrated predictive information at this sample size."]
    (OUT / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("pooled", summary["pooled"])


if __name__ == "__main__":
    main()
