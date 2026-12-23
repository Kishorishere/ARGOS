"""Run the desk's own indicator engine over a large panel (zero tokens).

The rule-based Technicals analyst scores  0.65*ind + 0.35*mtf  (no Kronos),
where ind comes from argos.indicators.compute_snapshot and mtf from the
multi-timeframe confluence. The journals hold ~290 of those; this computes the
same quantities for ~14,000 stock-weeks (45 tickers, weekly, 2021-2026) so they can be tested against forward
returns with real power.

Default: freshness (argos/indicators/freshness.py) is switched OFF. `net_raw` is
the engine's composite without it; `ind_weekly_muted` reproduces what a weekly
backtest fed the analyst before 2026-12-11, when a state file multiplied every
repeated signal by 0.25 (see BRAIN_V3_INVESTIGATION.md).

--fresh: the engine as the desk now runs it (signal age read from the bars),
desk tickers only because each row costs about a second.

Output: data/cache/signal_panel/tech_composite.pkl (or tech_composite_fresh.pkl)
"""
from __future__ import annotations

import json
import pickle
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
OUT = REPO / "data" / "cache" / "signal_panel"
START = "2021-01-01"
BARS = 409
DESK = ["MSFT", "GOOGL", "AAPL", "META", "COST", "AVGO", "NFLX", "SMCI", "RKLB", "CRWD", "AMZN", "NVDA", "TSLA", "ORCL", "KO"]


def _init(fresh: bool) -> None:
    import argos.indicators.engine as eng
    if not fresh:
        eng.apply_freshness = lambda sigs, earlier: sigs
        eng._earlier_keys = lambda df: []                # skip the look-back, it is the slow part


def work(args) -> list[dict]:
    t, d, dates = args
    import argos.indicators.engine as eng
    from argos.indicators.multi_timeframe import compute_multi_timeframe, confluence_score
    k = (d["Adj Close"] / d["Close"]).to_numpy()
    o, h, l, c, v = (d["Open"].to_numpy() * k, d["High"].to_numpy() * k, d["Low"].to_numpy() * k,
                     d["Adj Close"].to_numpy(), d["Volume"].to_numpy())
    idx = d.index
    ds = [x.strftime("%Y-%m-%d") for x in idx]
    out = []
    for day in dates:
        pos = idx.searchsorted(day, side="right") - 1
        if pos < 260 or idx[pos] != day:
            continue
        a = max(0, pos + 1 - BARS)
        recs = [{"date": ds[i], "open": float(o[i]), "high": float(h[i]), "low": float(l[i]),
                 "close": float(c[i]), "volume": float(v[i])} for i in range(a, pos + 1)]
        try:
            s = eng.compute_snapshot(recs, t, ds[pos])
            cf = confluence_score(compute_multi_timeframe(recs, t, ds[pos]))
        except Exception as e:  # one bad window must not kill the ticker
            out.append({"ticker": t, "date": day, "err": repr(e)[:80]})
            continue
        bull, bear = float(s.composite_bull_score or 0), float(s.composite_bear_score or 0)
        net = float(s.net_bias_score or 0)
        ind = max(-1.0, min(1.0, net / max(bull + bear, 1.0)))
        mtf = float(cf.get("score") or 0.0)
        out.append({"ticker": t, "date": day, "tech_bull": bull, "tech_bear": bear, "tech_net_raw": net,
                    "tech_ind": ind, "tech_ind_weekly_muted": max(-1.0, min(1.0, 0.25 * net)),
                    "tech_mtf": mtf, "tech_score": 0.65 * ind + 0.35 * mtf, "tech_n_fired": len(s.fired_signals or [])})
    return out


def main() -> None:
    px = pickle.load(open(OUT / "prices.pkl", "rb"))
    panel = pickle.load(open(OUT / "panel.pkl", "rb"))
    dates = sorted(d for d in panel["date"].unique() if d >= pd.Timestamp(START))
    oex = [t.replace(".", "-") for t in json.loads((OUT / "universe_raw.json").read_text())["oex"]]
    fresh = "--fresh" in sys.argv
    tickers = [t for t in dict.fromkeys(DESK + oex) if t in px][:len(DESK) if fresh else 45]   # desk names first, then S&P 100 alphabetically
    jobs = [(t, px[t], dates) for t in tickers]
    rows = []
    with Pool(3, initializer=_init, initargs=(fresh,)) as pool:
        for i, r in enumerate(pool.imap_unordered(work, jobs)):
            rows += r
            if i % 5 == 4:
                print(f"{i + 1}/{len(jobs)} tickers, {len(rows)} rows", flush=True)
    df = pd.DataFrame(rows)
    with open(OUT / ("tech_composite_fresh.pkl" if fresh else "tech_composite.pkl"), "wb") as f:
        pickle.dump(df, f)
    print("done", df.shape, "errors", int(df["err"].notna().sum()) if "err" in df else 0)


if __name__ == "__main__":
    main()
