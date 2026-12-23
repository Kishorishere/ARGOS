"""What do the bull and the bear actually argue about?  (zero tokens)

Reads the journalled decisions of the gpt-6-luna desk (legacy arm L and Brain
v2), and reports:
  * the composition of the evidence block both debaters receive,
  * which evidence families each side cites as its strongest evidence,
  * how often the judge simply sides with the technical analyst's sign,
  * the freshness multipliers the indicator engine applied to fired signals,
  * rank correlation of every journalled input with the realised 1w / 1m move.

Output: reports/signal_census/debate_evidence_audit.{md,json}
"""
from __future__ import annotations

import glob
import json
import pickle
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "reports" / "signal_census"
ROOTS = {
    "L": ["smci_luna_head_kbase", "rklb_luna_head_kbase", "crwd_luna_head_kbase", "amzn_luna_head_kbase"],
    "B2": ["crwd_brain_v2", "amzn_brain_v2"],
}
FAMILIES = {
    "technical indicators": r"rsi|macd|bollinger|ema\d*|sma\d*|golden|death cross|adx|obv|stoch|williams|atr|"
                            r"overbought|oversold|resistance|support|composite|candle|engulf|tweezer|divergence|"
                            r"confluence|momentum|trend|breakout|volume",
    "kronos forecast": r"kronos|forecast",
    "news / sentiment": r"headline|\[n\d|news|sentiment|announce|report(ed|s)? that",
    "fundamentals": r"revenue|margin|earnings|eps|cash flow|10-q|10-k|filing|balance sheet|guidance|growth",
    "valuation (P/E etc.)": r"p/e|pe ratio|valuation|multiple|price-to-|ev/",
    "ownership / insiders": r"insider|institution|13f|shareholder|buyback|stake",
    "base rates / history": r"historically|base rate|last \d+ times|in the past \d+|analog",
    "macro / sector": r"fed\b|rates|inflation|macro|sector|nasdaq|s&p|market regime|vix",
    "earnings calendar": r"earnings (date|call|next|on)|reports (earnings|on)|ahead of earnings|upcoming earnings",
}


def last(path: str) -> dict:
    return json.loads(open(path, encoding="utf-8").read().splitlines()[-1])


def main() -> None:
    px = pickle.load(open(REPO / "data" / "cache" / "signal_panel" / "prices.pkl", "rb"))
    rows, cite = [], {a: {s: Counter() for s in ("bull", "bear")} for a in ROOTS}
    fresh = defaultdict(list)
    n_dec = Counter()
    for arm, roots in ROOTS.items():
        for root in roots:
            for p in sorted(glob.glob(str(REPO / "logs" / "decisions" / root / "*" / "*.jsonl"))):
                r = last(p)
                t, d = r["ticker"], r["date"]
                if t not in px:
                    continue
                c = px[t]["Adj Close"]
                pos = c.index.searchsorted(pd.Timestamp(d), side="right") - 1
                fwd = {k: (c.iloc[pos + k] / c.iloc[pos] - 1) * 100 if pos + k < len(c) else np.nan for k in (5, 21)}
                past5 = (c.iloc[pos] / c.iloc[pos - 5] - 1) * 100
                sig = r.get("analyst_signals") or {}
                tech = sig.get("technicals") or {}
                ri = tech.get("rule_inputs") or {}
                deb = r.get("debate") or {}
                jv = r.get("judge_verdict") or {}
                kf = r.get("kronos_forecast") or {}
                s2n = {"bullish": 1, "bearish": -1, "neutral": 0}
                fd = r.get("final_decision") or {}
                rows.append({
                    "arm": arm, "ticker": t, "date": d, "fwd5": fwd[5], "fwd21": fwd[21], "past5": past5,
                    "tech_ind": ri.get("ind"), "tech_mtf": ri.get("mtf"), "tech_score": ri.get("score"),
                    "tech_sig": s2n.get(tech.get("signal")), "sent_sig": s2n.get((sig.get("sentiment") or {}).get("signal")),
                    "fund_sig": s2n.get((sig.get("fundamentals") or {}).get("signal")),
                    "kronos_pct": kf.get("swing_horizon_pct"),
                    "bull_conf": (deb.get("bull") or {}).get("confidence"),
                    "bear_conf": (deb.get("bear") or {}).get("confidence"),
                    "judge_side": {"bull": 1, "bear": -1}.get(jv.get("winner_side"), 0),
                    "action": (fd.get("action") or fd.get("decision") or "hold").lower() if isinstance(fd, dict) else "hold",
                })
                n_dec[arm] += 1
                for side in ("bull", "bear"):
                    txt = ((deb.get(side) or {}).get("strongest_evidence") or "").lower()
                    for fam, pat in FAMILIES.items():
                        if re.search(pat, txt):
                            cite[arm][side][fam] += 1
                u = ((r.get("analyst_prompts") or {}).get("bull") or {}).get("user") or ""
                fresh[arm] += [float(x) for x in re.findall(r"fresh×([0-9.]+)", u)]
                n_fired = len(re.findall(r"(?m)^\s+- \[(bullish|bearish|neutral)\]", u))
                rows[-1]["n_fired"] = n_fired
    df = pd.DataFrame(rows)
    df["gap"] = df["bull_conf"] - df["bear_conf"]
    out = {"n": dict(n_dec), "cites": {a: {s: dict(c) for s, c in v.items()} for a, v in cite.items()}}
    lines = ["# Debate evidence audit (zero tokens)", "",
             f"Journals: legacy arm L n={n_dec['L']} (SMCI, RKLB, CRWD, AMZN), Brain v2 n={n_dec['B2']} (CRWD, AMZN). "
             "gpt-6-luna, weekly, 2026-06-01 to 2026-11-23.", "",
             "## 1. Which evidence each side names as its STRONGEST evidence", "",
             "Share of debates whose `strongest_evidence` text mentions the family (regex match; a text can hit several).", "",
             "| Evidence family | L bull | L bear | B2 bull | B2 bear | In the prompt today? |", "|---|---:|---:|---:|---:|---|"]
    present = {"technical indicators": "yes (about 45% of the evidence block)", "kronos forecast": "yes",
               "news / sentiment": "yes (headlines + analyst take)", "fundamentals": "yes in L; gated off in B2 at 1w",
               "valuation (P/E etc.)": "no", "ownership / insiders": "no", "base rates / history": "no",
               "macro / sector": "no (only a vol-regime word)", "earnings calendar": "no"}
    for fam in FAMILIES:
        cells = [f"{100 * cite[a][s][fam] / max(n_dec[a], 1):.0f}%" for a in ("L", "B2") for s in ("bull", "bear")]
        lines.append(f"| {fam} | " + " | ".join(cells) + f" | {present[fam]} |")
    # judge follows technicals?
    lines += ["", "## 2. Does the debate add anything to the technical analyst's sign?", ""]
    for arm in ROOTS:
        s = df[(df.arm == arm) & df.tech_sig.notna()]
        nz = s[s.tech_sig != 0]
        agree = float((nz.judge_side == nz.tech_sig).mean()) if len(nz) else float("nan")
        gap_agree = float((np.sign(nz.gap) == nz.tech_sig).mean()) if len(nz) else float("nan")
        mix = s.tech_sig.value_counts().to_dict()
        out[f"judge_follows_tech_{arm}"] = {"n_directional_tech": int(len(nz)), "judge_agrees": agree, "gap_sign_agrees": gap_agree}
        lines.append(f"- **{arm}**: technical analyst sign mix {mix}. When it was directional (n={len(nz)}), the judge sided "
                     f"with that sign {100 * agree:.0f}% of the time and the bull-bear confidence gap had that sign {100 * gap_agree:.0f}%.")
    # freshness
    lines += ["", "## 3. Freshness multipliers applied to fired technical signals", ""]
    for arm in ROOTS:
        c = Counter(round(x, 2) for x in fresh[arm])
        out[f"freshness_{arm}"] = {str(k): v for k, v in sorted(c.items())}
        tot = sum(c.values())
        lines.append(f"- **{arm}**: {tot} fired signals; multipliers " + ", ".join(f"x{k}: {v} ({100 * v / tot:.0f}%)" for k, v in sorted(c.items()))
                     + f". Signals at full weight (>=1.0): {sum(v for k, v in c.items() if k >= 1.0)}.")
    # rank correlations
    lines += ["", "## 4. Rank correlation of journalled inputs with the realised move (Spearman, all journals pooled per arm)", "",
              "| Input | arm | n | rho vs next 1w | p | rho vs next 1m | p | rho vs PAST 1w | p |", "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    corr = {}
    for arm in ROOTS:
        s = df[df.arm == arm]
        for col in ("tech_ind", "tech_mtf", "tech_score", "kronos_pct", "sent_sig", "fund_sig", "gap", "judge_side"):
            cells = []
            for tgt in ("fwd5", "fwd21", "past5"):
                x = s[[col, tgt]].dropna()
                if len(x) >= 10 and x[col].nunique() > 1:
                    rho, p = stats.spearmanr(x[col], x[tgt])
                    cells += [f"{rho:+.2f}", f"{p:.2f}"]
                    corr[f"{arm}:{col}:{tgt}"] = {"n": int(len(x)), "rho": float(rho), "p": float(p)}
                else:
                    cells += ["-", "-"]
            lines.append(f"| {col} | {arm} | {int(s[col].notna().sum())} | " + " | ".join(cells) + " |")
    out["spearman"] = corr
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / "debate_evidence_rows.csv", index=False)
    (OUT / "debate_evidence_audit.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (OUT / "debate_evidence_audit.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
