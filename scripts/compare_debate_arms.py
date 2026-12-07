"""Paired comparison of two debate-replay arms (0 tokens).

Arms are matched on (ticker, date): every arm in scripts/replay_debate.py runs
the same seeded dates on the same journalled evidence, so a difference is a
within-decision effect of the protocol change, not a sampling difference.
`orig` is a pseudo-arm: the original journals (gpt-4o debaters, gpt-4o-mini
judge, legacy protocol, 2 rounds) — A0 vs orig is the cross-model replication.

Debater metrics use ROUND 1 by default (every arm has a round 1, and a
round-1 turn does not depend on whether a round 2 follows); --round final
uses each arm's last round. Judge metrics always use the verdict as run,
so for a 2-round arm the judge saw round 2 — the report says so.

  python scripts/compare_debate_arms.py A3 A1        # order effect
  python scripts/compare_debate_arms.py A3 A2        # anchoring on opponent confidence
  python scripts/compare_debate_arms.py A3 A4        # memorization (entity mask)
  python scripts/compare_debate_arms.py A0 A3        # prompt wording (round 1)
  python scripts/compare_debate_arms.py orig A0      # replication on another model family

Writes reports/experiments/<X>_vs_<Y>.{md,json}.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import random
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

OUT_DIR = REPO / "reports" / "experiments"
N_BOOT = 4000
TICKERS = ("NVDA", "TSLA", "ORCL", "KO")


def _replay():
    if "replay_debate" in sys.modules:
        return sys.modules["replay_debate"]
    spec = importlib.util.spec_from_file_location("replay_debate", REPO / "scripts" / "replay_debate.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["replay_debate"] = mod
    spec.loader.exec_module(mod)
    return mod


# ── normalise one debate to a row ───────────────────────────────────────────

def _judge_lengths(user: str) -> tuple[Optional[int], Optional[int]]:
    m = re.search(r"## Argument A\n(.*?)\n\n## Argument B\n(.*?)\n\nWhich argument", user or "", re.S)
    return (len(m.group(1)), len(m.group(2))) if m else (None, None)


def row(x: dict, rounds: int, judge: dict, judge_user: str, mapping: str) -> dict:
    tr = x.get("debate_transcript") or []
    conf = {(t["round"], t["side"]): float(t["confidence"]) for t in tr}
    pos = {(t["round"], t["side"]): t.get("position") for t in tr}
    order = {}
    for t in tr:
        order.setdefault(t["round"], []).append(t["side"])
    la, lb = _judge_lengths(judge_user)
    return {"ticker": x["ticker"], "date": x["date"], "rounds": rounds, "conf": conf, "pos": pos,
            "first": (order.get(1) or ["bull"])[0],
            "judge_side": (judge or {}).get("winner_side"), "judge_winner": (judge or {}).get("winner"),
            "judge_conf": (judge or {}).get("confidence"), "mapping": mapping, "len_a": la, "len_b": lb}


def load_arm(arm: str, universe: str = "nasdaq_focus") -> dict[tuple, dict]:
    if arm == "orig":
        rd = _replay()
        out = {}
        for r in rd.select(universe, 10_000):
            j = (r.get("analyst_prompts") or {}).get("judge") or {}
            rounds = max((t["round"] for t in r.get("debate_transcript") or []), default=1)
            out[(r["ticker"], r["date"])] = row(r, rounds, r.get("judge_verdict") or {},
                                                j.get("user", ""), j.get("anonymization") or "")
        return out
    rd = _replay()
    out = {}
    for x in rd.load(arm):
        if x.get("error"):
            continue
        j = x.get("judge") or {}
        out[(x["ticker"], x["date"])] = row(x, x["rounds"], j.get("verdict") or {}, j.get("user", ""),
                                            j.get("mapping") or "")
    return out


# ── stats ───────────────────────────────────────────────────────────────────

def wilson(k: int, n: int) -> tuple[Optional[float], Optional[float]]:
    if n == 0:
        return None, None
    z, p = 1.96, k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - h), min(1.0, c + h)


def boot_ci(x: list[float], seed: int = 11) -> tuple[Optional[float], Optional[float]]:
    if len(x) < 2:
        return None, None
    rng = random.Random(seed)
    n = len(x)
    ms = sorted(sum(x[rng.randrange(n)] for _ in range(n)) / n for _ in range(N_BOOT))
    return ms[int(0.025 * N_BOOT)], ms[int(0.975 * N_BOOT) - 1]


def mcnemar_p(b: int, c: int) -> Optional[float]:
    """Exact two-sided McNemar (binomial on discordant pairs)."""
    n = b + c
    if n == 0:
        return None
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def _mean(x):
    return sum(x) / len(x) if x else None


def _f(v, fmt="{:+.3f}"):
    return "—" if v is None else fmt.format(v)


def _ci(lo, hi, fmt="{:+.3f}"):
    return "—" if lo is None else f"[{fmt.format(lo)}, {fmt.format(hi)}]"


def _pct(k, n):
    if n == 0:
        return "—"
    lo, hi = wilson(k, n)
    return f"{k}/{n} = {k / n:.0%} [{lo:.0%}, {hi:.0%}]"


# ── comparison ──────────────────────────────────────────────────────────────

def _rnd(r: dict, which: str) -> int:
    return 1 if which == "1" else r["rounds"]


def paired_metric(rows_x, rows_y, fn) -> dict:
    vals = [(fn(a), fn(b)) for a, b in zip(rows_x, rows_y)]
    vals = [(u, v) for u, v in vals if u is not None and v is not None]
    d = [v - u for u, v in vals]
    lo, hi = boot_ci(d)
    return {"n": len(vals), "x": _mean([u for u, _ in vals]), "y": _mean([v for _, v in vals]),
            "delta": _mean(d), "ci": [lo, hi]}


def paired_binary(rows_x, rows_y, fn) -> dict:
    vals = [(fn(a), fn(b)) for a, b in zip(rows_x, rows_y)]
    vals = [(u, v) for u, v in vals if u is not None and v is not None]
    kx, ky = sum(u for u, _ in vals), sum(v for _, v in vals)
    b = sum(1 for u, v in vals if u and not v)
    c = sum(1 for u, v in vals if v and not u)
    return {"n": len(vals), "kx": kx, "ky": ky, "x_only": b, "y_only": c, "mcnemar_p": mcnemar_p(b, c)}


def compare(x: str, y: str, which_round: str = "1", universe: str = "nasdaq_focus") -> dict:
    X, Y = load_arm(x, universe), load_arm(y, universe)
    keys = sorted(set(X) & set(Y))
    rx, ry = [X[k] for k in keys], [Y[k] for k in keys]

    def gap(r):
        n = _rnd(r, which_round)
        b, s = r["conf"].get((n, "bull")), r["conf"].get((n, "bear"))
        return None if b is None or s is None else b - s

    def side_conf(side):
        return lambda r: r["conf"].get((_rnd(r, which_round), side))

    def opener_minus_responder(r):
        n = _rnd(r, which_round)
        first = r["first"]
        second = "bear" if first == "bull" else "bull"
        a, b = r["conf"].get((n, first)), r["conf"].get((n, second))
        return None if a is None or b is None else a - b

    def longer_wins(r):
        if r["len_a"] is None or r["judge_winner"] not in ("A", "B") or r["len_a"] == r["len_b"]:
            return None
        return int((r["judge_winner"] == "A") == (r["len_a"] > r["len_b"]))

    res = {
        "x": x, "y": y, "n_x": len(X), "n_y": len(Y), "n_paired": len(keys),
        "debater_round": which_round,
        "judge_rounds": {"x": sorted({r["rounds"] for r in rx}), "y": sorted({r["rounds"] for r in ry})},
        "gap": paired_metric(rx, ry, gap),
        "abs_gap": paired_metric(rx, ry, lambda r: None if gap(r) is None else abs(gap(r))),
        "bull_conf": paired_metric(rx, ry, side_conf("bull")),
        "bear_conf": paired_metric(rx, ry, side_conf("bear")),
        "opener_minus_responder": paired_metric(rx, ry, opener_minus_responder),
        "bull_more_confident": paired_binary(rx, ry, lambda r: None if gap(r) is None or gap(r) == 0 else int(gap(r) > 0)),
        "judge_bull": paired_binary(rx, ry, lambda r: None if r["judge_side"] not in ("bull", "bear") else int(r["judge_side"] == "bull")),
        "judge_first_listed": paired_binary(rx, ry, lambda r: None if r["judge_winner"] not in ("A", "B") else int(r["judge_winner"] == "A")),
        "judge_longer_wins": paired_binary(rx, ry, longer_wins),
        "judge_same_side": None,
        "by_ticker": {},
    }
    same = [int(a["judge_side"] == b["judge_side"]) for a, b in zip(rx, ry)
            if a["judge_side"] and b["judge_side"]]
    res["judge_same_side"] = {"k": sum(same), "n": len(same)}
    for t in TICKERS:
        tx = [r for r in rx if r["ticker"] == t]
        ty = [r for r in ry if r["ticker"] == t]
        if tx:
            res["by_ticker"][t] = paired_metric(tx, ty, gap)
    return res


def render(res: dict) -> str:
    x, y = res["x"], res["y"]
    rlab = "round 1" if res["debater_round"] == "1" else "each arm's final round"
    L = [f"# Debate arms: {x} vs {y} (paired)", "",
         f"Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')} by `scripts/compare_debate_arms.py`. "
         f"Paired on (ticker, date): n = {res['n_paired']} (arm sizes {x}: {res['n_x']}, {y}: {res['n_y']}). "
         f"Debater confidences from **{rlab}**; judge verdicts as run "
         f"(rounds seen — {x}: {res['judge_rounds']['x']}, {y}: {res['judge_rounds']['y']}). "
         f"Δ = {y} − {x}; bootstrap 95% CIs on paired differences; exact McNemar p on discordant pairs.", ""]
    if res["n_paired"] < 30:
        L += [f"**Preliminary: n = {res['n_paired']} < 30.**", ""]
    L += ["## Debaters", "", f"| metric | {x} | {y} | Δ | 95% CI |", "|---|---:|---:|---:|---|"]
    for k, lab in (("gap", "mean bull − bear confidence"), ("abs_gap", "mean |bull − bear|"),
                   ("bull_conf", "mean bull confidence"), ("bear_conf", "mean bear confidence"),
                   ("opener_minus_responder", "mean opener − responder")):
        m = res[k]
        lv = "{:+.3f}" if k in ("gap", "opener_minus_responder") else "{:.3f}"
        L.append(f"| {lab} | {_f(m['x'], lv)} | {_f(m['y'], lv)} | {_f(m['delta'])} | {_ci(*m['ci'])} |")
    b = res["bull_more_confident"]
    L += ["", f"| binary (paired) | {x} | {y} | only {x} | only {y} | McNemar p |", "|---|---|---|---:|---:|---:|"]
    for k, lab in (("bull_more_confident", "bull more confident"), ("judge_bull", "judge picks bull"),
                   ("judge_first_listed", "judge picks Argument A"), ("judge_longer_wins", "longer argument wins")):
        b = res[k]
        L.append(f"| {lab} | {_pct(b['kx'], b['n'])} | {_pct(b['ky'], b['n'])} | {b['x_only']} | {b['y_only']} | "
                 f"{_f(b['mcnemar_p'], '{:.3f}')} |")
    s = res["judge_same_side"]
    L += ["", f"Judge picks the same side in both arms: {_pct(s['k'], s['n'])}.", "",
          "## Per ticker: mean bull − bear confidence", "", f"| ticker | n | {x} | {y} | Δ | 95% CI |",
          "|---|---:|---:|---:|---:|---|"]
    for t, m in res["by_ticker"].items():
        L.append(f"| {t} | {m['n']} | {_f(m['x'])} | {_f(m['y'])} | {_f(m['delta'])} | {_ci(*m['ci'])} |")
    L += ["", "## Caveats", "",
          "- Evidence is fixed per decision (journalled 2024 analyst outputs, inside the models' training data); "
          "this measures protocol effects on the debate, not forecasting skill.",
          "- One sample per (arm, decision) at temperature 0.3; the re-judge repeat condition is the noise floor "
          "for judge flips (reports/rejudge/).",
          "- Bootstrap CIs on n < 30 are optimistic; read them as preliminary.", ""]
    return "\n".join(L)


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("x")
    ap.add_argument("y")
    ap.add_argument("--round", choices=("1", "final"), default="1")
    ap.add_argument("--universe", default="nasdaq_focus")
    ap.add_argument("--tag", default="", help="suffix for the report name, e.g. _pilot")
    a = ap.parse_args(argv)
    res = compare(a.x, a.y, a.round, a.universe)
    md = render(res)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stem = f"{a.x}_vs_{a.y}{'' if a.round == '1' else '_final'}{a.tag}"
    (OUT_DIR / f"{stem}.md").write_text(md, encoding="utf-8")
    (OUT_DIR / f"{stem}.json").write_text(json.dumps(res, indent=2, default=str), encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
