"""Replay the bull/bear debate + blind judge on journalled evidence under a
controlled protocol — the intervention arm of the debate study.

Each decision's evidence is FIXED: the journalled analyst signals (with the
indicator snapshot and headlines) and Kronos forecast from
logs/decisions/<universe>/. Only the debate protocol changes between arms, and
every arm runs the same seeded (ticker, date) set, so arms are compared
pair-wise. No analyst, Kronos, risk or PM call is made.

Arms (env bundles; see argos/nodes/debate.py for the switches):

  A0  legacy prompts, bull first, confidence shown        2 rounds
      the original protocol on the current model — replication baseline
  A3  symmetric prompts, bull first, confidence shown     1 round   ← hub
  A1  symmetric, BEAR first                               1 round   order effect   (vs A3)
  A2  symmetric, opponent confidence HIDDEN               1 round   anchoring      (vs A3)
  A4  symmetric, ENTITY MASK                              1 round   memorization   (vs A3)
  C0  A3 again, on the model that answers C3              1 round   same-model baseline for C3
  C3  symmetric, EVIDENCE CARD in place of the dump       1 round   measured base rates (vs C0)
  C7  OVERRIDE job + evidence card                        1 round   "a cited reason to move the prior?" (vs C3)
  C7B C7 with the BEAR first, same debates                1 round   does the concession follow the order? (vs C7)
  D0  C0 on 8 NEW debates (the next 2 per ticker)         1 round   baseline for D8
  D8  C7 + CARD_LEAN=band, on the same new debates        1 round   leans with margins, judge rules on lines that count (vs D0)
  A0 round 1 vs A3: prompt-wording effect (round-1 turns don't depend on
  whether a round 2 follows; the judge comparison needs A0 re-judged on round 1).

Forced for every arm: EXPERIMENT_PIN_MODELS=1 (no cross-model fallback),
LLM_CACHE_ENABLED=0 (fresh samples), DEBATE_COMPACT_EVIDENCE=1.

  python scripts/replay_debate.py --arm A3 --plan             # estimate only, 0 calls
  python scripts/replay_debate.py --arm A3 --n-per-ticker 2   # pilot (8 debates)
  python scripts/replay_debate.py --arm A3 --n-per-ticker 20  # full; pilot dates reused
  python scripts/replay_debate.py --report A3                 # health + headline stats

Journal: logs/experiments/<arm>.jsonl — one line per debate with every
call's exact system + user prompt, output, answering model and tokens.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import subprocess
import sys
import time
from collections import Counter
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

TICKERS = ("NVDA", "TSLA", "ORCL", "KO")
LOG_DIR = REPO / "logs" / "experiments"
REPORT_DIR = REPO / "reports" / "experiments"
SEED = 7
CHARS_PER_TOKEN = 3.0          # measured 3.05 on Argos prompts (reports/tokens/bench.md)
OUT_TOKENS_DEBATER = 900       # ~400 visible + thinking headroom
OUT_TOKENS_JUDGE = 400

_BASE = {"DEBATE_PROMPT_SET": "symmetric", "DEBATE_FIRST_SPEAKER": "bull",
         "DEBATE_SHOW_OPPONENT_CONFIDENCE": "1", "ENTITY_MASK": "0", "DEBATE_EVIDENCE": "legacy", "CARD_LEAN": "rose"}
ARMS: dict[str, dict] = {
    "A0": {"rounds": 2, "env": {**_BASE, "DEBATE_PROMPT_SET": "legacy"},
           "question": "replication of the original protocol on the current model"},
    "A3": {"rounds": 1, "env": dict(_BASE),
           "question": "symmetric prompts (hub for A1/A2/A4; vs A0 round 1 = wording effect)"},
    "A1": {"rounds": 1, "env": {**_BASE, "DEBATE_FIRST_SPEAKER": "bear"},
           "question": "turn order: bear speaks first"},
    "A2": {"rounds": 1, "env": {**_BASE, "DEBATE_SHOW_OPPONENT_CONFIDENCE": "0"},
           "question": "anchoring: opponent's confidence hidden"},
    "A4": {"rounds": 1, "env": {**_BASE, "ENTITY_MASK": "1"},
           "question": "memorization: ticker, company, CEO and dates masked"},
    # the A3 pilot was answered by gemini-3.5-flash; a card arm on another model needs its own baseline
    "C0": {"rounds": 1, "env": dict(_BASE), "question": "A3 repeated on the model that answers C3"},
    "C3": {"rounds": 1, "env": {**_BASE, "DEBATE_EVIDENCE": "card"},
           "question": "evidence: measured base rates of today's conditions instead of the indicator dump"},
    "C7": {"rounds": 1, "env": {**_BASE, "DEBATE_EVIDENCE": "card", "DEBATE_PROMPT_SET": "override"},
           "question": "the debate's job: a cited reason to move the measured prior, not which way"},
    "C7B": {"rounds": 1, "env": {**_BASE, "DEBATE_EVIDENCE": "card", "DEBATE_PROMPT_SET": "override", "DEBATE_FIRST_SPEAKER": "bear"},
            "question": "C7 with the bear speaking first: does the concession follow the speaking order or the side?"},
    # "skip": the next debates per ticker in the same seeded order, so new dates never overlap C0-C7's
    "D0": {"rounds": 1, "env": dict(_BASE), "skip": 2, "question": "C0 on 8 new debates"},
    "D8": {"rounds": 1, "env": {**_BASE, "DEBATE_EVIDENCE": "card", "DEBATE_PROMPT_SET": "override", "CARD_LEAN": "band"}, "skip": 2,
           "question": "C7 with leans on the desk's bands, 95% margins, and a judge that rules only on lines that count"},
}
FORCED_ENV = {"EXPERIMENT_PIN_MODELS": "1", "LLM_CACHE_ENABLED": "0", "DEBATE_COMPACT_EVIDENCE": "1",
              "AGENT_MEMO": "0"}


# ── selection (nested: the first k per ticker are the same for every n ≥ k) ─

def _last_record(path: Path) -> Optional[dict]:
    last = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                last = json.loads(line)
            except json.JSONDecodeError:
                pass
    return last


def _usable(r: Optional[dict]) -> bool:
    a = (r or {}).get("analyst_signals") or {}
    return bool(r and r.get("debate") and a.get("technicals") and a.get("sentiment") and a.get("fundamentals"))


def select(universe: str, n_per_ticker: int, seed: int = SEED, root: Path | None = None, skip: int = 0) -> list[dict]:
    root = root or REPO / "logs" / "decisions" / universe
    out = []
    for t in TICKERS:
        recs = [r for r in (_last_record(f) for f in sorted((root / t).glob(f"{t}_*.jsonl"))) if _usable(r)]
        recs.sort(key=lambda r: r["date"])
        random.Random(f"{seed}|{t}").shuffle(recs)
        out += sorted(recs[skip:skip + n_per_ticker], key=lambda r: r["date"])
    return out


# ── state from a journal record ─────────────────────────────────────────────

def initial_state(r: dict) -> dict:
    from argos.desk_arms import horizon_key
    from argos.learn import move_size
    a, days = r["analyst_signals"], (r.get("run_config") or {}).get("horizon_days")
    return {
        "horizon_days": days,
        # zero-token look-up, shown on the evidence card only; older journals do not carry it
        "move_size": r.get("move_size") or move_size.forecast(r["ticker"], r["date"], horizon_key(days)),
        "ticker": r["ticker"], "as_of_date": r["date"],
        "fundamentals_signal": a.get("fundamentals"), "sentiment_signal": a.get("sentiment"),
        "technicals_signal": a.get("technicals"), "kronos_forecast": r.get("kronos_forecast"),
        "multi_horizon_forecast": r.get("multi_horizon_forecast"),
        "bull_argument": None, "bear_argument": None, "debate_round": 1, "debate_transcript": [],
        "analyst_prompts": {}, "errors": [],
    }


def _apply_env(arm: str) -> None:
    os.environ.update(FORCED_ENV)
    os.environ.update(ARMS[arm]["env"])


def estimate(r: dict, arm: str) -> int:
    """Tokens for one replayed debate: round-1 prompts built for real, later
    rounds ≈ round 1 + the opponent's turn; plus output allowances."""
    from argos.nodes.debate import build_turn_messages, protocol
    _apply_env(arm)
    first = protocol()["first_speaker"]
    second = "bear" if first == "bull" else "bull"
    st = initial_state(r)
    sys1, usr1 = build_turn_messages(st, first)
    fake = {"position": "buy", "confidence": 0.5, "strongest_evidence": "x" * 300,
            "rebuttal_of_opposing_view": "x" * 300, "reasoning": "x" * 1200, "evidence_summary": "x" * 300}
    st2 = dict(st, **{f"{first}_argument": fake},
               debate_transcript=[{"round": 1, "side": first, **fake}])
    sys2, usr2 = build_turn_messages(st2, second)
    per_round = (len(sys1) + len(usr1) + len(sys2) + len(usr2)) / CHARS_PER_TOKEN + 2 * OUT_TOKENS_DEBATER
    rounds = ARMS[arm]["rounds"]
    later = (len(sys1) + len(usr1) + 2200 + len(sys2) + len(usr2)) / CHARS_PER_TOKEN + 2 * OUT_TOKENS_DEBATER
    judge = 1500 / CHARS_PER_TOKEN + 3 * 600 / CHARS_PER_TOKEN + OUT_TOKENS_JUDGE
    return int(per_round + (rounds - 1) * later + judge)


# ── run ─────────────────────────────────────────────────────────────────────

def _git_sha() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=REPO,
                                       text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def _done(path: Path) -> set[tuple]:
    if not path.exists():
        return set()
    out = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            x = json.loads(line)
            if not x.get("error"):
                out.add((x["ticker"], x["date"]))
    return out


def _tok(snap: dict) -> int:
    return sum(v.get("total_tokens", 0) for v in snap.values())


def replay_one(r: dict, arm: str) -> dict:
    """Run one debate + judge. Never retried: an error is journalled as-is."""
    from argos.nodes.debate import debate_turn, protocol
    from argos.nodes.judge import judge_node
    from argos.token_usage import snapshot, start_decision
    _apply_env(arm)
    proto = protocol()
    first = proto["first_speaker"]
    order = (first, "bear" if first == "bull" else "bull")
    st = initial_state(r)
    calls = []
    start_decision()
    rec: dict = {"arm": arm, "protocol": proto, "rounds": ARMS[arm]["rounds"], "move_size": st["move_size"],
                 "ticker": r["ticker"], "date": r["date"],
                 "source": {"argos_version": r.get("argos_version"),
                            "original_judge": {k: (r.get("judge_verdict") or {}).get(k)
                                               for k in ("winner", "winner_side", "confidence")},
                            "original_confidence": {s: (r["debate"].get(s) or {}).get("confidence")
                                                    for s in ("bull", "bear")}}}
    for rnd in range(1, ARMS[arm]["rounds"] + 1):
        for side in order:
            before = _tok(snapshot())
            t0 = time.time()
            out = debate_turn(st, side)
            errs = out.pop("errors", None)
            st.update(out)
            p = (st.get("analyst_prompts") or {}).get(side) or {}
            calls.append({"round": rnd, "side": side, "system": p.get("system"), "user": p.get("user"),
                          "output": out.get(f"{side}_argument"), "tokens": _tok(snapshot()) - before,
                          "duration_s": round(time.time() - t0, 2)})
            if errs or not out.get(f"{side}_argument"):
                rec.update(calls=calls, error=(errs or ["no argument"])[0][:500], tokens=snapshot())
                return rec
    t0 = time.time()
    j = judge_node(st)
    jp = (j.get("analyst_prompts") or {}).get("judge") or {}
    rec["judge"] = {"system": jp.get("system"), "user": jp.get("user"), "mapping": jp.get("anonymization"),
                    "verdict": j.get("judge_verdict"), "duration_s": round(time.time() - t0, 2)}
    if not j.get("judge_verdict"):
        rec["error"] = ((j.get("errors") or ["judge returned no verdict"])[0])[:500]
    rec.update(calls=calls, debate_transcript=st["debate_transcript"], evidence_card=st.get("evidence_card"),
               debate={"bull": st.get("bull_argument"), "bear": st.get("bear_argument")},
               tokens=snapshot())
    return rec


def run(arm: str, debates: list[dict]) -> dict:
    from argos.budget import remaining_today
    from argos.model_router import token_config
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    path = LOG_DIR / f"{arm}.jsonl"
    done = _done(path)
    stats = Counter()
    sha = _git_sha()
    for r in debates:
        if (r["ticker"], r["date"]) in done:
            stats["skipped_done"] += 1
            continue
        est = estimate(r, arm)
        rem = remaining_today()
        if rem is not None and rem < est:
            print(f"budget: {rem} tokens left today < ~{est} for the next debate — stopping "
                  f"(re-run the same command to resume)")
            stats["stopped_budget"] = 1
            break
        t0 = time.time()
        rec = replay_one(r, arm)
        rec.update(estimate_tokens=est, argos_version=sha, token_config=token_config(),
                   env={k: os.environ.get(k) for k in (*FORCED_ENV, *_BASE, "GEMINI_THINKING", "DAILY_TOKEN_BUDGET")},
                   duration_s=round(time.time() - t0, 2),
                   at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, default=str) + "\n")
        stats["error" if rec.get("error") else "ok"] += 1
        tot = _tok(rec.get("tokens") or {})
        conf = {t["side"]: t["confidence"] for t in rec.get("debate_transcript") or [] if t["round"] == rec["rounds"]}
        print(f"{arm} {r['ticker']:5s} {r['date']}  bull {conf.get('bull', '—')}  bear {conf.get('bear', '—')}  "
              f"judge → {((rec.get('judge') or {}).get('verdict') or {}).get('winner_side', 'ERROR')}  "
              f"({tot:,} tok vs est {est:,}, {rec['duration_s']}s)"
              + (f"  ERROR {rec['error'][:120]}" if rec.get("error") else ""), flush=True)
    return dict(stats)


# ── report (run health + headline stats; paired comparisons live in
#    scripts/compare_debate_arms.py) ─────────────────────────────────────────

def load(arm: str) -> list[dict]:
    path = LOG_DIR / f"{arm}.jsonl"
    if not path.exists():
        return []
    latest = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            x = json.loads(line)
            latest[(x["ticker"], x["date"])] = x          # a resumed date supersedes its error row
    return list(latest.values())


def models_answered(recs: list[dict]) -> Counter:
    c = Counter()
    for x in recs:
        for k, v in (x.get("tokens") or {}).items():
            c[k.split("/", 1)[1] if "/" in k else k] += v.get("calls", 0)
    return c


def report(arm: str) -> str:
    recs = load(arm)
    ok = [x for x in recs if not x.get("error")]
    L = [f"# Debate replay — arm {arm}", "",
         f"{ARMS[arm]['question']}. Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')} "
         f"by `scripts/replay_debate.py`. Journal: `logs/experiments/{arm}.jsonl`.", "",
         f"Protocol env: `{json.dumps(ARMS[arm]['env'])}` · rounds {ARMS[arm]['rounds']} · forced `{json.dumps(FORCED_ENV)}`",
         "", "## Run health", "",
         f"- debates: {len(recs)} ({len(ok)} ok, {len(recs) - len(ok)} error)"]
    for x in recs:
        if x.get("error"):
            L.append(f"  - {x['ticker']} {x['date']}: {x['error'][:160]}")
    m = models_answered(recs)
    L.append(f"- answering models (calls): {dict(m)}" + ("  ⚠ more than one model" if len(m) > 1 else ""))
    tot = [_tok(x.get("tokens") or {}) for x in ok]
    est = [x.get("estimate_tokens") or 0 for x in ok]
    if tot:
        L.append(f"- tokens: {sum(tot):,} total, {sum(tot) / len(tot):,.0f} per debate "
                 f"(estimate {sum(est) / len(est):,.0f}; actual/estimate {sum(tot) / max(1, sum(est)):.2f})")
    if ok:
        last = [{t["side"]: t for t in x["debate_transcript"] if t["round"] == x["rounds"]} for x in ok]
        gaps = [d["bull"]["confidence"] - d["bear"]["confidence"] for d in last if "bull" in d and "bear" in d]
        bull_more = sum(1 for g in gaps if g > 0)
        flips = sum(1 for x in ok for t in x["debate_transcript"]
                    if t["position"] != ("buy" if t["side"] == "bull" else "sell"))
        js = [((x.get("judge") or {}).get("verdict") or {}) for x in ok]
        bull_wins = sum(1 for v in js if v.get("winner_side") == "bull")
        a_wins = sum(1 for v in js if v.get("winner") == "A")
        L += ["", "## Headline (unpaired; n is small at pilot size)", "",
              "| metric | value |", "|---|---|",
              f"| bull more confident (final round) | {bull_more}/{len(gaps)} |",
              f"| mean bull − bear confidence | {sum(gaps) / len(gaps):+.3f} |",
              f"| debaters arguing against their side | {flips} turns |",
              f"| judge picks bull | {bull_wins}/{len(js)} |",
              f"| judge picks Argument A (first listed) | {a_wins}/{len(js)} |"]
        sups = [t["support"] for x in ok for t in x["debate_transcript"] if "support" in t]     # override arms
        if sups:
            leans = [s["mean_lean_pts"] for s in sups if s.get("mean_lean_pts") is not None]
            L += [f"| turns with no valid cited line | {sum(1 for s in sups if s['unsupported'])}/{len(sups)} |",
                  f"| mean lean of the cited lines toward the side, points | "
                  + (f"{sum(leans) / len(leans):+.1f} ({len(leans)} turns) |" if leans else "none scored |")]
        by_t = {}
        for x, d in zip(ok, last):
            if "bull" in d and "bear" in d:
                by_t.setdefault(x["ticker"], []).append(d["bull"]["confidence"] - d["bear"]["confidence"])
        L += ["", "| ticker | n | mean bull − bear |", "|---|---:|---:|"]
        for t in TICKERS:
            if t in by_t:
                L.append(f"| {t} | {len(by_t[t])} | {sum(by_t[t]) / len(by_t[t]):+.3f} |")
    L.append("")
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    md = "\n".join(L)
    (REPORT_DIR / f"{arm}.md").write_text(md, encoding="utf-8")
    return md


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", choices=sorted(ARMS))
    ap.add_argument("--universe", default="nasdaq_focus")
    ap.add_argument("--n-per-ticker", type=int, default=2)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--plan", action="store_true", help="estimate only; make no calls")
    ap.add_argument("--report", metavar="ARM", choices=sorted(ARMS), help="report only")
    a = ap.parse_args(argv)
    if a.report:
        print(report(a.report))
        return 0
    if not a.arm:
        ap.error("--arm is required")
    from dotenv import load_dotenv
    load_dotenv(REPO / ".env", override=True)
    _apply_env(a.arm)
    from argos.budget import remaining_today
    from argos.model_router import get_model_config
    debates = select(a.universe, a.n_per_ticker, a.seed, skip=ARMS[a.arm].get("skip", 0))
    done = _done(LOG_DIR / f"{a.arm}.jsonl")
    todo = [r for r in debates if (r["ticker"], r["date"]) not in done]
    est = sum(estimate(r, a.arm) for r in todo)
    calls = len(todo) * (2 * ARMS[a.arm]["rounds"] + 1)
    models = {ag: (lambda c: f"{c.provider}/{c.model_name} (+{len(c.fallbacks)} same-model keys)")(get_model_config(ag))
              for ag in ("bull", "bear", "judge")}
    print(f"arm {a.arm}: {ARMS[a.arm]['question']}")
    print(f"plan: {len(debates)} debates ({len(done & {(r['ticker'], r['date']) for r in debates})} already done) → "
          f"{len(todo)} to run, {calls} LLM calls, est ~{est:,} tokens · budget left today {remaining_today()}")
    print(f"models (pinned): {models}")
    print("dates:", ", ".join(f"{r['ticker']} {r['date']}" for r in debates))
    if a.plan:
        return 0
    print(json.dumps(run(a.arm, debates)))
    print(report(a.arm))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
