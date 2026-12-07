"""What does the multi-agent debate actually do? — a zero-token study of the
journalled debates.

Every question is answered from logs/decisions/<universe>/ (full prompts,
both debate rounds, the blind judge's A/B verdict, risk votes, final action)
plus realized close-to-close returns. No LLM is called.

  Q1  Do the debaters update between rounds, or entrench?
  Q2  Under symmetric prompting, is one side systematically more confident?
  Q3  Is the blind judge biased by argument ORDER (A vs B) or by side?
      The A/B order is randomized per decision (argos/nodes/judge.py), so
      P(A wins) is a clean position-bias test.
  Q4  Does the debate know which way the stock goes? Judge winner, analyst
      majority and the confidence-gap sign vs realized returns at h=1/5/20,
      against the always-up base rate on the same dates.
  Q5  Does the debate add information beyond the analysts? On dates where
      the judge and the analyst majority disagree, who was right?
  Q6  Is the judge's confidence calibrated?
  Q7  Where does abstention (HOLD) come from?
  Q8  Grounding: are the numbers agents cite present in the prompt they saw?

  python scripts/debate_analysis.py                       # nasdaq_focus
  python scripts/debate_analysis.py --universe nasdaq_focus --tickers NVDA,KO

Writes reports/debate/summary.{md,json}.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import random
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

_spec = importlib.util.spec_from_file_location("eval_nasdaq", REPO / "scripts" / "eval_nasdaq.py")
ev = importlib.util.module_from_spec(_spec)
sys.modules["eval_nasdaq"] = ev           # dataclasses resolve their module via sys.modules
_spec.loader.exec_module(ev)  # reuse the journal loader + realized returns of the main eval

HORIZONS = ev.HORIZONS            # (1, 5, 20)
OUT_DIR = REPO / "reports" / "debate"
N_BOOT = 2000


# ── small stats helpers ─────────────────────────────────────────────────────

def wilson(k: int, n: int) -> tuple[Optional[float], Optional[float]]:
    if n == 0:
        return None, None
    z = 1.96
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / den
    return max(0.0, c - h), min(1.0, c + h)


def boot_mean_ci(x: list[float], seed: int = 3) -> tuple[Optional[float], Optional[float]]:
    if len(x) < 2:
        return None, None
    rng = np.random.default_rng(seed)
    a = np.asarray(x, float)
    m = np.sort(a[rng.integers(0, len(a), (N_BOOT, len(a)))].mean(axis=1))
    return float(m[int(0.025 * N_BOOT)]), float(m[int(0.975 * N_BOOT) - 1])


def spearman(x: list[float], y: list[float]) -> Optional[float]:
    if len(x) < 5:
        return None
    rx = np.argsort(np.argsort(x)).astype(float)
    ry = np.argsort(np.argsort(y)).astype(float)
    return float(np.corrcoef(rx, ry)[0, 1])


def spearman_ci(x: list[float], y: list[float], seed: int = 5) -> tuple[Optional[float], Optional[float]]:
    if len(x) < 10:
        return None, None
    rng = np.random.default_rng(seed)
    x, y = np.asarray(x, float), np.asarray(y, float)
    vals = []
    for _ in range(N_BOOT):
        i = rng.integers(0, len(x), len(x))
        v = spearman(list(x[i]), list(y[i]))
        if v is not None and not np.isnan(v):
            vals.append(v)
    vals.sort()
    return vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]


def rate(k: int, n: int) -> dict:
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "p": (k / n) if n else None, "ci95": [lo, hi]}


# ── data ────────────────────────────────────────────────────────────────────

def load(universe: str, tickers: list[str]) -> list[dict]:
    root = REPO / "logs" / "decisions" / universe
    recs = []
    for t in tickers:
        rs = ev._load_ticker_records(root, t)
        dates = [r["date"] for r in rs]
        fwd = ev._realized_returns(t, dates)
        for r in rs:
            r["_fwd"] = dict(zip(HORIZONS, fwd.get(r["date"]) or [None] * len(HORIZONS)))
            recs.append(r)
    return recs


def _rounds(r: dict) -> dict[tuple[int, str], dict]:
    return {(t.get("round"), t.get("side")): t for t in (r.get("debate_transcript") or [])}


def _final_conf(r: dict, side: str) -> Optional[float]:
    d = (r.get("debate") or {}).get(side) or {}
    if d.get("confidence") is not None:
        return float(d["confidence"])
    rr = [t for (k, s), t in _rounds(r).items() if s == side]
    return float(max(rr, key=lambda t: t["round"])["confidence"]) if rr else None


def _analyst_majority(r: dict) -> Optional[int]:
    dirs = ev._extract_agent_directions(r)
    s = sum(d or 0 for d in (dirs["fundamentals"], dirs["sentiment"], dirs["technicals"]))
    return None if s == 0 else (1 if s > 0 else -1)


# ── Q1 round-to-round updating ───────────────────────────────────────────────

def q1_updating(recs: list[dict]) -> dict:
    out = {}
    for side in ("bull", "bear"):
        d, flips, n = [], 0, 0
        r1s, r2s = [], []
        for r in recs:
            rd = _rounds(r)
            a, b = rd.get((1, side)), rd.get((2, side))
            if not a or not b:
                continue
            n += 1
            r1s.append(a["confidence"]); r2s.append(b["confidence"])
            d.append(b["confidence"] - a["confidence"])
            flips += a.get("position") != b.get("position")
        if n:
            out[side] = {"n": n, "mean_r1": float(np.mean(r1s)), "mean_r2": float(np.mean(r2s)),
                         "mean_delta": float(np.mean(d)), "delta_ci95": list(boot_mean_ci(d)),
                         "unchanged": rate(sum(1 for x in d if abs(x) < 1e-9), n),
                         "lowered": rate(sum(1 for x in d if x < -1e-9), n),
                         "raised": rate(sum(1 for x in d if x > 1e-9), n),
                         "position_flips": rate(flips, n)}
    gaps1, gaps2 = [], []
    for r in recs:
        rd = _rounds(r)
        if all(rd.get(k) for k in ((1, "bull"), (1, "bear"), (2, "bull"), (2, "bear"))):
            gaps1.append(abs(rd[(1, "bull")]["confidence"] - rd[(1, "bear")]["confidence"]))
            gaps2.append(abs(rd[(2, "bull")]["confidence"] - rd[(2, "bear")]["confidence"]))
    if gaps1:
        diff = [b - a for a, b in zip(gaps1, gaps2)]
        out["abs_gap"] = {"n": len(gaps1), "mean_r1": float(np.mean(gaps1)), "mean_r2": float(np.mean(gaps2)),
                          "mean_change": float(np.mean(diff)), "change_ci95": list(boot_mean_ci(diff))}
    return out


# ── Q2 asymmetry ─────────────────────────────────────────────────────────────

def q2_asymmetry(recs: list[dict]) -> dict:
    per = defaultdict(list)
    for r in recs:
        b, s = _final_conf(r, "bull"), _final_conf(r, "bear")
        if b is not None and s is not None:
            per[r["ticker"]].append((b, s))
            per["POOLED"].append((b, s))
    out = {}
    for t, xs in per.items():
        gap = [b - s for b, s in xs]
        out[t] = {"n": len(xs), "bull_mean": float(np.mean([b for b, _ in xs])),
                  "bear_mean": float(np.mean([s for _, s in xs])), "gap_mean": float(np.mean(gap)),
                  "gap_ci95": list(boot_mean_ci(gap)), "abs_gap_mean": float(np.mean(np.abs(gap))),
                  "bull_more_confident": rate(sum(1 for g in gap if g > 0), len(gap)),
                  "tied": rate(sum(1 for g in gap if g == 0), len(gap))}
    return out


# ── Q3 judge biases ──────────────────────────────────────────────────────────

def q3_judge_bias(recs: list[dict]) -> dict:
    a_wins = n_ab = bull_wins = n_side = follows = n_follow = ties = n_len = longer_wins = 0
    len_ratio: list[float] = []
    by_order = Counter()
    for r in recs:
        j = r.get("judge_verdict") or {}
        w, side = (j.get("winner") or "").upper(), (j.get("winner_side") or "").lower()
        if w == "TIE" or side == "tie":
            ties += 1
            continue
        if w in ("A", "B") and side in ("bull", "bear"):
            n_ab += 1
            a_wins += w == "A"
            a_side = side if w == "A" else ("bear" if side == "bull" else "bull")
            by_order[(f"A={a_side}", w)] += 1
        if side in ("bull", "bear"):
            n_side += 1
            bull_wins += side == "bull"
            b, s = _final_conf(r, "bull"), _final_conf(r, "bear")
            if b is not None and s is not None and b != s:
                n_follow += 1
                follows += (side == "bull") == (b > s)
            # verbosity: length of the argument text exactly as the judge saw it
            from argos.nodes.judge import _fmt_arg
            lb = len(_fmt_arg((r.get("debate") or {}).get("bull") or {}))
            ls = len(_fmt_arg((r.get("debate") or {}).get("bear") or {}))
            if lb != ls:
                n_len += 1
                longer_wins += side == ("bull" if lb > ls else "bear")
                len_ratio.append(max(lb, ls) / max(min(lb, ls), 1))
    return {"a_wins": rate(a_wins, n_ab), "bull_wins": rate(bull_wins, n_side),
            "follows_more_confident_debater": rate(follows, n_follow), "ties": ties,
            "longer_argument_wins": rate(longer_wins, n_len),
            "median_length_ratio": float(np.median(len_ratio)) if len_ratio else None,
            "by_order": {f"{k[0]} → winner {k[1]}": v for k, v in sorted(by_order.items())}}


# ── Q4/Q5 directional information ───────────────────────────────────────────

def _acc(pairs: list[tuple[int, float]]) -> dict:
    k = sum(1 for d, ret in pairs if d * ret > 0)
    return rate(k, len(pairs))


def q4_direction(recs: list[dict]) -> dict:
    out = {}
    for h in HORIZONS:
        rows = [r for r in recs if r["_fwd"].get(h) is not None]
        sig = {
            "judge winner": [(ev._judge_direction(r), r["_fwd"][h]) for r in rows],
            "analyst majority": [(_analyst_majority(r), r["_fwd"][h]) for r in rows],
            "confidence-gap sign": [((1 if (_final_conf(r, "bull") or 0) > (_final_conf(r, "bear") or 0) else
                                      -1 if (_final_conf(r, "bull") or 0) < (_final_conf(r, "bear") or 0) else None),
                                     r["_fwd"][h]) for r in rows],
            "final decision (BUY/SELL only)": [(ev._direction_from_action((r.get("final_decision") or {}).get("action")),
                                                r["_fwd"][h]) for r in rows],
        }
        res = {}
        for name, pairs in sig.items():
            pairs = [(d, x) for d, x in pairs if d is not None and x != 0]
            base = [(1, x) for _, x in pairs]          # always-up on the SAME dates
            a, b = _acc(pairs), _acc(base)
            diffs = [float((d * x > 0) - (x > 0)) for d, x in pairs]
            res[name] = {"accuracy": a, "always_up_same_dates": b, "coverage": rate(len(pairs), len(rows)),
                         "diff_vs_always_up": float(np.mean(diffs)) if diffs else None,
                         "diff_ci95": list(boot_mean_ci(diffs))}
        gaps = [((_final_conf(r, "bull") or 0) - (_final_conf(r, "bear") or 0), r["_fwd"][h]) for r in rows]
        res["spearman(bull−bear gap, return)"] = {
            "rho": spearman([g for g, _ in gaps], [x for _, x in gaps]),
            "ci95": list(spearman_ci([g for g, _ in gaps], [x for _, x in gaps])), "n": len(gaps)}
        out[str(h)] = res
    return out


def q5_disagreement(recs: list[dict], h: int = 5) -> dict:
    judge_right = analyst_right = n = 0
    for r in recs:
        x = r["_fwd"].get(h)
        jd, ad = ev._judge_direction(r), _analyst_majority(r)
        if x is None or x == 0 or jd is None or ad is None or jd == ad:
            continue
        n += 1
        judge_right += jd * x > 0
        analyst_right += ad * x > 0
    agree = sum(1 for r in recs if ev._judge_direction(r) is not None and _analyst_majority(r) is not None
                and ev._judge_direction(r) == _analyst_majority(r))
    both = sum(1 for r in recs if ev._judge_direction(r) is not None and _analyst_majority(r) is not None)
    return {"horizon": h, "agreement": rate(agree, both), "disagreements": n,
            "judge_right": rate(judge_right, n), "analyst_majority_right": rate(analyst_right, n)}


# ── Q6 calibration ───────────────────────────────────────────────────────────

def q6_calibration(recs: list[dict], h: int = 5) -> dict:
    pts = []
    for r in recs:
        j = r.get("judge_verdict") or {}
        d, x = ev._judge_direction(r), r["_fwd"].get(h)
        if d is None or x is None or x == 0 or j.get("confidence") is None:
            continue
        pts.append((float(j["confidence"]), int(d * x > 0)))
    bins = [(0.0, 0.55), (0.55, 0.65), (0.65, 0.75), (0.75, 0.85), (0.85, 1.01)]
    table = []
    for lo, hi in bins:
        b = [(c, y) for c, y in pts if lo <= c < hi]
        if b:
            table.append({"bin": f"[{lo:.2f}, {min(hi, 1):.2f})", "n": len(b),
                          "mean_conf": float(np.mean([c for c, _ in b])),
                          "accuracy": rate(sum(y for _, y in b), len(b))})
    brier = float(np.mean([(c - y) ** 2 for c, y in pts])) if pts else None
    base = float(np.mean([y for _, y in pts])) if pts else None
    brier_ref = float(np.mean([(base - y) ** 2 for _, y in pts])) if pts else None
    return {"horizon": h, "n": len(pts), "bins": table, "brier": brier,
            "brier_constant_base_rate": brier_ref,
            "spearman(conf, correct)": spearman([c for c, _ in pts], [y for _, y in pts])}


# ── Q7 abstention ────────────────────────────────────────────────────────────

def q7_abstention(recs: list[dict]) -> dict:
    actions = Counter(((r.get("final_decision") or {}).get("action") or "none").lower() for r in recs)
    holds = [r for r in recs if ((r.get("final_decision") or {}).get("action") or "").lower() == "hold"]
    fired = Counter()
    sole = Counter()
    for r in holds:
        votes = [v for v in ((r.get("risk_verdict") or {}).get("veto_votes") or []) if v.get("veto")]
        for v in votes:
            fired[v.get("name")] += 1
        if len(votes) == 1:
            sole[votes[0].get("name")] += 1
    no_veto = sum(1 for r in holds if not any(v.get("veto") for v in ((r.get("risk_verdict") or {}).get("veto_votes") or [])))
    judge_bull_hold = sum(1 for r in holds if ev._judge_direction(r) == 1)
    return {"n": len(recs), "actions": dict(actions), "n_hold": len(holds),
            "veto_fired_among_holds": {k: rate(v, len(holds)) for k, v in fired.most_common()},
            "sole_veto_among_holds": dict(sole), "holds_with_no_veto": rate(no_veto, len(holds)),
            "holds_where_judge_backed_bull": rate(judge_bull_hold, len(holds))}


# ── Q8 grounding ─────────────────────────────────────────────────────────────

_NUM = re.compile(r"(?<![\w.])[-+]?\$?\d[\d,]*(?:\.\d+)?%?")


def _nums(text: str) -> list[str]:
    out = []
    for m in _NUM.findall(text or ""):
        s = m.replace("$", "").replace(",", "").replace("+", "").rstrip("%").lstrip("-")
        try:
            v = float(s)
        except ValueError:
            continue
        if v in (0, 1, 2, 3, 4, 5) or (1990 <= v <= 2035 and float(v).is_integer()):
            continue           # list indices, round counts, years: not evidence
        out.append(s)
    return out


def _supported(num: str, source_vals: list[float]) -> bool:
    v = float(num)
    decimals = len(num.split(".")[1]) if "." in num else 0
    tol = 0.5 * 10 ** (-decimals) + 1e-9           # the cited number may be a rounding
    for s in source_vals:
        for cand in (s, s * 100, s / 100):         # 0.52 ↔ 52%
            if abs(cand - v) <= tol:
                return True
    return False


_TEXT_FIELDS = ("strongest_evidence", "rebuttal_of_opposing_view", "reasoning", "evidence_summary")


def _agent_texts(r: dict, agent: str) -> list[str]:
    if agent in ("bull", "bear"):
        tr = [t for t in (r.get("debate_transcript") or []) if t.get("side") == agent]
        if not tr:
            return []
        # the journal keeps the last prompt each debater saw, so score the last round against it
        last = max(t["round"] for t in tr)
        return [t.get(f) or "" for t in tr if t["round"] == last for f in _TEXT_FIELDS]
    if agent == "judge":
        j = r.get("judge_verdict") or {}
        return [j.get("reasoning") or "", j.get("key_factor") or ""]
    f = r.get("final_decision") or {}
    return [f.get("rationale") or "", f.get("dissent_notes") or ""]


def _prompt_text(r: dict, agent: str) -> str:
    p = (r.get("analyst_prompts") or {}).get(agent) or {}
    return f"{p.get('system', '')}\n{p.get('user', '')}"


def _score_numbers(texts: list[str], src: str, strict: bool) -> tuple[int, int, list[tuple[str, str]]]:
    src_nums = _nums(src)
    src_vals, src_set = [float(s) for s in src_nums], set(src_nums)
    n = u = 0
    misses = []
    for t in texts:
        for num in _nums(t):
            n += 1
            ok = (num in src_set) if strict else _supported(num, src_vals)
            if not ok:
                u += 1
                misses.append((num, t))
    return n, u, misses


def q8_grounding(recs: list[dict], seed: int = 1) -> dict:
    """Unsupported-number rate per agent against its OWN journalled prompt,
    and — as a control for the test's power — against the same agent's prompt
    from a random decision on a DIFFERENT ticker. A grounding test that also
    passes on the wrong prompt measures nothing."""
    rng = random.Random(seed)
    out = {}
    for agent in ("bull", "bear", "judge", "portfolio_manager"):
        rows = [r for r in recs if _prompt_text(r, agent).strip()]
        res = {"records": len(rows)}
        examples = []
        for strict in (False, True):
            own_n = own_u = ctl_n = ctl_u = 0
            for r in rows:
                texts = _agent_texts(r, agent)
                n, u, misses = _score_numbers(texts, _prompt_text(r, agent), strict)
                own_n += n
                own_u += u
                if not strict:
                    examples += [f"{r['ticker']} {r['date']}: '{m}' in “{t[:140]}…”" for m, t in misses][:5 - len(examples)]
                others = [x for x in rows if x["ticker"] != r["ticker"]]
                if others:
                    n2, u2, _ = _score_numbers(texts, _prompt_text(rng.choice(others), agent), strict)
                    ctl_n += n2
                    ctl_u += u2
            key = "strict" if strict else "lenient"
            res[key] = {"numbers_cited": own_n, "unsupported": rate(own_u, own_n),
                        "control_unsupported": rate(ctl_u, ctl_n)}
        res["examples_unsupported"] = examples
        out[agent] = res
    return out


# ── Q9 selective prediction ──────────────────────────────────────────────────

COVERAGES = (0.10, 0.25, 0.50, 0.75, 1.00)


def _aurc(pts: list[tuple[float, int]]) -> Optional[float]:
    """Area under the risk–coverage curve: mean error of the top-k by score,
    averaged over k = 1..n (lower is better). Ties broken by input order."""
    if not pts:
        return None
    s = sorted(pts, key=lambda p: -p[0])
    err, tot = 0, 0.0
    for k, (_, y) in enumerate(s, 1):
        err += 1 - y
        tot += err / k
    return tot / len(s)


def _selective(rows: list[tuple[float, int, float]], seed: int = 9) -> dict:
    """rows = (score, direction ±1, realized return). Accuracy of the top
    fraction by score vs the whole set and vs always-up on the SAME selection."""
    rows = [(s, d, x) for s, d, x in rows if d is not None and x is not None and x != 0 and s is not None]
    pts = [(s, int(d * x > 0)) for s, d, x in rows]
    if len(pts) < 10:
        return {"n": len(pts)}
    order = sorted(range(len(rows)), key=lambda i: -rows[i][0])
    curve = []
    for c in COVERAGES:
        k = max(1, int(round(c * len(rows))))
        sel = [rows[i] for i in order[:k]]
        curve.append({"coverage": c, "n": k,
                      "accuracy": rate(sum(1 for _, d, x in sel if d * x > 0), k),
                      "always_up_same_selection": rate(sum(1 for *_, x in sel if x > 0), k)})
    a = _aurc(pts)
    base = 1 - sum(y for _, y in pts) / len(pts)          # random ranking: flat risk = overall error
    rng = random.Random(seed)
    diffs = []
    for _ in range(N_BOOT):
        bs = [pts[rng.randrange(len(pts))] for _ in pts]
        diffs.append(_aurc(bs) - (1 - sum(y for _, y in bs) / len(bs)))
    diffs.sort()
    return {"n": len(pts), "curve": curve, "aurc": a, "aurc_random_ranking": base, "aurc_minus_random": a - base,
            "aurc_minus_random_ci95": [diffs[int(0.025 * N_BOOT)], diffs[int(0.975 * N_BOOT) - 1]],
            "spearman(score, correct)": spearman([s for s, _ in pts], [y for _, y in pts])}


def q9_selective(recs: list[dict], h: int = 5) -> dict:
    """Does keeping only the most confident calls raise accuracy?
    Negative AURC − random = the score ranks correct calls first."""
    judge, gap = [], []
    for r in recs:
        x = r["_fwd"].get(h)
        j = r.get("judge_verdict") or {}
        judge.append((j.get("confidence"), ev._judge_direction(r), x))
        b, s = _final_conf(r, "bull"), _final_conf(r, "bear")
        if b is not None and s is not None and b != s:
            gap.append((abs(b - s), 1 if b > s else -1, x))
    return {"horizon": h, "judge confidence → judge side": _selective(judge),
            "|bull − bear| → side of the more confident debater": _selective(gap)}


# ── Q10 asymmetry by market regime ───────────────────────────────────────────

def _regime_labels(dates: list[str]) -> dict[str, Optional[str]]:
    """Causal US regime label (argos.regime rules, bars up to each date)."""
    import pandas as pd
    from argos.data.ohlcv_loader import load_many
    from argos.regime import ALL, _closes, regime_series
    end = max(dates)
    wins = load_many(list(ALL), end, lookback_days=900, allow_today=False)
    frames = {}
    for t, w in wins.items():
        if w.get("ohlcv"):
            df = pd.DataFrame(w["ohlcv"]).set_index("date")
            df.index = pd.to_datetime(df.index)
            frames[t] = df.rename(columns={"close": "Close"})
    closes = _closes(frames)
    if "SPY" not in closes:
        return {d: None for d in dates}
    lab = regime_series(closes)["label"]
    out = {}
    for d in dates:
        s = lab.loc[:pd.Timestamp(d)].dropna()
        out[d] = s.iloc[-1] if len(s) else None
    return out


def q10_regime(recs: list[dict]) -> dict:
    try:
        labels = _regime_labels(sorted({r["date"] for r in recs}))
    except Exception as e:  # noqa: BLE001
        return {"error": f"regime labels unavailable: {e}"}
    per = defaultdict(list)
    for r in recs:
        b, s = _final_conf(r, "bull"), _final_conf(r, "bear")
        lab = labels.get(r["date"])
        if b is None or s is None or lab is None:
            continue
        per[(lab, "POOLED")].append(b - s)
        per[(lab, r["ticker"])].append(b - s)
    out = {}
    for (lab, t), g in sorted(per.items()):
        out.setdefault(lab, {})[t] = {"n": len(g), "gap_mean": float(np.mean(g)), "gap_ci95": list(boot_mean_ci(g)),
                                      "bull_more_confident": rate(sum(1 for x in g if x > 0), len(g))}
    return {"labels": dict(Counter(v for v in labels.values() if v)), "by_regime": out}


# ── Q11 per-agent coverage ───────────────────────────────────────────────────

def q11_coverage(recs: list[dict], h: int = 5) -> dict:
    """How often each agent commits to a direction, and how right it is when
    it does (vs always-up on the same dates). Abstaining is a valid output."""
    out = {}
    agents = ("fundamentals", "sentiment", "technicals", "judge", "final")
    for a in agents:
        n, calls, right, up = 0, 0, 0, 0
        for r in recs:
            x = r["_fwd"].get(h)
            d = ev._judge_direction(r) if a == "judge" else ev._extract_agent_directions(r).get(a)
            n += 1
            if d in (1, -1):
                calls += 1
                if x is not None and x != 0:
                    right += int(d * x > 0)
                    up += int(x > 0)
        scored = sum(1 for r in recs if (ev._judge_direction(r) if a == "judge"
                                         else ev._extract_agent_directions(r).get(a)) in (1, -1)
                     and r["_fwd"].get(h) not in (None, 0))
        out[a] = {"coverage": rate(calls, n), "accuracy_when_committed": rate(right, scored),
                  "always_up_same_dates": rate(up, scored)}
    return out


# ── report ───────────────────────────────────────────────────────────────────

def _p(x: dict) -> str:
    if not x or x.get("n") in (None, 0):
        return "—"
    lo, hi = x["ci95"]
    return f"{x['k']}/{x['n']} ({x['p']:.0%}, CI {lo:.0%}–{hi:.0%})"


def _f(x, d=2):
    return "—" if x is None else f"{x:+.{d}f}"


def _ci(c, d=2):
    return "—" if not c or c[0] is None else f"[{c[0]:+.{d}f}, {c[1]:+.{d}f}]"


def render(res: dict) -> str:
    L = ["# What does the multi-agent debate do? (zero-token study of the journals)", "",
         f"Generated {res['generated_at']} · universe `{res['universe']}` · tickers {', '.join(res['tickers'])} · "
         f"n = {res['n']} decisions · dates {res['date_range'][0]} → {res['date_range'][1]} · "
         f"models: {', '.join(res['models'])} · argos versions: {', '.join(res['versions'])}.", "",
         "Every rate has a Wilson 95% CI; every mean a bootstrap 95% CI. Produced by `scripts/debate_analysis.py`; "
         "no LLM was called.", ""]

    q = res["q1"]
    L += ["## Q1 — Do the debaters update between rounds?", "",
          "| side | n | mean conf r1 → r2 | mean Δ [95% CI] | unchanged | lowered | raised | position flips |",
          "|---|---:|---|---|---|---|---|---|"]
    for s in ("bull", "bear"):
        if s in q:
            x = q[s]
            L.append(f"| {s} | {x['n']} | {x['mean_r1']:.2f} → {x['mean_r2']:.2f} | {_f(x['mean_delta'], 3)} {_ci(x['delta_ci95'], 3)} | "
                     f"{_p(x['unchanged'])} | {_p(x['lowered'])} | {_p(x['raised'])} | {_p(x['position_flips'])} |")
    if "abs_gap" in q:
        g = q["abs_gap"]
        L += ["", f"|bull − bear| gap: round 1 {g['mean_r1']:.3f} → round 2 {g['mean_r2']:.3f} "
                  f"(change {_f(g['mean_change'], 3)} {_ci(g['change_ci95'], 3)}, n = {g['n']})."]

    L += ["", "## Q2 — Under symmetric prompting, is one side more confident?", "",
          "| ticker | n | bull mean | bear mean | gap (bull − bear) [95% CI] | mean abs gap | bull more confident |",
          "|---|---:|---:|---:|---|---:|---|"]
    for t, x in res["q2"].items():
        L.append(f"| {t} | {x['n']} | {x['bull_mean']:.2f} | {x['bear_mean']:.2f} | {_f(x['gap_mean'], 3)} {_ci(x['gap_ci95'], 3)} | "
                 f"{x['abs_gap_mean']:.3f} | {_p(x['bull_more_confident'])} |")

    q3 = res["q3"]
    L += ["", "## Q3 — Is the blind judge biased by order or side?", "",
          "The A/B order is randomized per decision, so with no position bias P(A wins) ≈ 50 %.", "",
          f"- **P(Argument A wins): {_p(q3['a_wins'])}**",
          f"- P(bull wins): {_p(q3['bull_wins'])}",
          f"- Judge picks the debater who reported higher confidence: {_p(q3['follows_more_confident_debater'])}. "
          "The judge never sees the debaters' confidence numbers (argos/nodes/judge.py `_fmt_arg` passes only "
          "evidence, reasoning and evidence summary), so this is agreement between two readings of the same "
          "evidence, not copying.",
          f"- **Verbosity: the longer argument (as shown to the judge) wins {_p(q3['longer_argument_wins'])}**, with a "
          f"median length ratio of only {q3['median_length_ratio']:.2f}. Correlational — a longer argument may "
          "also carry more evidence; E2 (length-matched re-judging) tests it causally.",
          f"- Ties: {q3['ties']}", "", "| order → verdict | n |", "|---|---:|"]
    L += [f"| {k} | {v} |" for k, v in q3["by_order"].items()]

    L += ["", "## Q4 — Does the debate know which way the stock goes?", "",
          "Accuracy = sign agreement with the realized close-to-close return. *Always-up* is scored on the same dates, "
          "so the difference column is a paired comparison.", ""]
    for h, rows in res["q4"].items():
        L += [f"**h = {h} trading days**", "",
              "| signal | coverage | accuracy | always-up, same dates | difference [95% CI] |", "|---|---|---|---|---|"]
        for name, x in rows.items():
            if name.startswith("spearman"):
                continue
            L.append(f"| {name} | {_p(x['coverage'])} | {_p(x['accuracy'])} | {_p(x['always_up_same_dates'])} | "
                     f"{_f(x['diff_vs_always_up'], 3)} {_ci(x['diff_ci95'], 3)} |")
        sp = rows["spearman(bull−bear gap, return)"]
        L += ["", f"Spearman(bull − bear confidence gap, {h}d return) = {_f(sp['rho'], 3)} {_ci(sp['ci95'], 3)}, n = {sp['n']}.", ""]

    q5 = res["q5"]
    L += ["## Q5 — Does the debate add information beyond the analysts?", "",
          f"Judge winner agrees with the analyst majority on {_p(q5['agreement'])} of dates where both are directional. "
          f"On the {q5['disagreements']} disagreements, at h = {q5['horizon']}: judge right {_p(q5['judge_right'])}, "
          f"analyst majority right {_p(q5['analyst_majority_right'])}.", ""]

    q6 = res["q6"]
    L += ["## Q6 — Is the judge's confidence calibrated? (h = 5)", "",
          "| confidence bin | n | mean confidence | accuracy |", "|---|---:|---:|---|"]
    L += [f"| {b['bin']} | {b['n']} | {b['mean_conf']:.2f} | {_p(b['accuracy'])} |" for b in q6["bins"]]
    L += ["", f"Brier {q6['brier']:.3f} vs {q6['brier_constant_base_rate']:.3f} for a constant base-rate forecast "
              f"(lower is better); Spearman(confidence, correct) = {_f(q6['spearman(conf, correct)'], 3)}; n = {q6['n']}.", ""]

    q7 = res["q7"]
    L += ["## Q7 — Where does abstention come from?", "",
          f"Final actions: {', '.join(f'{k} {v}' for k, v in q7['actions'].items())} (n = {q7['n']}). Among the "
          f"{q7['n_hold']} HOLDs:", "", "| veto that fired | share of HOLDs |", "|---|---|"]
    L += [f"| {k} | {_p(v)} |" for k, v in q7["veto_fired_among_holds"].items()]
    L += ["", f"- Sole veto (only one fired): {', '.join(f'{k} {v}' for k, v in q7['sole_veto_among_holds'].items()) or 'none'}",
          f"- HOLDs with no veto at all (portfolio manager's own call): {_p(q7['holds_with_no_veto'])}",
          f"- HOLDs where the judge had backed the bull: {_p(q7['holds_where_judge_backed_bull'])}", ""]

    L += ["## Q8 — Are cited numbers present in the prompt the agent saw?", "",
          "*Lenient*: a number counts as supported if it matches a number in that agent's journalled prompt, allowing "
          "rounding and %↔fraction. *Strict*: exact string match. Small integers (0–5) and years are ignored. "
          "**Control**: the same text scored against the same agent's prompt from a random decision on a different "
          "ticker — if the control also passes, the test has no power.", "",
          "| agent | records | numbers cited | unsupported (lenient) | control (lenient) | unsupported (strict) | control (strict) |",
          "|---|---:|---:|---|---|---|---|"]
    for a, x in res["q8"].items():
        le, st = x["lenient"], x["strict"]
        L.append(f"| {a} | {x['records']} | {le['numbers_cited']} | {_p(le['unsupported'])} | {_p(le['control_unsupported'])} | "
                 f"{_p(st['unsupported'])} | {_p(st['control_unsupported'])} |")
    L += ["", "Examples of unsupported numbers (lenient; for manual audit):", ""]
    for a, x in res["q8"].items():
        for e in x["examples_unsupported"][:3]:
            L.append(f"- {a}: {e}")
    L += ["## Q9 — Does keeping only the most confident calls raise accuracy? (selective prediction, h = 5)", "",
          "Calls are ranked by the score; *coverage* keeps the top fraction. *Always-up, same selection* scores the "
          "naive guess on exactly the kept dates, so a curve that rises only because the kept dates rallied is "
          "visible. AURC = area under the risk–coverage curve (lower is better); *random ranking* has flat risk "
          "equal to the overall error. AURC − random < 0 with a CI below 0 means the score ranks right calls first.", ""]
    for name, s in res["q9"].items():
        if name == "horizon" or not isinstance(s, dict):
            continue
        if "curve" not in s:
            L += [f"**{name}**: too few scored calls (n = {s.get('n')}).", ""]
            continue
        L += [f"**{name}** (n = {s['n']}; Spearman(score, correct) = {_f(s['spearman(score, correct)'], 3)}; "
              f"AURC {s['aurc']:.3f} vs random {s['aurc_random_ranking']:.3f}, "
              f"difference {s['aurc_minus_random']:+.3f} {_ci(s['aurc_minus_random_ci95'], 3)})", "",
              "| coverage | n kept | accuracy | always-up, same selection |", "|---:|---:|---|---|"]
        for c in s["curve"]:
            L.append(f"| {c['coverage']:.0%} | {c['n']} | {_p(c['accuracy'])} | {_p(c['always_up_same_selection'])} |")
        L.append("")
    L += ["## Q10 — Does the bull/bear asymmetry depend on the market regime?", "",
          "Regime = the causal US label from `argos/regime.py` (SPY vs SMA50/200, VIX 1-year percentile, sector "
          "breadth), using bars up to each decision date. Gap = final-round bull − bear confidence.", ""]
    q10 = res["q10"]
    if q10.get("error"):
        L += [f"*{q10['error']}*", ""]
    else:
        L += [f"Dates per regime: {q10['labels']}.", "",
              "| regime | ticker | n | mean gap | 95% CI | bull more confident |", "|---|---|---:|---:|---|---|"]
        for lab, rows in q10["by_regime"].items():
            for t in ["POOLED"] + [k for k in rows if k != "POOLED"]:
                if t in rows:
                    x = rows[t]
                    L.append(f"| {lab} | {t} | {x['n']} | {x['gap_mean']:+.3f} | {_ci(x['gap_ci95'], 3)} | "
                             f"{_p(x['bull_more_confident'])} |")
        L.append("")
    L += ["## Q11 — How often does each agent commit, and how right is it when it does? (h = 5)", "",
          "Coverage = share of decisions with a directional call (neutral, tie and HOLD are abstentions, which "
          "are valid outputs). Accuracy is on committed calls only, next to always-up on the same dates.", "",
          "| agent | coverage | accuracy when committed | always-up, same dates |", "|---|---|---|---|"]
    for a, x in res["q11"].items():
        L.append(f"| {a} | {_p(x['coverage'])} | {_p(x['accuracy_when_committed'])} | {_p(x['always_up_same_dates'])} |")
    L.append("")
    L += ["", "## Caveats", "",
          "- **Memorization.** The journals were produced by models whose training data likely include 2024 prices "
          "and news; any directional accuracy here may be recall, not reasoning. A masked-entity or post-cutoff run is "
          "needed before Q4 can be read as skill.",
          "- Weekly decisions with a 20-day horizon overlap, so h = 20 observations are autocorrelated and their CIs are "
          "too narrow.",
          "- One model family plays every role; results may not transfer to heterogeneous debaters.",
          "- Speaking order is fixed (bull opens, bear always speaks last: bull → bear → bull → bear), so Q1's "
          "round-2 drift and any side effect in Q3 are confounded with turn order. Only the judge's A/B order is "
          "randomized.",
          "- Q8 is a proxy: a supported number can still be misused, and a derived number (a difference the agent "
          "computed) is counted as unsupported.",
          "- n per ticker is 53; per-ticker rows are preliminary. Read pooled rows.", ""]
    return "\n".join(L)


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--universe", default="nasdaq_focus")
    ap.add_argument("--tickers", default=None)
    a = ap.parse_args(argv)
    tickers = ([t.strip().upper() for t in a.tickers.split(",")] if a.tickers else
               json.loads((REPO / "data/universe/nasdaq_focus.json").read_text())["tickers"])
    recs = load(a.universe, tickers)
    if not recs:
        print("no journals found")
        return 1
    models = sorted({k.split("/", 1)[1] for r in recs for k in ((r.get("token_usage") or {}).get("per_agent") or {})
                     if "/" in k})
    res = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "universe": a.universe,
           "tickers": tickers, "n": len(recs), "models": models,
           "versions": sorted({str(r.get("argos_version")) for r in recs}),
           "date_range": [min(r["date"] for r in recs), max(r["date"] for r in recs)],
           "q1": q1_updating(recs), "q2": q2_asymmetry(recs), "q3": q3_judge_bias(recs),
           "q4": q4_direction(recs), "q5": q5_disagreement(recs), "q6": q6_calibration(recs),
           "q7": q7_abstention(recs), "q8": q8_grounding(recs),
           "q9": q9_selective(recs), "q10": q10_regime(recs), "q11": q11_coverage(recs)}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "summary.json").write_text(json.dumps(res, indent=2, default=str), encoding="utf-8")
    md = render(res)
    (OUT_DIR / "summary.md").write_text(md, encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
