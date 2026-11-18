"""Honest rule backtests (zero LLM) → reports/rules/summary.{json,md}.

Question: do simple published rules (Faber 10-month SMA, 50/200 trend,
Connors RSI(2)), optionally gated by the market regime, beat buy-and-hold
OUT OF SAMPLE after costs — and does the regime filter help?

Protocol (fixed before looking at results):
  * parameters from the literature, never tuned
  * in-sample 2010-01-01 … 2018-12-31, out-of-sample 2019-01-01 … latest
  * next-open fills, 5 bps/side base cost, stress at 10 and 20 bps
  * 6 variants (3 rules × regime gate on/off) → deflated Sharpe with n_trials=6
  * block-bootstrap (20d) CIs for Sharpe and for Sharpe(rule) − Sharpe(buy&hold)

Usage:  python scripts/backtest_rules.py [--tickers SPY QQQ NVDA TSLA ORCL KO]
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from argos.data.ohlcv_loader import _history_frames  # noqa: E402
from argos.regime import ALL as REGIME_TICKERS, regime_series  # noqa: E402
from argos.strategies.backtest import run_backtest  # noqa: E402
from argos.strategies.report import dsr, paired_vs_bh, perf, sharpe_ci  # noqa: E402
from argos.strategies.rules import RULES, gate_by_regime, today_signal  # noqa: E402

OUT = REPO_ROOT / "reports" / "rules"
IS_WIN = ("2010-01-01", "2018-12-31")
OOS_START = "2019-01-01"
RULE_NAMES = ["faber_10m", "trend_50_200", "rsi2"]
COSTS = [5.0, 10.0, 20.0]
N_TRIALS = len(RULE_NAMES) * 2

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("rules")


def _weekly(nav: pd.Series) -> list[list]:
    w = nav.resample("W-FRI").last().dropna()
    base = float(w.iloc[0]) if len(w) else 1.0
    return [[d.strftime("%Y-%m-%d"), round(float(v) / base, 4)] for d, v in w.items()]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tickers", nargs="+", default=["SPY", "QQQ", "NVDA", "TSLA", "ORCL", "KO"])
    args = ap.parse_args()
    tickers = [t.upper() for t in args.tickers]

    frames = _history_frames(sorted(set(tickers) | set(REGIME_TICKERS)))
    closes = pd.DataFrame({t: f["Close"] for t, f in frames.items() if f is not None and not f.empty})
    regime = regime_series(closes)["label"]
    last = max(f.index[-1] for f in frames.values() if f is not None and not f.empty).strftime("%Y-%m-%d")
    windows = {"in_sample": IS_WIN, "out_of_sample": (OOS_START, last)}

    results, curves, signals = [], {}, {}
    for t in tickers:
        df = frames.get(t)
        if df is None or df.empty or len(df) < 400:
            log.warning("skip %s: no history", t)
            continue
        df = df.dropna(subset=["Open", "High", "Low", "Close"])
        signals[t] = [today_signal(df, r) for r in RULE_NAMES]
        bh_sig = RULES["buy_hold"](df)
        for wname, (ws, we) in windows.items():
            bh = run_backtest(df, bh_sig, cost_bps=5.0, start=ws, end=we)
            bh_perf = perf(bh.nav, bh.trades, bh.exposure)
            results.append({"ticker": t, "window": wname, "rule": "buy_hold", "gated": False, "cost_bps": 5.0,
                            **bh_perf, "sharpe_ci95": sharpe_ci(bh.nav)})
            if wname == "out_of_sample":
                curves.setdefault(t, {})["buy_hold"] = _weekly(bh.nav)
            for rule in RULE_NAMES:
                base_sig = RULES[rule](df)
                for gated in (False, True):
                    sig = gate_by_regime(base_sig, regime) if gated else base_sig
                    name = rule + ("+regime" if gated else "")
                    for cost in COSTS:
                        bt = run_backtest(df, sig, cost_bps=cost, start=ws, end=we)
                        row = {"ticker": t, "window": wname, "rule": rule, "gated": gated, "cost_bps": cost,
                               **perf(bt.nav, bt.trades, bt.exposure)}
                        if cost == 5.0:
                            row["sharpe_ci95"] = sharpe_ci(bt.nav)
                            row["vs_buy_hold"] = paired_vs_bh(bt.nav, bh.nav)
                            row["deflated"] = dsr(bt.nav, N_TRIALS)
                            if wname == "out_of_sample":
                                curves[t][name] = _weekly(bt.nav)
                        results.append(row)
            log.info("%s %s done", t, wname)

    # ── Pooled OOS verdicts (base cost) ──────────────────────────────────────
    oos = [r for r in results if r["window"] == "out_of_sample" and r["cost_bps"] == 5.0 and r["rule"] != "buy_hold"]
    verdicts = {}
    for rule in RULE_NAMES:
        for gated in (False, True):
            rows = [r for r in oos if r["rule"] == rule and r["gated"] == gated and r.get("vs_buy_hold")]
            if not rows:
                continue
            beat = [r for r in rows if r["vs_buy_hold"]["sharpe_diff_ci95"][0] > 0]
            worse = [r for r in rows if r["vs_buy_hold"]["sharpe_diff_ci95"][1] < 0]
            bh_dd = {r["ticker"]: r["max_dd"] for r in results
                     if r["window"] == "out_of_sample" and r["rule"] == "buy_hold"}
            verdicts[rule + ("+regime" if gated else "")] = {
                "n_tickers": len(rows),
                "beats_bh_sharpe_ci": [r["ticker"] for r in beat],
                "worse_than_bh_ci": [r["ticker"] for r in worse],
                "mean_sharpe_diff": sum(r["vs_buy_hold"]["sharpe_diff"] for r in rows) / len(rows),
                "dsr_real": [r["ticker"] for r in rows if (r.get("deflated") or {}).get("verdict") == "real"],
                # ≥2 percentage points shallower than buy-and-hold (ties are noise)
                "smaller_max_dd": [r["ticker"] for r in rows if r["max_dd"] > bh_dd.get(r["ticker"], -1) + 0.02],
                "mean_exposure": sum((r.get("exposure") or 0) for r in rows) / len(rows),
            }

    summary = {
        "question": "Do simple published rules beat buy-and-hold out-of-sample after costs, and does the regime filter help?",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "protocol": {"in_sample": IS_WIN, "out_of_sample": [OOS_START, last], "fills": "next open",
                     "costs_bps_per_side": COSTS, "base_cost_bps": 5.0, "n_trials_for_dsr": N_TRIALS,
                     "bootstrap": "circular block, 20 sessions, 1000 draws", "sizing": "full allocation (0/100%)",
                     "parameters": "fixed from the literature, not tuned"},
        "tickers": tickers, "results": results, "verdicts_oos": verdicts,
        "oos_curves_weekly": curves, "today_signals": signals,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
    (OUT / "summary.md").write_text(_markdown(summary), encoding="utf-8")
    log.info("wrote %s", OUT / "summary.md")


def _pct(x):
    return "—" if x is None else f"{x * 100:+.1f}%"


def _num(x, nd=2):
    return "—" if x is None else f"{x:+.{nd}f}"


def _markdown(s: dict) -> str:
    p = s["protocol"]
    L = ["# Rule strategies vs buy-and-hold (zero LLM)", "",
         f"**Question:** {s['question']}", "",
         f"In-sample {p['in_sample'][0]} → {p['in_sample'][1]}; out-of-sample {p['out_of_sample'][0]} → "
         f"{p['out_of_sample'][1]}. Fills at next open, {p['base_cost_bps']:.0f} bps/side base cost "
         f"(stress {', '.join(str(int(c)) for c in p['costs_bps_per_side'])}), full allocation, parameters fixed. "
         f"Deflated Sharpe with n_trials={p['n_trials_for_dsr']}. Block-bootstrap 95% CIs.", "",
         "## Out-of-sample, base cost", "",
         "| Ticker | Strategy | CAGR | Sharpe | 95% CI | ΔSharpe vs B&H [95% CI] | Max DD | Exposure | Trades | DSR p |",
         "|---|---|---:|---:|---|---|---:|---:|---:|---:|"]
    rows = [r for r in s["results"] if r["window"] == "out_of_sample" and r["cost_bps"] == 5.0]
    for r in sorted(rows, key=lambda r: (r["ticker"], r["rule"] != "buy_hold", r["rule"], r["gated"])):
        name = r["rule"] + ("+regime" if r["gated"] else "")
        ci = r.get("sharpe_ci95") or (None, None)
        vs = r.get("vs_buy_hold") or {}
        dci = vs.get("sharpe_diff_ci95")
        L.append(f"| {r['ticker']} | {name} | {_pct(r.get('cagr'))} | {_num(r.get('sharpe'))} | "
                 f"[{_num(ci[0])}, {_num(ci[1])}] | "
                 + (f"{_num(vs.get('sharpe_diff'))} [{_num(dci[0])}, {_num(dci[1])}]" if dci else "—")
                 + f" | {_pct(r.get('max_dd'))} | {('—' if r.get('exposure') is None else f'{r['exposure']:.0%}')} | "
                 f"{r.get('n_trades', '—')} | "
                 + (f"{r['deflated']['deflated_probability']:.2f}" if r.get("deflated") else "—") + " |")
    L += ["", "## Pooled verdicts (out-of-sample, base cost)", "",
          "| Variant | beats B&H Sharpe (CI>0) | worse than B&H (CI<0) | mean ΔSharpe | smaller max DD | DSR 'real' | mean exposure |",
          "|---|---|---|---:|---|---|---:|"]
    for k, v in s["verdicts_oos"].items():
        L.append(f"| {k} | {', '.join(v['beats_bh_sharpe_ci']) or 'none'} | {', '.join(v['worse_than_bh_ci']) or 'none'} | "
                 f"{v['mean_sharpe_diff']:+.2f} | {', '.join(v['smaller_max_dd']) or 'none'} | "
                 f"{', '.join(v['dsr_real']) or 'none'} | {v['mean_exposure']:.0%} |")
    L += ["", "## Cost stress (out-of-sample Sharpe at 5 / 10 / 20 bps)", "",
          "| Ticker | Strategy | 5 bps | 10 bps | 20 bps |", "|---|---|---:|---:|---:|"]
    by = {}
    for r in s["results"]:
        if r["window"] == "out_of_sample" and r["rule"] != "buy_hold":
            by.setdefault((r["ticker"], r["rule"] + ("+regime" if r["gated"] else "")), {})[r["cost_bps"]] = r.get("sharpe")
    for (t, n), c in sorted(by.items()):
        L.append(f"| {t} | {n} | {_num(c.get(5.0))} | {_num(c.get(10.0))} | {_num(c.get(20.0))} |")
    L += ["", "Reading: a rule only 'beats' buy-and-hold here if the 95% CI of ΔSharpe is entirely above 0. "
          "DSR p is the deflated-Sharpe probability that the rule's OWN Sharpe is above zero after 6 trials — "
          "it is not a test against buy-and-hold (a strong stock makes every long-biased rule look 'real'). "
          "'Smaller max DD' requires ≥2 percentage points shallower than buy-and-hold. "
          "A smaller max drawdown at lower exposure is a risk benefit, not alpha. "
          "In-sample rows are in summary.json for comparison; nothing was tuned on either window."]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
