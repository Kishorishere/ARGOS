"""P1: the same agent-desk decisions scored two ways.

"Paper protocol" = how published LLM-trading papers report (TradingAgents, FinMem, FinCon): per ticker, no costs,
accuracy on trades only, cumulative return and Sharpe vs buy-and-hold, best window shown, no significance test.
"Rigorous protocol" = this repo's rules: pooled over every decision, abstentions counted, accuracy against the
always-up base rate on the same weeks with a 95% interval, net of 0.10% per one-way trade, bootstrap over weeks.

No new LLM calls: reads the journalled final decisions in logs/decisions/.

    python scripts/diagnostics/protocol_compare.py   -> reports/edge_hunt/protocol_compare.md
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

SETS = {"2024 desk (nasdaq_focus)": ["nasdaq_focus/NVDA", "nasdaq_focus/TSLA", "nasdaq_focus/ORCL", "nasdaq_focus/KO"],
        "2026 desk (Kronos-base arm)": ["smci_luna_head_kbase/SMCI", "rklb_luna_head_kbase/RKLB",
                                        "crwd_luna_head_kbase/CRWD", "amzn_luna_head_kbase/AMZN"]}
H, COST = 5, 0.10
POS = {"buy": 1, "sell": -1, "hold": 0}


def decisions(px: dict) -> pd.DataFrame:
    rows = []
    for label, dirs in SETS.items():
        for d in dirs:
            for f in sorted((REPO / "logs" / "decisions" / d).glob("*.jsonl")):
                r = json.loads(f.read_text(encoding="utf-8").splitlines()[0])
                act = str((r.get("final_decision") or {}).get("action", "")).lower()
                if act not in POS:
                    continue
                c = px[r["ticker"]]["Adj Close"].dropna()
                i = c.index.searchsorted(pd.Timestamp(r["date"]))   # entry: close of the as-of day (or next session)
                if i + H >= len(c):
                    continue
                rows.append({"set": label, "ticker": r["ticker"], "date": r["date"], "action": act, "pos": POS[act],
                             "r": float(c.iloc[i + H] / c.iloc[i] - 1) * 100})
    return pd.DataFrame(rows)


def sharpe(x: pd.Series) -> float:
    return float(x.mean() / x.std(ddof=1) * np.sqrt(52)) if x.std(ddof=1) > 0 else float("nan")


def best_window(g: pd.DataFrame, n: int = 13) -> tuple[str, float, float, float]:
    """The 13-week (one quarter) window with the highest no-cost Sharpe: what a single-quarter paper can show."""
    best = (None, -np.inf, 0.0, float("nan"))
    s = g.pos * g.r
    for k in range(len(g) - n + 1):
        w = s.iloc[k:k + n]
        sr = sharpe(w)
        if np.isfinite(sr) and sr > best[1]:
            best = (f"{g.date.iloc[k]}..{g.date.iloc[k + n - 1]}", sr, float((1 + w / 100).prod() - 1) * 100,
                    sharpe(g.r.iloc[k:k + n]))
    return best


def boot_mean(x: np.ndarray, n: int = 5000) -> tuple[float, float]:
    rng = np.random.default_rng(0)
    b = rng.choice(x, (n, len(x))).mean(axis=1)
    return float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def main() -> None:
    px = pickle.load(open(REPO / "data" / "cache" / "signal_panel" / "prices.pkl", "rb"))  # local cache, this machine
    D = decisions(px)
    L = ["# P1: the same agent decisions, scored by the papers' protocol and by ours", "",
         f"{len(D)} journalled weekly decisions of the full agent desk (analysts, debate, judge, risk, PM), "
         f"{D.ticker.nunique()} tickers, {H}-session holding. No new LLM calls.", "",
         "## A. Paper protocol (per ticker, no costs, accuracy on trades only, vs buy-and-hold)", "",
         "| set | ticker | calls B/H/S | accuracy on trades | strategy return | Sharpe | buy-and-hold return | B&H Sharpe | best quarter Sharpe (return) | B&H Sharpe, same quarter |",
         "|---|---|---|---:|---:|---:|---:|---:|---|---:|"]
    for (s, t), g in D.groupby(["set", "ticker"], sort=False):
        g = g.sort_values("date")
        tr = g[g.pos != 0]
        acc = ((np.sign(tr.pos) == np.sign(tr.r)).mean() * 100) if len(tr) else float("nan")
        strat = g.pos * g.r
        bw, bsr, bret, bbh = best_window(g)
        L.append(f"| {s} | {t} | {(g.pos > 0).sum()}/{(g.pos == 0).sum()}/{(g.pos < 0).sum()} | {acc:.0f}% ({len(tr)}) | "
                 f"{((1 + strat / 100).prod() - 1) * 100:+.1f}% | {sharpe(strat):.2f} | {((1 + g.r / 100).prod() - 1) * 100:+.1f}% | "
                 f"{sharpe(g.r):.2f} | " + (f"{bsr:.2f} ({bret:+.1f}%, {bw}) | {bbh:.2f} |" if bw else "no trades | |"))
    L += ["", "## B. Rigorous protocol (pooled, abstentions counted, base rate, costs, intervals)", "",
          "| set | decisions | trades | accuracy on trades (95%) | always-up on the same weeks | net mean % / week (95%) | always-long mean % / week |",
          "|---|---:|---:|---|---:|---|---:|"]
    for s, g in list(D.groupby("set", sort=False)) + [("all", D)]:
        tr = g[g.pos != 0]
        k = int((np.sign(tr.pos) == np.sign(tr.r)).sum())
        lo, hi = wilson(k, len(tr))
        net = []
        for _, h in g.sort_values("date").groupby("ticker"):
            turn = h.pos.diff().abs().fillna(h.pos.abs())          # a switch long<->short is two one-way trades
            net.append(h.pos * h.r - turn * COST)
        net = pd.concat(net).to_numpy()
        a, b = boot_mean(net)
        L.append(f"| {s} | {len(g)} | {len(tr)} | {100 * k / len(tr):.1f}% ({100 * lo:.1f}-{100 * hi:.1f}%) | "
                 f"{100 * (tr.r > 0).mean():.1f}% | {net.mean():+.2f} ({a:+.2f}, {b:+.2f}) | {g.r.mean():+.2f} |")
    out = REPO / "reports" / "edge_hunt" / "protocol_compare.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
