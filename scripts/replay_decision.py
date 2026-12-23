"""Replay the decision layer (risk manager + portfolio manager) on journalled
evidence under the decision-fix arms of docs/plan/2026-12-08_decision_autopsy_plan.md.

Evidence is FIXED per decision: analyst signals, Kronos forecast, the
multi-horizon forecast, the debate and the judge verdict all come from the
journal. Only the risk rules (deterministic) and the PM call are re-run, so
arms differ only in the decision layer and are compared pair-wise on the
same dates.

Arms (switches in argos/desk_arms.py):
  L0  legacy, re-sampled                         run-to-run noise of the PM itself
  F0  PM_ACTIONS=long_short                      a bearish read can become a short
  F01 F0 + RISK_VETO_SCOPE=hard                  soft risk votes become advisory
  F013h F013 + RISK_HOLD=horizon                plan hold = decision horizon (earnings veto)
  F013 F01 + PM_BANDS=default_swing,             PM sees the trader's bands and gives zone
       PM_DECISION_RULE=zone_bayes               probabilities; the action is the expected-score
                                                 argmax. The PM's own action is journalled too,
                                                 so this one call also scores "F013-llm".
Forced: EXPERIMENT_PIN_MODELS=1, LLM_CACHE_ENABLED=0 (fresh samples), AGENT_MEMO=0.

  python scripts/replay_decision.py --root logs/decisions/rklb_luna_head_kbase --name rklb_kbase --arms L0,F0,F01,F013 --plan
  python scripts/replay_decision.py --root ... --name rklb_kbase --arms L0,F0,F01,F013
  python scripts/replay_decision.py --name rklb_kbase --report
Journal: logs/replay_decision/<name>/<arm>.jsonl (exact PM prompt, output, risk verdict, tokens).
Report:  reports/replay_decision/<name>/summary.{md,json}
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from math import comb
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

ARMS = {
    "L0": {},
    "F0": {"PM_ACTIONS": "long_short"},
    "F01": {"PM_ACTIONS": "long_short", "RISK_VETO_SCOPE": "hard"},
    "F013": {"PM_ACTIONS": "long_short", "RISK_VETO_SCOPE": "hard",
             "PM_BANDS": "default_swing", "PM_DECISION_RULE": "zone_bayes"},
    "F013h": {"PM_ACTIONS": "long_short", "RISK_VETO_SCOPE": "hard", "RISK_HOLD": "horizon",
              "PM_BANDS": "default_swing", "PM_DECISION_RULE": "zone_bayes"},
    # "F013h-llm" as its own arm: same switches, the PM's action is final.
    # Pre-registered for CRWD in docs/plan Part I.
    "F3h": {"PM_ACTIONS": "long_short", "RISK_VETO_SCOPE": "hard", "RISK_HOLD": "horizon",
            "PM_BANDS": "default_swing", "PM_DECISION_RULE": "llm"},
    # DESK_STYLE=trader (2026-12-12): flags shrink size, never zero; HOLD only when
    # neither side has a positive expected return after 0.10% cost.
    "T0": {"DESK_STYLE": "trader", "TRADER_PM": "prior"},   # no LLM, move-size prior decides
    "T1": {"DESK_STYLE": "trader", "TRADER_PM": "llm"},     # LLM PM moves the prior on committee evidence
}
ARM_KEYS = ("PM_ACTIONS", "RISK_VETO_SCOPE", "RISK_HOLD", "PM_BANDS", "PM_DECISION_RULE",
            "DESK_STYLE", "TRADER_PM", "PM_ZONE_PRIOR")
COST_PCT = 0.10
FORCED_ENV = {"EXPERIMENT_PIN_MODELS": "1", "LLM_CACHE_ENABLED": "0", "AGENT_MEMO": "0"}
LOG_ROOT = REPO / "logs" / "replay_decision"
REPORT_ROOT = REPO / "reports" / "replay_decision"
EST_TOKENS_PM = 9000  # measured PM call on Luna ≈ 6-8k in + ~1.5k out (incl. reasoning)


def _last(path: Path) -> dict | None:
    last = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            last = json.loads(line)
    return last


def journals(root: Path) -> list[dict]:
    out = []
    for tdir in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("_")):
        for f in sorted(tdir.glob(f"{tdir.name}_*.jsonl")):
            r = _last(f)
            if r and r.get("final_decision") and r.get("judge_verdict"):
                out.append(r)
    return out


def state_from(r: dict) -> dict:
    a = r.get("analyst_signals") or {}
    db = r.get("debate") or {}
    return {
        "ticker": r["ticker"], "as_of_date": r["date"],
        "holding_mode": "entry", "horizon_days": (r.get("run_config") or {}).get("horizon_days") or 5,
        "fundamentals_signal": a.get("fundamentals"), "sentiment_signal": a.get("sentiment"),
        "technicals_signal": a.get("technicals"), "kronos_forecast": r.get("kronos_forecast"),
        "multi_horizon_forecast": r.get("multi_horizon_forecast"),
        "bull_argument": db.get("bull"), "bear_argument": db.get("bear"),
        "debate_transcript": r.get("debate_transcript") or [], "judge_verdict": r.get("judge_verdict"),
        "portfolio_state": r.get("portfolio_state") or {}, "analyst_prompts": {}, "errors": [],
    }


def _apply(arm: str) -> None:
    for k in ARM_KEYS:
        os.environ.pop(k, None)
    os.environ.update(FORCED_ENV)
    os.environ.update(ARMS[arm])


def _sha() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, text=True,
                                       stderr=subprocess.DEVNULL).strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def _done(path: Path) -> set:
    if not path.exists():
        return set()
    return {(x["ticker"], x["date"]) for x in (json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip())
            if not x.get("error")}


def replay_one(r: dict, arm: str) -> dict:
    from argos.nodes.portfolio_manager import portfolio_manager_node, veto_short_circuit
    from argos.nodes.risk_manager import risk_manager_node
    from argos.token_usage import snapshot, start_decision
    from argos.desk_arms import arm_signature
    _apply(arm)
    st = state_from(r)
    start_decision()
    rec = {"arm": arm, "arm_signature": arm_signature(), "ticker": r["ticker"], "date": r["date"],
           "source": {"argos_version": r.get("argos_version"),
                      "action": r["final_decision"].get("action"),
                      "risk_veto": (r.get("risk_verdict") or {}).get("veto"),
                      "kronos_model": (r.get("kronos_forecast") or {}).get("kronos_model")}}
    rv = risk_manager_node(st)
    st.update({k: v for k, v in rv.items() if k != "errors"})
    rec["risk_verdict"] = st.get("risk_verdict")
    if rv.get("errors") or not st.get("risk_verdict"):
        rec["error"] = (rv.get("errors") or ["risk returned nothing"])[0][:500]
        return rec
    if st["risk_verdict"].get("veto"):
        out = veto_short_circuit(st)
        rec["vetoed"] = True
    else:
        out = portfolio_manager_node(st)
    rec["final_decision"] = out.get("final_decision")
    rec["pm_prompt"] = (out.get("analyst_prompts") or {}).get("portfolio_manager")
    if out.get("errors"):
        rec["error"] = out["errors"][0][:500]
    rec["tokens"] = snapshot()
    return rec


def run(root: Path, name: str, arms: list[str], plan: bool) -> None:
    from argos.budget import remaining_today
    from argos.model_router import token_config
    recs = journals(root)
    print(f"{len(recs)} journalled decisions in {root}; arms {arms}; "
          f"≤ {len(recs) * len(arms)} PM calls ≈ {len(recs) * len(arms) * EST_TOKENS_PM:,} tokens (upper bound, vetoed dates cost 0)")
    if plan:
        return
    out_dir = LOG_ROOT / name
    out_dir.mkdir(parents=True, exist_ok=True)
    sha = _sha()
    for arm in arms:
        path = out_dir / f"{arm}.jsonl"
        done = _done(path)
        for r in recs:
            if (r["ticker"], r["date"]) in done:
                continue
            rem = remaining_today()
            if rem is not None and rem < EST_TOKENS_PM:
                print(f"budget: {rem} tokens left today — stopping (re-run to resume)")
                return
            t0 = time.time()
            rec = replay_one(r, arm)
            rec.update(argos_version=sha, token_config=token_config(), duration_s=round(time.time() - t0, 2),
                       at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
            with path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, default=str) + "\n")
            fd = rec.get("final_decision") or {}
            tr = fd.get("decision_trace") or {}
            tok = sum(v.get("total_tokens", 0) for v in (rec.get("tokens") or {}).values())
            print(f"{arm:5s} {r['ticker']} {r['date']}  orig {rec['source']['action']:4s} -> {fd.get('action', 'ERR'):4s}"
                  + (f" (llm {tr.get('action_llm')})" if tr else "")
                  + ("  VETO" if rec.get("vetoed") else "")
                  + f"  {tok:,} tok {rec['duration_s']}s" + (f"  ERROR {rec['error'][:100]}" if rec.get("error") else ""),
                  flush=True)


def _mcnemar(a: list[bool], b: list[bool]) -> dict:
    """Exact two-sided McNemar on paired correctness."""
    n01 = sum(1 for x, y in zip(a, b) if not x and y)
    n10 = sum(1 for x, y in zip(a, b) if x and not y)
    n = n01 + n10
    p = min(1.0, 2 * sum(comb(n, k) for k in range(0, min(n01, n10) + 1)) / 2 ** n) if n else 1.0
    return {"b_better": n01, "a_better": n10, "p_exact": round(p, 4)}


def report(name: str) -> None:
    from argos.eval.desk_metric import bands, baselines, correct, load_profile, label, score, scorecard, scorecard_md
    from decision_forensics import load_prices
    bd = bands(load_profile("default_swing"))
    arms = {}
    for f in sorted((LOG_ROOT / name).glob("*.jsonl")):
        rows = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
        last = {}
        for x in rows:
            last[(x["ticker"], x["date"])] = x
        arms[f.stem] = last
    if not arms:
        print("no replay journals")
        return
    keys = sorted(set.intersection(*(set(v) for v in arms.values())))
    # policies: original journal, every arm, plus the LLM's own action inside F013
    pol = {"original": {k: next(iter(arms.values()))[k]["source"]["action"] for k in keys}}
    for a, recs in arms.items():
        pol[a] = {k: ((recs[k].get("final_decision") or {}).get("action") or "hold").lower() for k in keys}
        if any(((recs[k].get("final_decision") or {}).get("decision_trace") or {}).get("action_llm") for k in keys):
            pol[f"{a}-llm"] = {k: (((recs[k].get("final_decision") or {}).get("decision_trace") or {}).get("action_llm")
                                   or pol[a][k]) for k in keys}
    prices = {}
    zones = {h: {} for h in ("1d", "1w", "1m")}
    rets = {h: {} for h in zones}
    for t, d in keys:
        if t not in prices:
            prices[t] = load_prices(t)
        for h in zones:
            lab = label(prices[t], d, bd[h])
            zones[h][(t, d)], rets[h][(t, d)] = lab["zone"], lab["r_pct"]
    md = [f"# Decision-layer replay: {name}", "",
          f"{len(keys)} decisions with every arm present. Evidence (analysts, Kronos, debate, judge) fixed from the journals; "
          "risk rules + PM re-run. Profile default_swing, soft gray. Preliminary while n < 30.", ""]
    summary = {"n": len(keys), "horizons": {}}
    for h in ("1d", "1w", "1m"):
        ks = [k for k in keys if zones[h][k]]
        if not ks:
            continue
        z = [zones[h][k] for k in ks]
        md += [f"## {h} (n={len(ks)}; zones UP {z.count('UP')} · GRAY+ {z.count('GRAY+')} · FLAT {z.count('FLAT')} · "
               f"GRAY- {z.count('GRAY-')} · DOWN {z.count('DOWN')})", "",
               "| policy | soft acc [95% CI] | macro-F1 | UP capture | DOWN capture | wrong-way | missed big | B/H/S | McNemar vs original |",
               "|---|---|---:|---:|---:|---:|---:|---|---|"]
        summary["horizons"][h] = {}
        cards = {}
        base_ok = [correct(pol["original"][k], zones[h][k]) for k in ks]
        for p, acts in pol.items():
            a = [acts[k] for k in ks]
            s = score(a, z)
            ok = [correct(acts[k], zones[h][k]) for k in ks]
            mc = _mcnemar(base_ok, ok) if p != "original" else None
            cards[p] = scorecard(a, [rets[h][k] for k in ks], bd[h], dates=[k[1] for k in ks])
            assert abs(cards[p]["accuracy"] - s["accuracy"]) < 1e-9, "scorecard disagrees with score()"
            summary["horizons"][h][p] = {**s, "mcnemar_vs_original": mc, "scorecard": cards[p]}
            md.append(f"| {p} | {s['accuracy']*100:.0f} [{s['accuracy_ci95'][0]*100:.0f}–{s['accuracy_ci95'][1]*100:.0f}] | "
                      f"{s['macro_f1']:.2f} | {(s['up_capture'] or 0)*100:.0f}% | {(s['down_capture'] or 0)*100:.0f}% | "
                      f"{s['wrong_way']} | {s['missed_big_moves']} | {s['mix']['buy']}/{s['mix']['hold']}/{s['mix']['sell']} | "
                      + (f"+{mc['b_better']}/−{mc['a_better']}, p={mc['p_exact']}" if mc else "—") + " |")
        b = baselines(z, score(list(pol["original"][k] for k in ks), z)["mix"])
        md.append(f"| always-HOLD / BUY / SELL | {b['always_hold']['accuracy']*100:.0f} / {b['always_buy']['accuracy']*100:.0f} / "
                  f"{b['always_sell']['accuracy']*100:.0f} | | | | | | | |")
        md += ["", "Decision scorecard (gross returns, whole dates resampled; a share needs 5 trades before a percentage is shown):", ""]
        md += scorecard_md(cards)
        md += ["", f"Money view ({h}): realized move per trade net of {COST_PCT}% round-trip cost; "
               "sized P&L = sum of size x net move, % of equity (replayed arms only; the original journals' sizes are not replayed):", "",
               "| policy | trades | direction right | mean net move per trade | sized P&L % of equity |", "|---|---:|---:|---:|---:|"]
        for p, acts in pol.items():
            recs = arms.get(p)
            tr = [k for k in ks if acts[k] in ("buy", "sell")]
            net = [(rets[h][k] if acts[k] == "buy" else -rets[h][k]) - COST_PCT for k in tr]
            pnl = (f"{sum(float((recs[k].get('final_decision') or {}).get('position_size') or 0) * x for k, x in zip(tr, net)):+.2f}"
                   if recs and not p.endswith("-llm") else "—")
            md.append(f"| {p} | {len(tr)} | {sum(x + COST_PCT > 0 for x in net)} | "
                      + (f"{sum(net) / len(net):+.2f}%" if net else "—") + f" | {pnl} |")
        md.append("")
    out = REPORT_ROOT / name
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.md").write_text("\n".join(md), encoding="utf-8")
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=float), encoding="utf-8")
    print("\n".join(md))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root")
    ap.add_argument("--name", required=True)
    ap.add_argument("--arms", default="L0,F0,F01,F013")
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()
    from dotenv import load_dotenv
    load_dotenv(REPO / ".env", override=False)
    if args.report:
        report(args.name)
        return
    arms = [a.strip() for a in args.arms.split(",") if a.strip()]
    bad = [a for a in arms if a not in ARMS]
    if bad or not args.root:
        sys.exit(f"unknown arms {bad} or missing --root")
    run(Path(args.root), args.name, arms, args.plan)


if __name__ == "__main__":
    main()
