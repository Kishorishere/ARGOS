"""K1: Kronos as a cross-sectional ranker on the 2026 mid-cap books (docs/plan/edge_hunt.md, pre-registered).

    python scripts/diagnostics/kronos_rank.py --run      # forecasts, resumable -> logs/experiments/kronos_rank.jsonl
    python scripts/diagnostics/kronos_rank.py --report   # -> reports/edge_hunt/kronos_rank.md
"""
from __future__ import annotations

import json
import pickle
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import requests

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from argos.learn import ranker  # noqa: E402
from book_review import book_dates  # noqa: E402
from sector_pairs import book, boot_diff  # noqa: E402

import os
LOG = REPO / "logs" / "experiments" / os.environ.get("KRONOS_RANK_LOG", "kronos_rank.jsonl")  # one model per journal
PRICES = REPO / "data" / "cache" / "signal_panel_mid" / "prices.pkl"
HDR = {"ngrok-skip-browser-warning": "1"}
CONTEXT, PRED_LEN, N_PATHS, SEED = 400, 21, 10, 0


def candles(d: pd.DataFrame, as_of: str) -> list[dict]:
    d = d[d.index <= as_of].tail(CONTEXT)
    k = d["Adj Close"] / d["Close"]
    return [{"timestamp": str(i.date()), "open": float(r.Open * k[i]), "high": float(r.High * k[i]),
             "low": float(r.Low * k[i]), "close": float(r["Adj Close"]), "volume": float(r.Volume), "amount": 0.0}
            for i, r in d.iterrows()]


def score(resp: dict) -> float:
    last = float(resp["last_close"])
    return float(np.mean([(p[-1][3] / last - 1) * 100 for p in resp["paths"]]))


def rows() -> list[tuple[str, str]]:
    t = ranker.load_table()
    t = t[t.universe == "mid"]
    return [(x, d) for d in book_dates(t, "2026-01-01", "2026-12-31") for x in sorted(t[t.date == pd.Timestamp(d)].ticker)]


def done() -> dict:
    out = {}
    if LOG.exists():
        for line in LOG.read_text(encoding="utf-8").splitlines():
            if line.strip():
                x = json.loads(line)
                out[(x["ticker"], x["date"])] = x
    return out


def run() -> None:
    import os
    from dotenv import load_dotenv
    load_dotenv(REPO / ".env", override=True)
    url = os.environ["KRONOS_ENDPOINT_URL"].rstrip("/")
    h = requests.get(f"{url}/health", headers=HDR, timeout=30).json()
    if h.get("status") != "ok":
        sys.exit(f"KRONOS DOWN: {h}")
    models = {v.get("model") for v in done().values()}
    if models - {h.get("model")}:
        sys.exit(f"{LOG.name} holds forecasts from {models}; the server runs {h.get('model')}. Set KRONOS_RANK_LOG.")
    px = pickle.load(open(PRICES, "rb"))  # local cache written by edge_replicate.py --build
    prev = {k for k, v in done().items() if "score" in v}
    todo = [r for r in rows() if r not in prev]
    print(f"{len(todo)} forecasts to go ({len(prev)} done), model {h.get('model')}", flush=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    workers = int(os.environ.get("KRONOS_WORKERS", "1"))

    def one(row: tuple[str, str]) -> dict:
        tk, d = row
        # workers > 1: the server seeds a global RNG per request, so concurrent paths are not bit-reproducible
        rec = {"ticker": tk, "date": d, "model": h.get("model"), "n_paths": N_PATHS, "seed": SEED, "pred_len": PRED_LEN,
               "workers": workers}
        try:
            c = candles(px[tk], d)
            r = requests.post(f"{url}/forecast_paths", headers=HDR, timeout=120,
                              json={"ticker": tk, "candles": c, "pred_len": PRED_LEN, "n_paths": N_PATHS, "seed": SEED})
            r.raise_for_status()
            j = r.json()
            rec.update(score=score(j), last_close=j["last_close"], context_bars=j.get("context_bars"),
                       final_closes=[p[-1][3] for p in j["paths"]], latency_s=j.get("latency_s"))
        except Exception as e:  # noqa: BLE001 — journalled; the row stays to-do for a re-run
            rec["error"] = f"{type(e).__name__}: {e}"[:300]
        rec["at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        return rec

    from concurrent.futures import ThreadPoolExecutor
    fails = 0
    pool = ThreadPoolExecutor(workers)
    for i, rec in enumerate(pool.map(one, todo)):
        tk, d = rec["ticker"], rec["date"]
        fails = fails + 1 if rec.get("error") else 0
        with LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
        if i % 50 == 0 or rec.get("error"):
            print(f"{i + 1}/{len(todo)} {d} {tk} " + (f"ERROR {rec['error'][:120]}" if rec.get("error") else f"{rec['score']:+.2f}%"), flush=True)
        if fails >= 5:
            sys.exit("KRONOS DOWN: 5 failures in a row; re-run to resume once the server is back")
    print("done", flush=True)


def scores(name: str) -> dict:
    path = REPO / "logs" / "experiments" / name
    out = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            x = json.loads(line) if line.strip() else {}
            if "score" in x:
                out[(x["ticker"], x["date"])] = x["score"]
    return out


def report() -> None:
    t = ranker.load_table()
    t = t[t.universe == "mid"].copy()
    key = [(a, b.strftime("%Y-%m-%d")) for a, b in zip(t.ticker, t.date)]
    arms = {"Kronos-small": scores("kronos_rank.jsonl"), "Kronos-base": scores("kronos_rank_base.jsonl")}
    for n, k in arms.items():
        t[n] = [k.get(x) for x in key]
    dates = []
    for d in book_dates(t, "2026-01-01", "2026-12-31"):
        g = t[t.date == pd.Timestamp(d)]
        if all(g[n].notna().mean() >= 0.95 for n in arms):       # both arms complete on this date
            dates.append(d)
    if not dates:
        sys.exit("no monthly book date has both Kronos arms complete yet")
    g_all = []
    for d in dates:
        g = t[t.date == pd.Timestamp(d)].dropna(subset=["score", "r", *arms]).copy()
        g["ex"] = g.r - g.r.mean()
        g["ranker + base"] = (g.score.rank(pct=True) + g["Kronos-base"].rank(pct=True)) / 2
        g_all.append(g)
    cols = {"ranker": "score", "Kronos-small": "Kronos-small", "Kronos-base": "Kronos-base", "ranker + base": "ranker + base"}
    rows = {n: {"acc": [], "spread": [], "ic": []} for n in cols}
    for g in g_all:
        for n, c in cols.items():
            b = book(g.assign(score=g[c]), within_sector=False)
            rows[n]["acc"].append(float((b.outcome > 0).mean()))
            rows[n]["spread"].append(float(b[b.side == 1].r.clip(-50, 50).mean() - b[b.side == -1].r.clip(-50, 50).mean() - 0.20))
            rows[n]["ic"].append(g[c].corr(g.ex, method="spearman"))
    G = pd.concat(g_all)
    L = ["# K1 / K1b: Kronos as a ranker, small vs base (pre-registered in docs/plan/edge_hunt.md)", "",
         f"184 mid-caps, monthly 2026 books where both Kronos arms are complete: {len(dates)} "
         f"({dates[0]}..{dates[-1]}), {len(G):,} stock-months. **Preliminary: {len(dates)} months.** "
         "Book = top/bottom 10%, one month; pick right = beat (long) / trail (short) the universe average; "
         "spread net of 0.20%, returns clipped at +/-50%.", "",
         "| ranking by | pick accuracy | net long-short % / month | mean rank IC | months IC > 0 |", "|---|---:|---:|---:|---:|"]
    for n, v in rows.items():
        ic = np.array(v["ic"])
        L.append(f"| {n} | {100 * np.mean(v['acc']):.1f}% | {np.mean(v['spread']):+.2f} | {ic.mean():+.3f} | {(ic > 0).sum()}/{len(ic)} |")
    L += ["", "## Plain up/down calls (does the stock rise over the next month?)", "",
          "| caller | right | n |", "|---|---:|---:|"]
    up = (G.r > 0).mean()
    for n in arms:
        L.append(f"| {n}: up if forecast > 0 | {100 * ((G[n] > 0) == (G.r > 0)).mean():.1f}% | {len(G):,} |")
    L.append(f"| always up (base rate) | {100 * up:.1f}% | {len(G):,} |")
    L += ["", "| date | IC ranker | IC small | IC base |", "|---|---:|---:|---:|"]
    L += [f"| {d} | {rows['ranker']['ic'][i]:+.3f} | {rows['Kronos-small']['ic'][i]:+.3f} | {rows['Kronos-base']['ic'][i]:+.3f} |"
          for i, d in enumerate(dates)]
    out = REPO / "reports" / "edge_hunt" / "kronos_rank.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    if "--report" in sys.argv:
        report()
