"""Brain forensics: does any upstream input carry direction? (zero LLM tokens)

Measures every information-layer input that reaches the debate and the PM
against what the price did next, on journals that already exist:

  A  Kronos magnitude tiers: is a big forecast move more often right than a
     small one? (desk journals + the Kronos-small RKLB grid for a larger n)
  B  News timing: does the sentiment call follow the move that already
     happened (trailing return) or the move that comes next (forward)?
     Also: share of headlines that are price-reaction headlines.
  C  Fundamentals timing: days since the latest 10-Q/10-K at each decision,
     and whether a filing fell inside each horizon's look-back window.
  D  Debate/judge: bull vs bear confidence against the analyst evidence and
     against the realized move.
  E  Technicals rules: how often the Kronos input is saturated at +-1.
  F  Ensemble probability_up per horizon: hit rate and Brier score.

Usage:
  python scripts/diagnostics/brain_forensics.py --out reports/autopsy/brain_forensics
"""
from __future__ import annotations

import argparse
import glob
import json
import re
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

from decision_forensics import latest, load_prices  # noqa: E402

ROOTS = {
    "RKLB": "logs/decisions/rklb_luna_head_kbase/RKLB",
    "SMCI": "logs/decisions/smci_luna_head_kbase/SMCI",
    "CRWD": "logs/decisions/crwd_luna_head_kbase/CRWD",
}
H = {"1d": 1, "1w": 5, "2w": 10, "1m": 21}
TIERS = [(0.0, 1.2, "tiny <1.2%"), (1.2, 5.0, "medium 1.2-5%"), (5.0, 1e9, "large >=5%")]
SIG = {"bullish": 1, "bearish": -1, "neutral": 0}

REACTION = re.compile(
    r"(shares?|stock)\b.*\b(jump|jumps|soar|soars|surge|surges|rall(y|ies)|rise|rises|climb|climbs|"
    r"gain|gains|fall|falls|drop|drops|slide|slides|sink|sinks|plunge|plunges|tumble|tumbles|"
    r"slump|slumps|down|up|higher|lower|rebound|rebounds)\b"
    r"|why .*(stock|shares)|(stock|shares) (is|are) (up|down|moving)|\b\d+(\.\d+)?%",
    re.I,
)


def fwd(px: pd.Series, day: pd.Timestamp, h: int) -> float | None:
    idx = px.index.searchsorted(day, side="right") - 1
    if idx < 0 or idx + h >= len(px):
        return None
    return float(px.iloc[idx + h] / px.iloc[idx] - 1) * 100


def back(px: pd.Series, day: pd.Timestamp, h: int) -> float | None:
    idx = px.index.searchsorted(day, side="right") - 1
    if idx - h < 0:
        return None
    return float(px.iloc[idx] / px.iloc[idx - h] - 1) * 100


def hit(pred: float, real: float | None) -> float | None:
    if real is None or pred == 0:
        return None
    return float(np.sign(pred) == np.sign(real))


def rows() -> pd.DataFrame:
    out = []
    for tk, root in ROOTS.items():
        px = load_prices(tk)["Close"].dropna()
        for p in sorted(glob.glob(str(REPO / root / "*.jsonl"))):
            r = latest(p)
            if not r:
                continue
            day = pd.Timestamp(r["date"])
            sig = r.get("analyst_signals") or {}
            kf = r.get("kronos_forecast") or {}
            fd = (sig.get("fundamentals") or {}).get("data") or {}
            news = (sig.get("sentiment") or {}).get("news") or {}
            heads = news.get("headlines") or []
            deb = r.get("debate") or {}
            mh = (r.get("multi_horizon_forecast") or {}).get("ensemble_by_horizon") or {}
            ti = ((sig.get("technicals") or {}).get("rule_inputs") or {})
            filed = fd.get("latest_quarter_filed")
            row = {
                "ticker": tk, "date": r["date"],
                "k_short": kf.get("short_horizon_pct"), "k_swing": kf.get("swing_horizon_pct"),
                "k_10d": kf.get("predicted_move_pct"), "k_unc": kf.get("avg_uncertainty_normalized"),
                "k_model": kf.get("kronos_model"),
                "tech_kr": ti.get("kronos"), "tech_ind": ti.get("ind"), "tech_mtf": ti.get("mtf"),
                "fund": SIG.get((sig.get("fundamentals") or {}).get("signal"), np.nan),
                "sent": SIG.get((sig.get("sentiment") or {}).get("signal"), np.nan),
                "tech": SIG.get((sig.get("technicals") or {}).get("signal"), np.nan),
                "sent_conf": (sig.get("sentiment") or {}).get("confidence"),
                "n_heads": len(heads),
                "n_reaction": sum(bool(REACTION.search(h.get("headline", ""))) for h in heads),
                "days_since_filing": (day - pd.Timestamp(filed)).days if filed else None,
                "bull_conf": (deb.get("bull") or {}).get("confidence"),
                "bear_conf": (deb.get("bear") or {}).get("confidence"),
                "judge": (r.get("judge_verdict") or {}).get("winner_side"),
                "action": (r.get("final_decision") or {}).get("action"),
            }
            for k, n in H.items():
                row[f"fwd_{k}"] = fwd(px, day, n)
                row[f"back_{k}"] = back(px, day, n)
            for k in ("1d", "1w", "1m"):
                row[f"pup_{k}"] = (mh.get(k) or {}).get("probability_up")
            out.append(row)
    return pd.DataFrame(out)


def rate(s: pd.Series) -> str:
    s = s.dropna()
    return f"{s.mean():.0%} (n={len(s)})" if len(s) else "n=0"


def section_kronos(df: pd.DataFrame, md: list) -> dict:
    md.append("## A. Kronos: is a bigger forecast more often right?\n")
    md.append("Kronos-base desk forecasts (5 paths). `swing` = forecast 5-day move, "
              "`short` = forecast 1-2 day move. Hit = forecast sign matches the realized move.\n")
    res = {}
    for col, real, label in (("k_swing", "fwd_1w", "5-day forecast vs realized 1w"),
                             ("k_short", "fwd_1d", "short forecast vs realized 1d"),
                             ("k_10d", "fwd_2w", "10-day forecast vs realized 2w")):
        md.append(f"\n**{label}**\n\n| tier (abs forecast) | n | hit rate | mean abs forecast | mean abs realized |\n|---|---:|---:|---:|---:|")
        d = df.dropna(subset=[col, real])
        res[col] = {}
        for lo, hi, name in TIERS:
            t = d[(d[col].abs() >= lo) & (d[col].abs() < hi)]
            hr = np.mean([hit(a, b) for a, b in zip(t[col], t[real])]) if len(t) else np.nan
            md.append(f"| {name} | {len(t)} | {hr:.0%} | {t[col].abs().mean():.1f}% | {t[real].abs().mean():.1f}% |"
                      if len(t) else f"| {name} | 0 | - | - | - |")
            res[col][name] = {"n": int(len(t)), "hit": None if np.isnan(hr) else float(hr)}
        allhr = np.mean([hit(a, b) for a, b in zip(d[col], d[real])])
        corr = d[col].corr(d[real])
        md.append(f"| **all** | {len(d)} | {allhr:.0%} | {d[col].abs().mean():.1f}% | {d[real].abs().mean():.1f}% |")
        md.append(f"\ncorrelation(forecast, realized) = {corr:+.2f}; "
                  f"forecast/realized size ratio = {d[col].abs().mean() / max(d[real].abs().mean(), 1e-9):.1f}x")
        res[col]["all"] = {"n": int(len(d)), "hit": float(allhr), "corr": float(corr)}
    sat = df["tech_kr"].dropna()
    md.append(f"\nTechnicals rules: Kronos input saturated at +-1 on **{(sat.abs() >= 0.999).mean():.0%}** "
              f"of decisions (n={len(sat)}); the score caps at a 2% forecast, so a 2% and a 30% forecast weigh the same.")
    res["tech_kr_saturated"] = float((sat.abs() >= 0.999).mean())
    return res


def section_grid(md: list) -> dict:
    files = sorted(glob.glob(str(REPO / "logs/kronos_grid/RKLB/*_c256_*.json")))
    if not files:
        return {}
    px = load_prices("RKLB")["Close"].dropna()
    recs = []
    for p in files:
        g = json.load(open(p, encoding="utf-8"))
        day = pd.Timestamp(g["as_of"])
        last = g["last_close"]
        ci = g["fields"].index("close")
        for h, name in ((5, "1w"), (21, "1m")):
            ends = [path[h - 1][ci] for path in g["paths"] if len(path) >= h]
            if not ends:
                continue
            med = (np.median(ends) / last - 1) * 100
            pu = np.mean([e > last for e in ends])
            recs.append({"day": day, "h": name, "med": med, "p_up": pu, "real": fwd(px, day, h)})
    g = pd.DataFrame(recs).dropna()
    md.append("\n### A2. Kronos-small grid on RKLB (30 paths, context 256, daily as-of dates)\n")
    md.append("Larger n but overlapping windows (daily dates), so the n overstates independence.\n")
    out = {}
    for name in ("1w", "1m"):
        d = g[g.h == name]
        md.append(f"\n**{name}** (n={len(d)}, {d.day.min():%Y-%m-%d} to {d.day.max():%Y-%m-%d})\n\n"
                  "| tier (abs median forecast) | n | hit rate |\n|---|---:|---:|")
        out[name] = {}
        for lo, hi, tname in TIERS:
            t = d[(d.med.abs() >= lo) & (d.med.abs() < hi)]
            hr = np.mean([hit(a, b) for a, b in zip(t.med, t.real)]) if len(t) else np.nan
            md.append(f"| {tname} | {len(t)} | {hr:.0%} |" if len(t) else f"| {tname} | 0 | - |")
            out[name][tname] = {"n": int(len(t)), "hit": None if np.isnan(hr) else float(hr)}
        conf = d[(d.p_up >= 0.7) | (d.p_up <= 0.3)]
        hr = np.mean([hit(a - 0.5, b) for a, b in zip(conf.p_up, conf.real)]) if len(conf) else np.nan
        md.append(f"| paths agree >=70% one way | {len(conf)} | {hr:.0%} |")
        out[name]["paths_agree70"] = {"n": int(len(conf)), "hit": None if np.isnan(hr) else float(hr)}
        md.append(f"\nbase rate up = {(d.real > 0).mean():.0%}; corr(median forecast, realized) = {d.med.corr(d.real):+.2f}")
    return out


def section_news(df: pd.DataFrame, md: list) -> dict:
    md.append("\n## B. News: does sentiment follow the past move or call the next one?\n")
    d = df[df.sent != 0].dropna(subset=["sent"])
    res = {"n_directional": int(len(d)), "n_total": int(df.sent.notna().sum())}
    md.append(f"Sentiment gave a direction on {len(d)} of {res['n_total']} decisions "
              f"(the rest neutral).\n\n| sentiment direction matches... | agreement |\n|---|---:|")
    for k in ("1w", "1d"):
        a = rate(pd.Series([hit(s, b) for s, b in zip(d.sent, d[f"back_{k}"])]))
        b = rate(pd.Series([hit(s, f) for s, f in zip(d.sent, d[f"fwd_{k}"])]))
        md.append(f"| the PAST {k} move (already happened) | {a} |")
        md.append(f"| the NEXT {k} move (what we trade) | {b} |")
        res[f"past_{k}"] = a
        res[f"next_{k}"] = b
    tot, rx = int(df.n_heads.sum()), int(df.n_reaction.sum())
    md.append(f"\nHeadlines shown to the analyst: {tot}; price-reaction headlines "
              f"(\"shares jump\", \"why X stock is down\", a % figure): {rx} ({rx / max(tot, 1):.0%}).")
    md.append(f"\nSignal mix: bullish {(df.sent == 1).sum()}, neutral {(df.sent == 0).sum()}, bearish {(df.sent == -1).sum()}.")
    res.update({"headlines": tot, "reaction_headlines": rx})
    return res


def section_fund(df: pd.DataFrame, md: list) -> dict:
    md.append("\n## C. Fundamentals: was a report even released inside the horizon?\n")
    d = df.dropna(subset=["days_since_filing"])
    md.append("| horizon (look-back) | decisions with a 10-Q/10-K filed inside it |\n|---|---:|")
    res = {}
    for name, cal in (("1d (1 day)", 1), ("1w (7 days)", 7), ("1m (31 days)", 31), ("3m (92 days)", 92)):
        share = (d.days_since_filing <= cal).mean()
        md.append(f"| {name} | {share:.0%} ({int((d.days_since_filing <= cal).sum())}/{len(d)}) |")
        res[name] = float(share)
    md.append(f"\nMedian days since the last filing: {d.days_since_filing.median():.0f}.")
    md.append("\n| ticker | bullish | neutral | bearish |\n|---|---:|---:|---:|")
    for tk, t in df.groupby("ticker"):
        md.append(f"| {tk} | {(t.fund == 1).sum()} | {(t.fund == 0).sum()} | {(t.fund == -1).sum()} |")
    fd = df[df.fund != 0].dropna(subset=["fund"])
    md.append(f"\nDirectional fundamentals calls vs next 1m move: "
              f"{rate(pd.Series([hit(s, f) for s, f in zip(fd.fund, fd.fwd_1m)]))}")
    return res


def section_debate(df: pd.DataFrame, md: list) -> dict:
    md.append("\n## D. Debate and judge: does the bear win because of the evidence?\n")
    d = df.dropna(subset=["bull_conf", "bear_conf"]).copy()
    d["net_analyst"] = d[["fund", "sent", "tech"]].sum(axis=1)
    d["gap"] = d.bull_conf - d.bear_conf
    md.append("| analysts' net direction (fund+sent+tech) | n | mean bull conf | mean bear conf | bear > bull |\n|---|---:|---:|---:|---:|")
    res = {}
    for name, mask in (("net bullish (>0)", d.net_analyst > 0), ("balanced (0)", d.net_analyst == 0),
                       ("net bearish (<0)", d.net_analyst < 0)):
        t = d[mask]
        if len(t):
            md.append(f"| {name} | {len(t)} | {t.bull_conf.mean():.2f} | {t.bear_conf.mean():.2f} | "
                      f"{(t.bear_conf > t.bull_conf).mean():.0%} |")
            res[name] = {"n": int(len(t)), "bull": float(t.bull_conf.mean()), "bear": float(t.bear_conf.mean())}
    md.append("\n| realized next week | n | mean bull conf | mean bear conf |\n|---|---:|---:|---:|")
    for name, mask in (("up", d.fwd_1w > 0), ("down", d.fwd_1w <= 0)):
        t = d[mask]
        md.append(f"| {name} | {len(t)} | {t.bull_conf.mean():.2f} | {t.bear_conf.mean():.2f} |")
    md.append(f"\ncorr(bull-bear gap, next 1w move) = {d.gap.corr(d.fwd_1w):+.2f} (n={len(d)}); "
              f"judge sides: {d.judge.value_counts().to_dict()}")
    res["gap_corr_1w"] = float(d.gap.corr(d.fwd_1w))
    return res


def section_ensemble(df: pd.DataFrame, md: list) -> dict:
    md.append("\n## F. Ensemble probability_up: calibrated or noise?\n")
    md.append("| horizon | n | hit rate (p>0.5 means up) | Brier | Brier of always 0.5 | mean p_up |\n|---|---:|---:|---:|---:|---:|")
    res = {}
    for k, real in (("1d", "fwd_1d"), ("1w", "fwd_1w"), ("1m", "fwd_1m")):
        d = df.dropna(subset=[f"pup_{k}", real])
        y = (d[real] > 0).astype(float)
        p = d[f"pup_{k}"].astype(float)
        hr = ((p > 0.5) == (y == 1)).mean()
        brier = ((p - y) ** 2).mean()
        md.append(f"| {k} | {len(d)} | {hr:.0%} | {brier:.3f} | 0.250 | {p.mean():.2f} |")
        res[k] = {"n": int(len(d)), "hit": float(hr), "brier": float(brier)}
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="reports/autopsy/brain_forensics")
    a = ap.parse_args()
    out = REPO / a.out
    out.mkdir(parents=True, exist_ok=True)
    df = rows()
    df.to_csv(out / "rows.csv", index=False)
    md = [f"# Brain forensics (zero LLM tokens)\n",
          f"Journals: {', '.join(f'{t} {int((df.ticker == t).sum())}' for t in ROOTS)} weekly decisions "
          f"(2026-06-01 onward, gpt-6-luna, Kronos-base). Preliminary: n < 30 per ticker.\n"]
    res = {"kronos": section_kronos(df, md), "kronos_grid": section_grid(md),
           "news": section_news(df, md), "fundamentals": section_fund(df, md),
           "debate": section_debate(df, md), "ensemble": section_ensemble(df, md)}
    (out / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (out / "summary.json").write_text(json.dumps(res, indent=2, default=str), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
