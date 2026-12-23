"""N1: does Kronos call NVDA's weekly direction? (docs/plan/edge_hunt.md, pre-registered)

    python scripts/diagnostics/kronos_nvda.py --run      # -> logs/experiments/kronos_nvda_base.jsonl (resumable)
    python scripts/diagnostics/kronos_nvda.py --report   # -> reports/edge_hunt/kronos_nvda.md
"""
from __future__ import annotations

import json
import os
import pickle
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kronos_rank import HDR, N_PATHS, REPO, SEED, candles, score  # noqa: E402

LOG = REPO / "logs" / "experiments" / "kronos_nvda_base.jsonl"
PRICES = REPO / "data" / "cache" / "signal_panel" / "prices.pkl"
H = 5


def dates(px: pd.DataFrame) -> list[pd.Timestamp]:
    idx = px.index[(px.index >= "2025-01-06") & (px.index <= "2026-11-30")]
    return [d for d in idx if d.weekday() == 0 and idx.get_loc(d) + H < len(px.index[px.index >= "2025-01-06"])]


def realized(px: pd.DataFrame, d: pd.Timestamp) -> float:
    c = px["Adj Close"]
    i = c.index.get_loc(d)
    return float(c.iloc[i + H] / c.iloc[i] - 1) * 100


def wilson(k: int, n: int) -> tuple[float, float]:
    z, p = 1.96, k / n
    m = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return m - h, m + h


def run() -> None:
    from dotenv import load_dotenv
    load_dotenv(REPO / ".env", override=True)
    url = os.environ["KRONOS_ENDPOINT_URL"].rstrip("/")
    h = requests.get(f"{url}/health", headers=HDR, timeout=30).json()
    if h.get("status") != "ok" or h.get("model") != "NeoQuasar/Kronos-base":
        sys.exit(f"KRONOS DOWN or not Kronos-base: {h}")
    px = pickle.load(open(PRICES, "rb"))["NVDA"]  # local cache written by the signal panel build
    have = {json.loads(l)["date"] for l in LOG.read_text(encoding="utf-8").splitlines() if '"score"' in l} if LOG.exists() else set()
    todo = [d for d in dates(px) if str(d.date()) not in have]
    print(f"{len(todo)} NVDA calls to go", flush=True)
    for d in todo:
        rec = {"ticker": "NVDA", "date": str(d.date()), "model": h["model"], "n_paths": N_PATHS, "seed": SEED, "pred_len": H}
        try:
            r = requests.post(f"{url}/forecast_paths", headers=HDR, timeout=120, json={
                "ticker": "NVDA", "candles": candles(px, str(d.date())), "pred_len": H, "n_paths": N_PATHS, "seed": SEED})
            r.raise_for_status()
            rec.update(score=score(r.json()), realized=realized(px, d))
        except Exception as e:  # noqa: BLE001 — journalled, retried on a re-run
            rec["error"] = f"{type(e).__name__}: {e}"[:200]
            print(rec["date"], rec["error"], flush=True)
        rec["at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
    print("done", flush=True)


def report() -> None:
    r = pd.DataFrame([json.loads(l) for l in LOG.read_text(encoding="utf-8").splitlines() if '"score"' in l])
    r = r.drop_duplicates("date")
    n = len(r)
    k = int(((r.score > 0) == (r.realized > 0)).sum())
    up = (r.realized > 0).mean()
    lo, hi = wilson(k, n)
    big = r[r.score.abs() >= r.score.abs().median()]
    kb = int(((big.score > 0) == (big.realized > 0)).sum())
    L = ["# N1: Kronos-base on NVDA weekly direction (pre-registered in docs/plan/edge_hunt.md)", "",
         f"{n} Mondays {r.date.min()}..{r.date.max()}, 10 seeded paths, 5 sessions ahead. **Preliminary (n ~ 100).**", "",
         "| caller | right | 95% interval |", "|---|---:|---|",
         f"| Kronos-base (UP if forecast > 0) | {100 * k / n:.1f}% ({k}/{n}) | {100 * lo:.1f}-{100 * hi:.1f}% |",
         f"| always up (base rate) | {100 * up:.1f}% | |",
         f"| Kronos-base, stronger half of forecasts | {100 * kb / len(big):.1f}% ({kb}/{len(big)}) | |", "",
         f"Kronos called UP {100 * (r.score > 0).mean():.0f}% of weeks. "
         f"Verdict: **{'PASS' if lo > up else 'FAIL'}** (interval must clear the always-up rate)."]
    out = REPO / "reports" / "edge_hunt" / "kronos_nvda.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    if "--report" in sys.argv:
        report()
