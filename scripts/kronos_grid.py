"""Kronos forecast grid: journal every Kronos forecast for one ticker over a date
range, under several context lengths, so its contribution to decisions can be
measured on its own (0 LLM tokens).

One record = one (ticker, as-of date, context length) call to the Colab
`/forecast_paths` endpoint: N seeded sample paths of `pred_len` bars, each bar
[open, high, low, close]. From one 21-bar call the evaluator reads the 1-day,
1-week and 1-month horizons (bars 1, 5, 21), so the grid covers all three.

Journal: logs/kronos_grid/<TICKER>/<date>__<model>_c<ctx>_n<paths>_s<seed>_h<pred_len>.json
  - resumable: an existing file is never re-requested
  - every record carries the inputs needed to re-run it (window dates, model,
    seed, amount mode, endpoint, argos git SHA)

Kronos down: retried twice, then a fresh /health; if that fails the run prints
KRONOS DOWN and exits 75. Re-run the Colab notebook, then the same command.

Usage:
  python scripts/kronos_grid.py --ticker RKLB --start 2024-12-02 --end 2026-11-30
  python scripts/kronos_grid.py --ticker RKLB --plan        # count only, no calls
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from dotenv import load_dotenv

REPO = Path(__file__).resolve().parents[1]
load_dotenv(REPO / ".env", override=True)

HEADERS = {"ngrok-skip-browser-warning": "1"}
KRONOS_DOWN_EXIT = 75
JOURNAL_ROOT = REPO / "logs" / "kronos_grid"
# own folder: argos.data.ohlcv_loader prunes older <TICKER>_*.pkl files in data/cache/ohlcv
PRICE_CACHE = REPO / "data" / "cache" / "kronos_grid_prices"


def git_sha() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=REPO,
                                       stderr=subprocess.DEVNULL, text=True).strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def load_prices(ticker: str, start: str, end: str, max_ctx: int) -> pd.DataFrame:
    """Daily split/dividend-adjusted OHLCV (auto_adjust=True, as argos.data.ohlcv_loader).
    Cached once per ticker per download day."""
    PRICE_CACHE.mkdir(parents=True, exist_ok=True)
    path = PRICE_CACHE / f"{ticker}_{datetime.now():%Y-%m-%d}.pkl"
    if path.exists():
        return pd.read_pickle(path)
    import yfinance as yf
    fetch_start = (pd.Timestamp(start) - pd.Timedelta(days=int(max_ctx * 1.6) + 30)).strftime("%Y-%m-%d")
    fetch_end = (pd.Timestamp(end) + pd.Timedelta(days=60)).strftime("%Y-%m-%d")  # forward bars for scoring
    df = yf.download(ticker, start=fetch_start, end=fetch_end, auto_adjust=True, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [c[0] for c in df.columns]
    df = df[["Open", "High", "Low", "Close", "Volume"]].dropna()
    df.index = pd.to_datetime(df.index).tz_localize(None) if df.index.tz is not None else pd.to_datetime(df.index)
    df.to_pickle(path)
    return df


def health(url: str) -> dict:
    r = requests.get(f"{url}/health", headers=HEADERS, timeout=15)
    r.raise_for_status()
    return r.json()


def kronos_down(detail: str, done: int, total: int) -> None:
    print("=" * 60, flush=True)
    print(f"KRONOS DOWN: {detail}", flush=True)
    print(f"  progress: {done}/{total} forecasts journalled (kept; resume skips them)", flush=True)
    print("  Re-run the Colab notebook, then re-run this exact command.", flush=True)
    print("=" * 60, flush=True)
    sys.exit(KRONOS_DOWN_EXIT)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ticker", required=True)
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--contexts", default="32,64,128,256")
    ap.add_argument("--cadence", choices=["daily", "weekly"], default="daily",
                    help="weekly = every 5th trading day (CPU runs)")
    ap.add_argument("--pred-len", type=int, default=21)
    ap.add_argument("--n-paths", type=int, default=30)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--amount", choices=["real", "zero"], default="real",
                    help="real = volume x mean(OHLC), Kronos's own default; zero = what argos sent before 2026-12-08")
    ap.add_argument("--plan", action="store_true")
    args = ap.parse_args()

    ticker = args.ticker.upper()
    ctxs = [int(c) for c in args.contexts.split(",")]
    url = (os.environ.get("KRONOS_ENDPOINT_URL") or "").rstrip("/")
    px = load_prices(ticker, args.start, args.end, max(ctxs))
    dates = [d for d in px.index if pd.Timestamp(args.start) <= d <= pd.Timestamp(args.end)]
    if args.cadence == "weekly":
        dates = dates[::5]
    out_dir = JOURNAL_ROOT / ticker
    out_dir.mkdir(parents=True, exist_ok=True)

    if not url:
        kronos_down("KRONOS_ENDPOINT_URL not set", 0, 0)
    try:
        h = health(url)
    except Exception as e:  # noqa: BLE001
        kronos_down(f"health check failed: {str(e).splitlines()[0][:160]}", 0, 0)
    model = str(h.get("model", "unknown")).split("/")[-1]

    jobs = []
    for d in dates:
        pos = px.index.get_loc(d)
        for ctx in ctxs:
            if pos + 1 < ctx:
                continue
            f = out_dir / f"{d:%Y-%m-%d}__{model}_c{ctx}_n{args.n_paths}_s{args.seed}_h{args.pred_len}.json"
            jobs.append((d, ctx, f))
    todo = [j for j in jobs if not j[2].exists()]
    print(f"{ticker}: {len(dates)} trading days x contexts {ctxs} = {len(jobs)} forecasts; "
          f"{len(jobs) - len(todo)} already journalled, {len(todo)} to run. model={model} "
          f"device={h.get('device')} | 0 LLM tokens", flush=True)
    if args.plan:
        return

    sha, t_run, done = git_sha(), time.time(), len(jobs) - len(todo)
    for i, (d, ctx, f) in enumerate(todo, 1):
        pos = px.index.get_loc(d)
        w = px.iloc[pos - ctx + 1: pos + 1]
        amount = (w["Volume"] * w[["Open", "High", "Low", "Close"]].mean(axis=1)) if args.amount == "real" \
            else w["Volume"] * 0.0
        candles = [{"timestamp": f"{ts:%Y-%m-%d}", "open": float(r.Open), "high": float(r.High),
                    "low": float(r.Low), "close": float(r.Close), "volume": float(r.Volume),
                    "amount": float(a)} for (ts, r), a in zip(w.iterrows(), amount)]
        payload = {"ticker": ticker, "candles": candles, "pred_len": args.pred_len,
                   "n_paths": args.n_paths, "seed": args.seed, "freq": "B"}
        res, err = None, None
        for attempt in range(3):
            try:
                r = requests.post(f"{url}/forecast_paths", json=payload, headers=HEADERS, timeout=int(os.environ.get("KRONOS_GRID_TIMEOUT_S", "1800")))
                r.raise_for_status()
                res = r.json()
                break
            except Exception as e:  # noqa: BLE001
                err = str(e).splitlines()[0][:160]
                time.sleep(3 * (attempt + 1))
        if res is None:
            try:
                health(url)
            except Exception:  # noqa: BLE001
                kronos_down(f"forecast failed ({err}) and /health is unreachable", done, len(jobs))
            print(f"  ! {d:%Y-%m-%d} c{ctx}: failed 3x with Kronos healthy ({err}), skipped; "
                  f"re-run retries it", flush=True)
            continue

        last = float(w["Close"].iloc[-1])
        rec = {
            "ticker": ticker, "as_of": f"{d:%Y-%m-%d}", "context_bars": ctx,
            "window": [f"{w.index[0]:%Y-%m-%d}", f"{w.index[-1]:%Y-%m-%d}"],
            "last_close": last,
            "gap_vs_window_mean_pct": round((last / float(w["Close"].mean()) - 1) * 100, 4),
            "model": res.get("model"), "mode": res.get("mode"), "seed": args.seed,
            "n_paths": res.get("n_paths"), "pred_len": args.pred_len, "amount_mode": args.amount,
            "fields": ["high", "low", "close"],
            "paths": [[[round(b[1], 4), round(b[2], 4), round(b[3], 4)] for b in p] for p in res["paths"]],
            "server_latency_s": res.get("latency_s"), "endpoint": url, "argos_version": sha,
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        f.write_text(json.dumps(rec), encoding="utf-8")
        done += 1
        if i % 25 == 0 or i == len(todo):
            el = time.time() - t_run
            print(f"  {done}/{len(jobs)} journalled  ({el / i:.1f}s each, "
                  f"~{(len(todo) - i) * el / i / 60:.0f} min left)", flush=True)
    print("Grid complete.", flush=True)


if __name__ == "__main__":
    main()
