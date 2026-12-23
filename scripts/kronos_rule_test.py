"""Part K: the Kronos strong-tier rule, no LLM (pre-registered 2026-12-11).

Rule: Kronos 5-day forecast z = swing / the stock's 60-session 5-day sd
(argos.desk_arms.kronos_tier, cuts 0.25/0.75 fixed on dev dates).
STRONG and z > 0 -> BUY; STRONG and z < 0 -> SELL; otherwise HOLD.
The Kronos call is the desk's own (technicals._fetch_kronos_forecast: same
context, 5 samples, pred_len 10) on the desk's OHLCV window (load_ohlcv).

Run (needs Kronos):  python scripts/kronos_rule_test.py
Score (no Kronos):   python scripts/kronos_rule_test.py --report
Journals: logs/kronos_rule/<T>/<T>_<date>.json (resumable). Exit 75 = Kronos down.
"""
from __future__ import annotations

import argparse
import json
import sys
from math import comb
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # noqa: BLE001
    pass
from dotenv import load_dotenv  # noqa: E402

load_dotenv(REPO / ".env", override=True)

TICKERS = ["MSFT", "GOOGL", "AAPL", "META", "COST", "AVGO", "NFLX"]
DATES = [d.strftime("%Y-%m-%d") for d in pd.date_range("2026-06-01", "2026-11-23", freq="W-MON")]
LOG = REPO / "logs" / "kronos_rule"
OUT = REPO / "reports" / "kronos_rule"


def rule(tier: dict | None) -> str:
    if not tier or tier["tier"] != "strong":
        return "hold"
    return "buy" if tier["z"] > 0 else "sell"


def run(tickers: list[str] = TICKERS, dates: list[str] = DATES, log: Path = LOG, by_date: bool = False,
        reverse: bool = False) -> None:
    from argos.data.ohlcv_loader import load_ohlcv
    from argos.desk_arms import kronos_tier
    from argos.nodes.technicals import _fetch_kronos_forecast
    # by_date keeps every week's cross-section complete if the server dies part-way
    pairs = [(t, d) for d in dates for t in tickers] if by_date else [(t, d) for t in tickers for d in dates]
    for t, d in (pairs[::-1] if reverse else pairs):     # reverse lets a second client meet the first in the middle
        if True:
            p = log / t / f"{t}_{d}.json"
            if p.exists():
                continue
            win = load_ohlcv(t, d)
            fc, err = _fetch_kronos_forecast({"ticker": t, "as_of_date": d, "ohlcv_window": win})
            if fc is None:
                print(f"KRONOS DOWN at {t} {d}: {err}")
                sys.exit(75)
            closes = [float(r["close"]) for r in (win or {}).get("ohlcv", [])]
            kt = kronos_tier(fc, closes)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({"ticker": t, "date": d, "last_bar": (win.get("ohlcv") or [{}])[-1].get("date"),
                                     "kronos_forecast": fc, "tier": kt, "action": rule(kt)}), encoding="utf-8")
            print(f"{t} {d} swing {fc.get('swing_horizon_pct'):+.2f}% "
                  f"z {kt['z'] if kt else float('nan'):+.2f} {kt['tier'] if kt else '-'} -> {rule(kt)}")


def binom_two_sided(k: int, n: int) -> float:
    if n == 0:
        return 1.0
    pk = comb(n, k)
    return min(1.0, sum(comb(n, i) for i in range(n + 1) if comb(n, i) <= pk) / 2 ** n)


def report() -> None:
    from argos.eval.desk_metric import bands, baselines, correct, label, load_profile, score
    from decision_forensics import load_prices
    from replay_decision import _mcnemar
    bd = bands(load_profile("default_swing"))["1w"]
    rows = []
    for t in TICKERS:
        px = load_prices(t)
        c = px["Close"].dropna()
        for d in DATES:
            p = LOG / t / f"{t}_{d}.json"
            if not p.exists():
                continue
            r = json.loads(p.read_text(encoding="utf-8"))
            zone = label(px, d, bd)["zone"]
            i = c.index.searchsorted(pd.Timestamp(d), side="right") - 1
            nxt = float(c.iloc[i + 5] / c.iloc[i] - 1) * 100 if i + 5 < len(c) else np.nan
            kt = r["tier"] or {}
            hint_act = "hold" if kt.get("tier") in (None, "ignore") else ("buy" if kt["z"] > 0 else "sell")
            rows.append({"t": t, "d": d, "zone": zone, "next": nxt, "tier": kt.get("tier"), "z": kt.get("z"),
                         "act": r["action"], "hint_act": hint_act})
    df = pd.DataFrame(rows).dropna(subset=["zone"])
    md = ["# Part K: Kronos strong-tier rule, no LLM (pre-registered 2026-12-11)\n",
          f"n = {len(df)} decisions, {df.t.nunique()} tickers, weekly 2026-06-01 to 2026-11-23, "
          f"1w bands {bd.hold_band_pct}%/{bd.critical_pct}%, soft gray. Kronos-base.\n"]
    res = {"n": int(len(df))}
    for scope, g in [("all", df)] + [(t, df[df.t == t]) for t in TICKERS]:
        if g.empty:
            continue
        z = list(g.zone)
        s = score(list(g.act), z)
        sh = score(list(g.hint_act), z, n_boot=0)
        bl = baselines(z)
        ok_rule = [bool(correct(a, zz)) for a, zz in zip(g.act, z)]
        ok_hold = [bool(correct("hold", zz)) for zz in z]
        mc = _mcnemar(ok_hold, ok_rule)
        st = g[g.tier == "strong"].dropna(subset=["next"])
        k = int((np.sign(st.z) == np.sign(st.next)).sum())
        best = max(bl[b]["accuracy"] for b in ("always_hold", "always_buy", "always_sell"))
        ci = s.get("accuracy_ci95") or [np.nan, np.nan]
        md.append(f"\n## {scope} (n={len(g)})\n")
        md.append("| policy | soft acc | buy/hold/sell |\n|---|---:|---|")
        md.append(f"| **strong-tier rule** | **{s['accuracy']:.0%}** [{ci[0]:.0%}, {ci[1]:.0%}] | "
                  f"{s['mix']['buy']}/{s['mix']['hold']}/{s['mix']['sell']} |")
        md.append(f"| hint+strong rule (secondary) | {sh['accuracy']:.0%} | {sh['mix']['buy']}/{sh['mix']['hold']}/{sh['mix']['sell']} |")
        md.append(f"| always HOLD / BUY / SELL | {bl['always_hold']['accuracy']:.0%} / {bl['always_buy']['accuracy']:.0%} / "
                  f"{bl['always_sell']['accuracy']:.0%} | |")
        md.append(f"\nRule vs always-HOLD: {mc}. Strong-tier direction right {k}/{len(st)}"
                  f" (binomial p={binom_two_sided(k, len(st)):.3f}). UP capture {s['up_capture']}, "
                  f"DOWN capture {s['down_capture']}, wrong-way {s['wrong_way']}.")
        res[scope] = {"rule": s["accuracy"], "hint_strong": sh["accuracy"],
                      "baselines": {b: bl[b]["accuracy"] for b in bl if b.startswith("always")},
                      "vs_hold": mc, "strong_hit": [k, len(st)], "wrong_way": s["wrong_way"]}
        if scope == "all":
            win = s["accuracy"] > best and mc["p_exact"] < 0.05
            md.append(f"\n**Pre-registered success: {'YES' if win else 'NO'}** (rule {s['accuracy']:.0%}, best constant {best:.0%}).")
            res["success"] = bool(win)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (OUT / "summary.json").write_text(json.dumps(res, indent=2, default=str), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", action="store_true")
    # Part L reuses the forecast loop on other tickers and dates; the defaults are Part K's.
    ap.add_argument("--tickers", default=",".join(TICKERS))
    ap.add_argument("--start", default="2026-06-01")
    ap.add_argument("--end", default="2026-11-23")
    ap.add_argument("--log", default="kronos_rule", help="journal folder under logs/")
    ap.add_argument("--by-date", action="store_true")
    ap.add_argument("--reverse", action="store_true")
    a = ap.parse_args()
    if a.report:
        report()
    else:
        run(a.tickers.split(","), [d.strftime("%Y-%m-%d") for d in pd.date_range(a.start, a.end, freq="W-MON")],
            REPO / "logs" / a.log, a.by_date, a.reverse)
