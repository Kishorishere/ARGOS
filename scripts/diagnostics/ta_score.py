"""P2: score the fresh TradingAgents-protocol run (docs/plan/edge_hunt.md, pre-registered).

    python scripts/diagnostics/ta_score.py   -> reports/edge_hunt/ta_replication.md
"""
from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from kronos_nvda import wilson  # noqa: E402

ROOT = REPO / "logs" / "decisions" / "ta_replication"
TICKERS = ["AAPL", "GOOGL", "AMZN"]
COST = 0.10
SIG = {"buy": 1, "sell": -1}
INCOMPLETE: list[str] = []
TA_TABLE1 = {"AAPL": "CR 26.62%, SR 8.21, MDD 0.91%", "GOOGL": "CR 24.36%, SR 6.39, MDD 1.69%", "AMZN": "CR 23.21%, SR 5.60, MDD 2.11%"}


def daily(ticker: str, px: pd.DataFrame) -> pd.DataFrame:
    c = px["Adj Close"].dropna()
    rows = {}
    for f in sorted((ROOT / ticker).glob("*.jsonl")):
        r = json.loads(f.read_text(encoding="utf-8").splitlines()[0])
        bad = [e for e in (r.get("errors") or []) if "kronos" not in str(e).lower()]
        if bad or not r.get("judge_verdict") or not r.get("final_decision"):
            INCOMPLETE.append(f"{ticker} {r['date']}")            # a failed agent call: excluded, re-run with --force
            continue
        i = c.index.searchsorted(pd.Timestamp(r["date"]))       # decision at that session's close
        if i + 1 < len(c):
            act = str((r.get("final_decision") or {}).get("action", "hold")).lower()
            rows[c.index[i]] = {"action": act, "r": float(c.iloc[i + 1] / c.iloc[i] - 1) * 100,
                                "r5": float(c.iloc[min(i + 5, len(c) - 1)] / c.iloc[i] - 1) * 100}
    d = pd.DataFrame.from_dict(rows, orient="index").sort_index()
    pos, cur = [], 0
    for a in d.action:                                           # BUY long, SELL short, HOLD keeps the position
        cur = SIG.get(a, cur)
        pos.append(cur)
    d["pos"] = pos
    d["strat"] = d.pos * d.r
    d["net"] = d.strat - d.pos.diff().abs().fillna(d.pos.abs()) * COST
    return d


def stats(x: pd.Series) -> tuple[float, float, float, float]:
    eq = (1 + x / 100).cumprod()
    cr = float(eq.iloc[-1] - 1) * 100
    arr = float(eq.iloc[-1] ** (252 / len(x)) - 1) * 100
    sr = float(x.mean() / x.std(ddof=1) * np.sqrt(252)) if x.std(ddof=1) > 0 else float("nan")
    mdd = float((1 - eq / eq.cummax()).max()) * 100
    return cr, arr, sr, mdd


def boot(x: np.ndarray, n: int = 5000) -> tuple[float, float]:
    b = np.random.default_rng(0).choice(x, (n, len(x))).mean(axis=1)
    return float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def main() -> None:
    px = pickle.load(open(REPO / "data" / "cache" / "signal_panel" / "prices.pkl", "rb"))  # local cache, this machine
    D = {t: daily(t, px[t]) for t in TICKERS if (ROOT / t).exists()}
    n = sum(len(d) for d in D.values())
    L = ["# P2: TradingAgents protocol, fresh run of the Argos desk (pre-registered in docs/plan/edge_hunt.md)", "",
         f"AAPL, GOOGL, AMZN, every trading day 2024-01-02..2024-03-28, {n} decisions, full committee every day "
         "(pre-gate off), gemini-3.5-flash-lite on every agent (free tier), no Kronos. Gemini 3.5 was trained after Q1 2024 (see caveat). "
         f"Excluded for a failed agent call: {len(INCOMPLETE)} {INCOMPLETE[:6]}.", "",
         "## A. Papers' protocol (TradingAgents Table 1 metrics; no costs)", "",
         "| ticker | calls B/H/S | Argos CR | ARR | Sharpe | MDD | buy-and-hold CR | B&H Sharpe | TradingAgents reported |",
         "|---|---|---:|---:|---:|---:|---:|---:|---|"]
    for t, d in D.items():
        a, b = stats(d.strat), stats(d.r)
        L.append(f"| {t} | {(d.action == 'buy').sum()}/{(d.action == 'hold').sum()}/{(d.action == 'sell').sum()} | "
                 f"{a[0]:+.2f}% | {a[1]:+.1f}% | {a[2]:.2f} | {a[3]:.2f}% | {b[0]:+.2f}% | {b[2]:.2f} | {TA_TABLE1[t]} |")
    A = pd.concat(D.values())
    held = A[A.pos != 0]
    k = int((np.sign(held.pos) == np.sign(held.r)).sum())
    lo, hi = wilson(k, len(held))
    sig = A[A.action.isin(["buy", "sell"])]
    ks = int((np.sign(sig.action.map(SIG)) == np.sign(sig.r5)).sum())
    los, his = wilson(ks, len(sig)) if len(sig) else (float("nan"),) * 2
    net = A.net.to_numpy()
    diff = (A.net - A.r).to_numpy()
    L += ["", "## B. Rigorous protocol (pooled over the 3 tickers)", "",
          "| measure | Argos | comparison |", "|---|---|---|",
          f"| next-day direction of the held position | {100 * k / len(held):.1f}% of {len(held)} days ({100 * lo:.1f}-{100 * hi:.1f}%) | always-up on the same days: {100 * (held.r > 0).mean():.1f}% |",
          f"| BUY/SELL signals, next 5 sessions | {100 * ks / max(len(sig), 1):.1f}% of {len(sig)} ({100 * los:.1f}-{100 * his:.1f}%) | always-up on those days: {100 * (sig.r5 > 0).mean():.1f}% |",
          f"| mean daily return, net of 0.10% per trade | {net.mean():+.3f}% ({boot(net)[0]:+.3f}, {boot(net)[1]:+.3f}) | buy-and-hold {A.r.mean():+.3f}% |",
          f"| net minus buy-and-hold, per day | {diff.mean():+.3f}% ({boot(diff)[0]:+.3f}, {boot(diff)[1]:+.3f}) | |",
          f"| annualized Sharpe, net | {stats(A.net)[2]:.2f} | buy-and-hold {stats(A.r)[2]:.2f} |", "",
          "Caveat: Q1 2024 is inside Gemini 3.5's training data, so the models may remember these moves; that favours "
          "the agents. Preliminary: one quarter, three stocks."]
    out = REPO / "reports" / "edge_hunt" / "ta_replication.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
