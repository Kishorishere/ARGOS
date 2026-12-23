"""Part J (Brain v2) report, exactly as pre-registered in
docs/plan/2026-12-08_decision_autopsy_plan.md: B2 vs F3h (primary), baselines,
B2 vs L, capture, wrong-way, debate balance, sentiment timing, per ticker.

Usage: python scripts/diagnostics/part_j_report.py
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # noqa: BLE001
    pass

from argos.eval.desk_metric import bands, baselines, correct, label, load_profile, score  # noqa: E402
from decision_forensics import latest, load_prices  # noqa: E402
from replay_decision import _mcnemar  # noqa: E402

TEST_START = {"CRWD": "2026-08-31", "AMZN": "2026-06-01"}
L_ROOT = {"CRWD": "logs/decisions/crwd_luna_head_kbase/CRWD", "AMZN": "logs/decisions/amzn_luna_head_kbase/AMZN"}
B2_ROOT = {"CRWD": "logs/decisions/crwd_brain_v2/CRWD", "AMZN": "logs/decisions/amzn_brain_v2/AMZN"}
F3H = {"CRWD": "logs/replay_decision/crwd_kbase/F3h.jsonl", "AMZN": "logs/replay_decision/amzn_kbase/F3h.jsonl"}
OUT = REPO / "reports/brain_v2"


def journal_dir(root: str, tk: str) -> dict:
    out = {}
    for p in sorted(glob.glob(str(REPO / root / "*.jsonl"))):
        r = latest(p)
        if r and r["date"] >= TEST_START[tk]:
            out[(tk, r["date"])] = r
    return out


def replay_file(path: str, tk: str) -> dict:
    out = {}
    p = REPO / path
    if p.exists():
        for line in open(p, encoding="utf-8"):
            if line.strip():
                r = json.loads(line)
                if r["date"] >= TEST_START[tk]:
                    out[(tk, r["date"])] = r  # last record wins
    return out


def act(r: dict) -> str:
    return ((r.get("final_decision") or {}).get("action") or "hold").lower()


def main() -> None:
    bd = bands(load_profile("default_swing"))["1w"]
    L, F, B = {}, {}, {}
    for tk in TEST_START:
        L.update(journal_dir(L_ROOT[tk], tk))
        F.update(replay_file(F3H[tk], tk))
        B.update(journal_dir(B2_ROOT[tk], tk))
    keys = sorted(set(L) & set(F) & set(B))
    px = {tk: load_prices(tk) for tk in TEST_START}
    zone = {k: label(px[k[0]], k[1], bd)["zone"] for k in keys}
    keys = [k for k in keys if zone[k] is not None]
    pol = {"L (legacy)": {k: act(L[k]) for k in keys}, "F3h (decision layer only)": {k: act(F[k]) for k in keys},
           "B2 (brain v2 + F3h)": {k: act(B[k]) for k in keys}}
    md = ["# Part J: Brain v2 on new dates (pre-registered 2026-12-11)\n",
          f"n = {len(keys)} paired decisions ({', '.join(f'{t} {sum(k[0] == t for k in keys)}' for t in TEST_START)}); "
          f"missing pairs: L {len(L)}, F3h {len(F)}, B2 {len(B)}. Preliminary (n < 40). 1w bands {bd.hold_band_pct}%/{bd.critical_pct}%, soft gray.\n"]
    res = {"n": len(keys)}
    for scope, ks in [("all", keys)] + [(t, [k for k in keys if k[0] == t]) for t in TEST_START]:
        if not ks:
            continue
        z = [zone[k] for k in ks]
        md.append(f"\n## {scope} (n={len(ks)}; zones {pd.Series(z).value_counts().to_dict()})\n")
        md.append("| policy | soft acc | 95% CI | UP capture | DOWN capture | wrong-way | buy/hold/sell |\n|---|---:|---|---:|---:|---:|---|")
        sc = {}
        for name, p in pol.items():
            s = score([p[k] for k in ks], z)
            sc[name] = s
            ci = s.get("accuracy_ci95") or [np.nan, np.nan]
            fmt = lambda v: "-" if v is None else f"{v:.0%}"
            md.append(f"| {name} | {s['accuracy']:.0%} | [{ci[0]:.0%}, {ci[1]:.0%}] | {fmt(s['up_capture'])} | "
                      f"{fmt(s['down_capture'])} | {s['wrong_way']} | {s['mix']['buy']}/{s['mix']['hold']}/{s['mix']['sell']} |")
        bl = baselines(z)
        md.append(f"| always BUY / SELL / HOLD | {bl['always_buy']['accuracy']:.0%} / {bl['always_sell']['accuracy']:.0%} / "
                  f"{bl['always_hold']['accuracy']:.0%} | | | | | |")
        ok = {n: [bool(correct(p[k], zone[k])) for k in ks] for n, p in pol.items()}
        prim = _mcnemar(ok["F3h (decision layer only)"], ok["B2 (brain v2 + F3h)"])
        sec = _mcnemar(ok["L (legacy)"], ok["B2 (brain v2 + F3h)"])
        md.append(f"\nPrimary B2 vs F3h: {prim}. Secondary B2 vs L: {sec}.")
        best_base = max(bl[b]["accuracy"] for b in ("always_buy", "always_sell", "always_hold"))
        res[scope] = {"scores": {n: {k: s[k] for k in ("accuracy", "up_capture", "down_capture", "wrong_way", "mix")}
                                 for n, s in sc.items()},
                      "baselines": {b: bl[b]["accuracy"] for b in ("always_buy", "always_sell", "always_hold")},
                      "b2_vs_f3h": prim, "b2_vs_l": sec, "best_baseline": best_base}
        if scope == "all":
            b2 = sc["B2 (brain v2 + F3h)"]["accuracy"]
            win = prim["p_exact"] < 0.05 and b2 > sc["F3h (decision layer only)"]["accuracy"] and b2 > best_base
            md.append(f"\n**Pre-registered success: {'YES' if win else 'NO'}** "
                      f"(B2 {b2:.0%} vs F3h {sc['F3h (decision layer only)']['accuracy']:.0%}, best baseline {best_base:.0%}).")
            res["success"] = bool(win)

    # Secondary diagnostics: does the brain itself change?
    md.append("\n## Brain diagnostics, L vs B2 (same dates)\n")
    md.append("| | L | B2 |\n|---|---:|---:|")
    rows = []
    for k in keys:
        close = px[k[0]]["Close"].dropna()
        i = close.index.searchsorted(pd.Timestamp(k[1]), side="right") - 1
        nxt = float(close.iloc[i + 5] / close.iloc[i] - 1) if i + 5 < len(close) else np.nan
        prv = float(close.iloc[i] / close.iloc[i - 5] - 1)
        for arm, J in (("L", L), ("B2", B)):
            r = J[k]
            d = r.get("debate") or {}
            s = ((r.get("analyst_signals") or {}).get("sentiment") or {}).get("signal")
            rows.append({"arm": arm, "k": k, "bull": (d.get("bull") or {}).get("confidence"),
                         "bear": (d.get("bear") or {}).get("confidence"),
                         "judge": (r.get("judge_verdict") or {}).get("winner_side"),
                         "sent": {"bullish": 1, "bearish": -1}.get(s, 0), "next": nxt, "prev": prv,
                         "kmove": (r.get("kronos_forecast") or {}).get("predicted_move_pct"),
                         "tok": ((r.get("token_usage") or {}).get("totals") or {}).get("total_tokens")})
    d = pd.DataFrame(rows)
    g = {a: d[d.arm == a].dropna(subset=["bull", "bear"]) for a in ("L", "B2")}

    def line(label_, f):
        md.append(f"| {label_} | {f(g['L'])} | {f(g['B2'])} |")
    line("mean bull / bear confidence", lambda t: f"{t.bull.mean():.2f} / {t.bear.mean():.2f}")
    line("bear more confident than bull", lambda t: f"{(t.bear > t.bull).mean():.0%}")
    line("corr(bull-bear gap, next 1w move)", lambda t: f"{(t.bull - t.bear).corr(t.next):+.2f}")
    line("judge bull / bear / tie", lambda t: "/".join(str((t.judge == s).sum()) for s in ("bull", "bear", "tie")))

    def sent_ag(t, col):
        s = t[t.sent != 0]
        return f"{(np.sign(s.sent) == np.sign(s[col])).mean():.0%} (n={len(s)})" if len(s) else "n=0"
    line("sentiment matches PAST week", lambda t: sent_ag(t, "prev"))
    line("sentiment matches NEXT week", lambda t: sent_ag(t, "next"))
    line("mean tokens / decision", lambda t: f"{d[d.arm == t.arm.iloc[0]].tok.mean():,.0f}")
    km = d.pivot_table(index="k", columns="arm", values="kmove", aggfunc="first")
    same = (km["L"].round(3) == km["B2"].round(3)).mean() if len(km) else np.nan
    md.append(f"\nKronos forecast identical in L and B2 on {same:.0%} of dates (seeded endpoint check).")
    res["kronos_identical"] = float(same)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (OUT / "summary.json").write_text(json.dumps(res, indent=2, default=str), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
