"""What the debaters lean on, by replay arm (zero tokens).

Applies the evidence families of debate_evidence_audit.py (a regex on each
side's `strongest_evidence`) to arms of scripts/replay_debate.py, so the
evidence card's effect reads against the audit's journals. For arms run with
DEBATE_PROMPT_SET=override it counts the cited line ids, and checks that every
journalled `support` equals base_rates.cited_support recomputed from the
journalled card, move size and prompt. The last table adds each stock's actual
move over the forecast's horizon (adjusted close): description only, never a score.

  python scripts/diagnostics/debate_arm_evidence.py C0 C3 C7
Output: reports/experiments/evidence_<arms>.md
"""
from __future__ import annotations

import importlib.util
import math
import pickle
import re
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Optional

import pandas as pd

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from argos.learn import base_rates  # noqa: E402
from debate_evidence_audit import FAMILIES  # noqa: E402

# a card line by id (E3, M1, K1...) or a measured rate in words; matched on the original case so EMA200 is no id
CARD = r"\b[EMDKVI]\d+\b|\brose \d{1,3}%|\d{1,3}% (rose|rising)|\bbase rate|\bmove-size|\bmeasured\b"


def _replay():
    spec = importlib.util.spec_from_file_location("replay_debate", REPO / "scripts" / "replay_debate.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


SESSIONS = {"1d": 1, "1w": 5, "1m": 21}


def realized(px: dict, ticker: str, date: str, sessions: int) -> Optional[float]:
    if ticker not in px:
        return None
    s = px[ticker]["Adj Close"].dropna()
    i = s.index.searchsorted(pd.Timestamp(date), side="right") - 1       # the close on (or last before) the decision date
    return None if i < 0 or i + sessions >= len(s) else 100 * (s.iloc[i + sessions] / s.iloc[i] - 1)


def named_under_band(keys: list, recs: dict) -> list[str]:
    """For an arm judged without margins: would the lines each judge pick names count under CARD_LEAN=band?
    The card is rebuilt from the panel (zero tokens); the judge never saw these margins."""
    P, S, _ = base_rates._panel()
    picks = []
    for k in keys:
        x = recs[k]
        v = ((x.get("judge") or {}).get("verdict") or {})
        if v.get("winner_side") not in ("bull", "bear"):
            continue
        rows = base_rates.card_rows(P, S, x["ticker"], x["date"], x["evidence_card"]["horizon"])
        assert [(r["condition"], r["where"]) for r in rows] == [(r["condition"], r["where"]) for r in x["evidence_card"]["rows"]]
        base = {r["where"]: r for r in rows if r["condition"] == base_rates.BASE}
        ids = set(re.findall(r"\bE\d+\b", f"{v.get('key_factor') or ''} {v.get('reasoning') or ''}"))
        picks.append(any((base_rates.band_lean(r, base[r["where"]]) or {}).get("verdict") == "counts"
                         for r in rows if r["id"] in ids and r["condition"] != base_rates.BASE))
    return [f"- judge picks naming a line that would count under CARD_LEAN=band (card rebuilt, zero tokens; "
            f"this judge saw no margins): {sum(picks)} of {len(picks)}"]


def band_summary(a: str, keys: list, recs: dict, turns: list) -> list[str]:
    """CARD_LEAN=band: which cited lines count, and whether each judge pick rests on one."""
    verdicts = Counter(s["verdict"] for _, t in turns for s in t["support"]["scored"])
    on_card = Counter()
    for k in keys:
        rows = (recs[k].get("evidence_card") or {}).get("rows") or []
        base = {r["where"]: r for r in rows if r["condition"] == base_rates.BASE}
        for r in rows:
            if r["id"].startswith("E") and r["condition"] != base_rates.BASE:
                bl = base_rates.band_lean(r, base.get(r["where"]) or {})
                on_card[("this stock" if r["where"] == k[0] else "all stocks", bl["verdict"] if bl else "too few")] += 1
    picks = []
    for k in keys:
        side = (((recs[k].get("judge") or {}).get("verdict")) or {}).get("winner_side")
        if side in ("bull", "bear"):
            t = next(t for t in recs[k]["debate_transcript"] if t["side"] == side)
            picks.append(bool(t["support"].get("counting")))
    return [f"- cited condition lines by verdict: " + (", ".join(f"{v} {n}" for v, n in sorted(verdicts.items())) or "none"),
            f"- turns with a line that counts for their own side: {sum(bool(t['support'].get('counting')) for _, t in turns)} of {len(turns)}",
            "- condition lines on the cards: " + "; ".join(
                f"{place}: " + ", ".join(f"{v} {on_card[(place, v)]}" for v in ("counts", "too small", "within noise", "too few") if on_card[(place, v)])
                for place in ("this stock", "all stocks")),
            f"- judge picked a side in {len(picks)} of {len(keys)} debates; resting on a line that counts for that side: {sum(picks)}"]


def main(arms: list[str]) -> str:
    rd = _replay()
    px = pickle.load(open(REPO / "data" / "cache" / "signal_panel" / "prices.pkl", "rb"))   # local cache from signal_panel_build.py
    recs = {a: {(x["ticker"], x["date"]): x for x in rd.load(a) if not x.get("error")} for a in arms}
    keys = sorted(set.intersection(*(set(r) for r in recs.values())))
    n = 2 * len(keys)
    L = [f"# What the debaters lean on: {', '.join(arms)} (zero tokens)", "",
         f"{len(keys)} debates present without error in every arm, paired on (ticker, date); {n} arguments per arm "
         "(bull and bear, final round). Families and patterns as in `reports/signal_census/debate_evidence_audit.md`: "
         f"the number of arguments, of {len(keys)} per side, whose `strongest_evidence` text matches; one text can match several. "
         "A card line about a technical condition still matches 'technical indicators'. The last row is not in the audit: "
         "the text names a card line by id or quotes a measured rate.", "",
         "| evidence family | " + " | ".join(f"{a} bull | {a} bear" for a in arms) + " |", "|---|" + "---:|" * (2 * len(arms))]

    def said(x: dict, side: str) -> str:
        return ((x.get("debate") or {}).get(side) or {}).get("strongest_evidence") or ""
    for fam, pat in {**FAMILIES, "cites a card line or a measured rate": CARD}.items():
        hits = [sum(bool(re.search(pat, said(recs[a][k], s) if pat is CARD else said(recs[a][k], s).lower())) for k in keys)
                for a in arms for s in ("bull", "bear")]
        L.append(f"| {fam} | " + " | ".join(str(h) for h in hits) + " |")
    L += ["", "| judge verdict | " + " | ".join(arms) + " |", "|---|" + "---:|" * len(arms)]
    sides = {a: Counter((((recs[a][k].get("judge") or {}).get("verdict") or {}).get("winner_side") or "missing") for k in keys) for a in arms}
    L += [f"| {s} | " + " | ".join(f"{sides[a][s]} of {len(keys)}" for a in arms) + " |" for s in ("bull", "bear", "tie", "missing") if any(sides[a][s] for a in arms)]
    for a in arms:
        turns = [(recs[a][k], t) for k in keys for t in recs[a][k].get("debate_transcript") or [] if "support" in t]
        if not turns:
            continue
        for x, t in turns:                                   # self-check: the journalled support is reproducible
            user = next(c["user"] for c in x["calls"] if c["round"] == t["round"] and c["side"] == t["side"])
            again = base_rates.cited_support(t.get("evidence_ids"), t["side"], x.get("evidence_card"), x.get("move_size"), user,
                                             lean=t["support"].get("lean", "rose"))
            assert again == t["support"], (a, x["ticker"], x["date"], t["side"])
        kinds = Counter(re.sub(r"\d+$", "", i) if i.startswith("E") else i for _, t in turns for i in t["support"]["valid"])
        leans = [t["support"]["mean_lean_pts"] for _, t in turns if t["support"]["mean_lean_pts"] is not None]
        L += ["", f"**{a}, cited lines** ({len(turns)} turns; every journalled `support` recomputed and equal):", "",
              f"- turns with no valid cited line: {sum(t['support']['unsupported'] for _, t in turns)} of {len(turns)}; "
              f"ids cited that are not in the prompt: {sum(len(t['support']['unknown']) for _, t in turns)}",
              "- valid ids cited, by kind: " + ", ".join(f"{k} {v}" for k, v in sorted(kinds.items())),
              f"- mean lean of the cited lines toward the citing side: "
              + (f"{sum(leans) / len(leans):+.1f} points ({len(leans)} turns with a scored line; "
                 f"{sum(v > 0 for v in leans)} lean their way, {sum(v <= 0 for v in leans)} do not)" if leans else "no scored line")]
        if any(t["support"].get("lean") == "band" for _, t in turns):
            L += band_summary(a, keys, recs[a], turns)
            continue
        lines = []                                           # every condition line on the cards: place, standard errors from base, lean, cases, cited
        for k in keys:
            x = recs[a][k]
            rows = (x.get("evidence_card") or {}).get("rows") or []
            base = {r["where"]: r["up"] for r in rows if r["condition"] == base_rates.BASE}
            cited = {i for t in x.get("debate_transcript") or [] for i in t["support"]["valid"]}
            for r in rows:
                if r["id"].startswith("E") and r["condition"] != base_rates.BASE and 0 < base[r["where"]] < 1:
                    b = base[r["where"]]
                    lines.append(("this stock" if r["where"] == x["ticker"] else "all stocks",
                                  (r["up"] - b) / math.sqrt(b * (1 - b) / r["n"]), 100 * (r["up"] - b), r["n"], r["id"] in cited))
        for place in ("this stock", "all stocks"):
            g = [v for v in lines if v[0] == place]
            if g:
                L.append(f"- card lines about {place}: {len(g)}, cited {sum(v[4] for v in g)}; two or more standard errors from the base rate: "
                         f"{sum(abs(v[1]) >= 2 for v in g)} (chance alone: {0.0455 * len(g):.1f}); median lean "
                         f"{statistics.median(abs(v[2]) for v in g):.1f} points on a median {int(statistics.median(v[3] for v in g)):,} cases")
        L.append("- standard errors from the base rate of each cited line (positive: more weeks rose than in the base): "
                 + ", ".join(f"{v[1]:+.2f}" for v in sorted((v for v in lines if v[4]), key=lambda v: -v[1])))
        L += named_under_band(keys, recs[a])
    L += ["", "| ticker | date | horizon | big-move probability (M1) | actual move over the horizon % | " + " | ".join(f"{a}: judge (bull/bear conf.)" for a in arms) + " |",
          "|---|---|---|---:|---:|" + "---|" * len(arms)]
    for k in keys:
        ms = recs[arms[0]][k].get("move_size") or {}
        mv = realized(px, *k, SESSIONS[ms["horizon"]]) if ms.get("horizon") in SESSIONS else None
        cells = []
        for a in arms:
            x = recs[a][k]
            v = ((x.get("judge") or {}).get("verdict") or {})
            c = {t["side"]: t["confidence"] for t in x.get("debate_transcript") or [] if t["round"] == x["rounds"]}
            cells.append(f"{v.get('winner_side') or v.get('winner') or '-'} ({c.get('bull', '-')}/{c.get('bear', '-')})")
        L.append(f"| {k[0]} | {k[1]} | {ms.get('horizon', '-')} | {ms.get('p_big', float('nan')):.2f} | {'-' if mv is None else f'{mv:+.1f}'} | " + " | ".join(cells) + " |")
    L += ["", "Big-move probability: the walk-forward chance of a move beyond the critical band of the horizon (5% at one week, "
          "10% at one month), as journalled in the replay. The actual move is shown so a reader can see the weeks; "
          f"{len(keys)} debates cannot measure accuracy."]
    md = "\n".join(L) + "\n"
    (REPO / "reports" / "experiments" / f"evidence_{'_'.join(arms)}.md").write_text(md, encoding="utf-8")
    return md


if __name__ == "__main__":
    print(main(sys.argv[1:] or ["C0", "C3", "C7"]))
