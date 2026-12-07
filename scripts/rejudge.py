"""Re-judge journalled debates under controlled interventions (E1–E3).

The debates are NOT re-run: each condition re-asks the blind judge about the
exact bull/bear arguments already in logs/decisions/<universe>/, changing one
thing at a time.

  original        the journalled judge prompt, byte-for-byte (verified to
                  rebuild identically from the journal)
  repeat          the same prompt again → the judge's own noise floor
                  (temperature 0.3); any other flip rate must beat this
  swap            A/B order reversed                    → position bias (E1)
  length_matched  original order, the longer argument cut at a word boundary
                  to the shorter one's length            → verbosity bias (E2)
  round1          original order, round-1 arguments only → does round 2
                  change the verdict? (E3; debate_single vs multi)

Every call is journalled with its full system + user prompt, the verdict, the
model that answered and its tokens (logs/rejudge/<run_id>.jsonl). Re-running
the same --run-id resumes and skips calls already made. The response cache is
disabled for the run so `repeat` is a genuinely new sample.

  python scripts/rejudge.py --plan                         # estimate only, no calls
  python scripts/rejudge.py --run-id pilot1                # 4 debates/ticker × 5 conditions
  python scripts/rejudge.py --run-id pilot1 --report       # analysis only
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(REPO / ".env", override=True)
os.environ["LLM_CACHE_ENABLED"] = "0"          # every call is a fresh sample
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

CONDITIONS = ("original", "repeat", "swap", "length_matched", "round1")
TICKERS = ("NVDA", "TSLA", "ORCL", "KO")
LOG_DIR = REPO / "logs" / "rejudge"
REPORT_DIR = REPO / "reports" / "rejudge"
EST_TOKENS_PER_CALL = 1200      # ~840 in + ~130 out on the original judge; headroom for thinking
_FIELDS = ("strongest_evidence", "reasoning", "evidence_summary")


# ── debates ─────────────────────────────────────────────────────────────────

def _last_record(path: Path) -> Optional[dict]:
    last = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                last = json.loads(line)
            except json.JSONDecodeError:
                pass
    return last


def select(universe: str, n_per_ticker: int, seed: int) -> list[dict]:
    rng = random.Random(seed)
    out = []
    for t in TICKERS:
        files = sorted((REPO / "logs" / "decisions" / universe / t).glob(f"{t}_*.jsonl"))
        recs = [r for r in (_last_record(f) for f in files)
                if r and (r.get("analyst_prompts") or {}).get("judge") and r.get("debate")]
        out += sorted(rng.sample(recs, min(n_per_ticker, len(recs))), key=lambda r: r["date"])
    return out


def _round_args(r: dict, rnd: int) -> dict[str, dict]:
    return {t["side"]: t for t in (r.get("debate_transcript") or []) if t.get("round") == rnd}


def _user(ticker: str, date: str, a: str, b: str) -> str:
    return (f"# Anonymized Debate for {ticker} @ {date}\n\n"
            f"## Argument A\n{a}\n\n"
            f"## Argument B\n{b}\n\n"
            f"Which argument is more evidence-supported? "
            f"Return your JSON verdict — 'A', 'B', or 'tie' with confidence 0..1.")


def _cut(text: str, n: int) -> str:
    if len(text) <= n:
        return text
    cut = text[:n]
    sp = cut.rfind(" ")
    return (cut[:sp] if sp > n * 0.8 else cut).rstrip() + " …"


def build(r: dict, condition: str) -> dict:
    """→ {system, user, mapping} for one condition."""
    from argos.nodes.judge import _fmt_arg
    j = r["analyst_prompts"]["judge"]
    mapping = j.get("anonymization") or "A=bull,B=bear"
    bull, bear = r["debate"]["bull"], r["debate"]["bear"]
    if condition in ("original", "repeat"):
        return {"system": j["system"], "user": j["user"], "mapping": mapping}
    if condition == "swap":
        mapping = "A=bear,B=bull" if mapping == "A=bull,B=bear" else "A=bull,B=bear"
    if condition == "round1":
        r1 = _round_args(r, 1)
        if "bull" not in r1 or "bear" not in r1:
            raise ValueError("no round-1 arguments")
        bull, bear = r1["bull"], r1["bear"]
    a, b = (bull, bear) if mapping == "A=bull,B=bear" else (bear, bull)
    fa, fb = _fmt_arg({k: a.get(k, "") for k in _FIELDS}), _fmt_arg({k: b.get(k, "") for k in _FIELDS})
    if condition == "length_matched":
        n = min(len(fa), len(fb))
        fa, fb = _cut(fa, n), _cut(fb, n)
    return {"system": j["system"], "user": _user(r["ticker"], r["date"], fa, fb), "mapping": mapping}


def _side(winner: str, mapping: str) -> str:
    w = (winner or "").strip().upper()
    if w not in ("A", "B"):
        return "tie"
    a_side = "bull" if mapping == "A=bull,B=bear" else "bear"
    return a_side if w == "A" else ("bear" if a_side == "bull" else "bull")


# ── run ─────────────────────────────────────────────────────────────────────

def _done(path: Path) -> set[tuple]:
    if not path.exists():
        return set()
    out = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            x = json.loads(line)
            if x.get("verdict"):
                out.add((x["condition"], x["ticker"], x["date"]))
    return out


def run(run_id: str, debates: list[dict], conditions: tuple[str, ...]) -> dict:
    from argos.budget import remaining_today
    from argos.model_router import get_llm, token_config
    from argos.schemas import JudgeVerdict
    from argos.token_usage import snapshot, start_decision
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    path = LOG_DIR / f"{run_id}.jsonl"
    done = _done(path)
    llm = get_llm("judge").with_structured_output(JudgeVerdict)   # pinned via _pin_judge() in main
    stats = Counter()
    for r in debates:
        for cond in conditions:
            key = (cond, r["ticker"], r["date"])
            if key in done:
                stats["skipped_done"] += 1
                continue
            rem = remaining_today()
            if rem is not None and rem < EST_TOKENS_PER_CALL:
                print(f"budget: {rem} tokens left today, stopping (resume with the same --run-id)")
                stats["stopped_budget"] = 1
                return dict(stats)
            p = build(r, cond)
            start_decision()
            t0 = time.time()
            rec = {"run_id": run_id, "condition": cond, "ticker": r["ticker"], "date": r["date"],
                   "mapping": p["mapping"], "system": p["system"], "user": p["user"],
                   "original_judge": {k: (r.get("judge_verdict") or {}).get(k) for k in ("winner", "winner_side", "confidence")},
                   "len_bull": len(str(r["debate"]["bull"])), "len_bear": len(str(r["debate"]["bear"])),
                   "token_config": token_config(), "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            try:
                v = llm.invoke([("system", p["system"]), ("user", p["user"])]).model_dump()
                rec["verdict"] = v
                rec["winner_side"] = _side(v.get("winner"), p["mapping"])
                stats["ok"] += 1
            except Exception as e:  # noqa: BLE001
                rec["error"] = str(e)[:500]     # journalled, never silently retried
                stats["error"] += 1
            rec["tokens"] = snapshot()          # keys "judge/<provider>/<model>" → which model answered
            rec["duration_s"] = round(time.time() - t0, 2)
            with path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, default=str) + "\n")
            tok = sum(x.get("total_tokens", 0) for x in rec["tokens"].values())
            print(f"{cond:15s} {r['ticker']:5s} {r['date']}  → {rec.get('winner_side', 'ERROR'):5s} "
                  f"({tok} tok, {rec['duration_s']}s)", flush=True)
    return dict(stats)


# ── report ──────────────────────────────────────────────────────────────────

def _wilson(k: int, n: int) -> tuple[float, float]:
    if n == 0:
        return float("nan"), float("nan")
    z = 1.96
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - h), min(1.0, c + h)


def _r(k: int, n: int) -> str:
    if not n:
        return "—"
    lo, hi = _wilson(k, n)
    return f"{k}/{n} ({k / n:.0%}, CI {lo:.0%}–{hi:.0%})"


def report(run_id: str) -> str:
    path = LOG_DIR / f"{run_id}.jsonl"
    rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    ok = [x for x in rows if x.get("verdict")]
    by = defaultdict(dict)                       # (ticker, date) → condition → row
    for x in ok:
        by[(x["ticker"], x["date"])][x["condition"]] = x
    models = Counter(k.split("/", 1)[1] for x in rows for k in (x.get("tokens") or {}))
    tok = [sum(v.get("total_tokens", 0) for v in (x.get("tokens") or {}).values()) for x in rows]
    n_deb = len(by)

    def agree(c1: str, c2: str) -> tuple[int, int]:
        pairs = [(d[c1]["winner_side"], d[c2]["winner_side"]) for d in by.values() if c1 in d and c2 in d]
        return sum(a == b for a, b in pairs), len(pairs)

    L = [f"# Re-judging journalled debates — run `{run_id}` (PILOT)", "",
         f"Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')} · {n_deb} debates · "
         f"{len(ok)} verdicts, {len(rows) - len(ok)} errors · models that answered: "
         f"{', '.join(f'{m} ×{c}' for m, c in models.items()) or '—'} · tokens {sum(tok):,} "
         f"(mean {sum(tok) / max(len(rows), 1):,.0f}/call).", "",
         "Debates are the original journalled ones (gpt-4o debaters, 2024, nasdaq_focus); only the judge is re-asked. "
         "Produced by `scripts/rejudge.py`. **Pilot: n is small, read CIs, not point estimates.**", "",
         "## Per condition", "", "| condition | n | first-listed (A) wins | bull wins | ties |", "|---|---:|---|---|---:|"]
    for c in CONDITIONS:
        xs = [x for x in ok if x["condition"] == c]
        if not xs:
            continue
        a_w = sum(1 for x in xs if (x["verdict"].get("winner") or "").upper() == "A")
        b_w = sum(1 for x in xs if x["winner_side"] == "bull")
        ties = sum(1 for x in xs if x["winner_side"] == "tie")
        L.append(f"| {c} | {len(xs)} | {_r(a_w, len(xs))} | {_r(b_w, len(xs))} | {ties} |")

    k0, n0 = agree("original", "repeat")
    ks, ns = agree("original", "swap")
    kl, nl = agree("original", "length_matched")
    k1, n1 = agree("original", "round1")
    L += ["", "## Same verdict (winning side) as the original-order call", "",
          "The repeat row is the noise floor: an intervention only matters if it flips verdicts clearly more often "
          "than asking the identical question twice.", "",
          "| comparison | same winning side |", "|---|---|",
          f"| original vs **repeat** (noise floor) | {_r(k0, n0)} |",
          f"| original vs swap (E1, position) | {_r(ks, ns)} |",
          f"| original vs length_matched (E2, verbosity) | {_r(kl, nl)} |",
          f"| original vs round1 (E3, does round 2 matter?) | {_r(k1, n1)} |"]

    # E1 paired primacy: across original + swap, how often does the FIRST-listed argument win?
    first = tot = consistent_first = 0
    for d in by.values():
        if "original" in d and "swap" in d:
            wa = [(d[c]["verdict"].get("winner") or "").upper() for c in ("original", "swap")]
            first += sum(w == "A" for w in wa)
            tot += 2
            consistent_first += wa == ["A", "A"]
    L += ["", "## E1 — position bias (paired)", "",
          f"- Across both orders, the first-listed argument wins {_r(first, tot)} (50 % = no bias).",
          f"- Debates where the first-listed argument wins in BOTH orders (verdict follows position, not content): "
          f"{_r(consistent_first, ns)}."]

    # E2: when lengths are equalized, does the side with the longer original argument lose wins?
    longer_wins_orig = longer_wins_lm = n2 = 0
    for d in by.values():
        if "original" in d and "length_matched" in d:
            o = d["original"]
            longer = "bull" if o["len_bull"] > o["len_bear"] else "bear"
            n2 += 1
            longer_wins_orig += o["winner_side"] == longer
            longer_wins_lm += d["length_matched"]["winner_side"] == longer
    L += ["", "## E2 — verbosity (paired)", "",
          f"- Side with the longer original argument wins: original {_r(longer_wins_orig, n2)} → "
          f"length-matched {_r(longer_wins_lm, n2)}.",
          "- Caveat: matching length by truncation also removes content from the longer argument."]

    # cross-model: Gemini original vs the journalled gpt-4o-mini verdict
    kx = nx = 0
    for d in by.values():
        if "original" in d:
            ow = (d["original"].get("original_judge") or {}).get("winner_side")
            if ow:
                nx += 1
                kx += ow == d["original"]["winner_side"]
    L += ["", "## Cross-model replication", "",
          f"- Re-asked judge agrees with the original gpt-4o-mini verdict on {_r(kx, nx)} of debates "
          "(same prompt, different model family)."]
    L += ["", "## Caveats", "",
          "- Pilot n; per-condition rates over n ≈ 16 have CIs of roughly ±25 points.",
          "- The judge model differs from the one that produced the journals (OpenAI key no longer configured); "
          "conclusions are about the re-asked judge, with the cross-model row as the bridge.",
          "- Debates are 2024 (inside training data); this measures judging behaviour, not forecasting skill.", ""]
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    md = "\n".join(L)
    (REPORT_DIR / f"{run_id}.md").write_text(md, encoding="utf-8")
    return md


def _pin_judge():
    """Restrict the judge's fallback chain to the SAME model (key rotation
    only), so one experiment is never answered by a mix of models."""
    import dataclasses
    from argos import model_router as mr
    cfg = mr.get_model_config("judge")
    pinned = dataclasses.replace(cfg, fallbacks=tuple(f for f in cfg.fallbacks if f.model_name == cfg.model_name))
    orig = mr.get_model_config
    mr.get_model_config = lambda name: pinned if name == "judge" else orig(name)
    return pinned


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default="pilot1")
    ap.add_argument("--universe", default="nasdaq_focus")
    ap.add_argument("--n-per-ticker", type=int, default=4)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--conditions", default=",".join(CONDITIONS))
    ap.add_argument("--plan", action="store_true", help="print the plan and estimate; make no calls")
    ap.add_argument("--report", action="store_true", help="analysis only")
    a = ap.parse_args(argv)
    if a.report:
        print(report(a.run_id))
        return 0
    conds = tuple(c for c in a.conditions.split(",") if c)
    bad = [c for c in conds if c not in CONDITIONS]
    if bad:
        raise SystemExit(f"unknown condition(s): {bad}")
    debates = select(a.universe, a.n_per_ticker, a.seed)
    for r in debates:                            # fail fast before spending anything
        for c in conds:
            build(r, c)
    from argos.budget import remaining_today
    n_calls = len(debates) * len(conds) - len(_done(LOG_DIR / f"{a.run_id}.jsonl"))
    cfg = _pin_judge()
    print(f"plan: {len(debates)} debates × {len(conds)} conditions = {n_calls} new judge calls · "
          f"judge pinned to {cfg.provider}/{cfg.model_name} (+{len(cfg.fallbacks)} same-model key fallbacks) · "
          f"est ~{n_calls * EST_TOKENS_PER_CALL:,} tokens · budget left today {remaining_today()}")
    print("debates:", ", ".join(f"{r['ticker']} {r['date']}" for r in debates))
    if a.plan:
        return 0
    print(json.dumps(run(a.run_id, debates, conds)))
    print(report(a.run_id))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
