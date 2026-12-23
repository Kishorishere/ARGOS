"""Does the fundamentals analyst misread signed YoY on negative values, and
does FUND_YOY_EXPLICIT fix it? Re-runs ONLY the fundamentals node on journalled
dates under two arms (legacy wording re-sampled, explicit wording), cache off,
pinned model, and journals every prompt + output.

A "misread" = the reasoning says net income / EPS / losses worsened (worsen,
deteriorat, widen, deepen) while the filing shows the loss NARROWED
(current and year-ago both negative, current > year-ago).

  python scripts/diagnostics/fund_yoy_check.py --root logs/decisions/rklb_luna_head_kbase --name rklb
Writes logs/diagnostics/fund_yoy/<name>.jsonl and prints the table.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

WORSE = re.compile(r"(net income|eps|loss|losses|earnings)[^.]{0,60}(worsen|deteriorat|widen|deepen)|"
                   r"(worsen|deteriorat|widen|deepen)[^.]{0,40}(net income|eps|loss|losses|earnings)", re.I)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--name", required=True)
    args = ap.parse_args()
    from dotenv import load_dotenv
    load_dotenv(REPO / ".env", override=False)
    os.environ.update({"EXPERIMENT_PIN_MODELS": "1", "LLM_CACHE_ENABLED": "0", "AGENT_MEMO": "0"})
    from argos.fundamentals.us_xbrl import point_in_time_fundamentals
    from argos.nodes.fundamentals import fundamentals_node
    from argos.token_usage import start_decision

    out = REPO / "logs" / "diagnostics" / "fund_yoy" / f"{args.name}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        done = {(x["arm"], x["date"]) for x in map(json.loads, out.read_text(encoding="utf-8").splitlines()) if x.get("signal")}
    dates = []
    for t in sorted(p for p in Path(args.root).iterdir() if p.is_dir() and not p.name.startswith("_")):
        dates += [(t.name, f.stem.split("_")[1]) for f in sorted(t.glob("*.jsonl"))]
    for arm, flag in (("legacy", "0"), ("explicit", "1")):
        os.environ["FUND_YOY_EXPLICIT"] = flag
        for t, d in dates:
            if (arm, d) in done:
                continue
            f = point_in_time_fundamentals(t, d)
            narrowed = (f.get("net_income_q") is not None and f.get("net_income_prev_q") is not None
                        and f["net_income_q"] < 0 and f["net_income_prev_q"] < 0
                        and f["net_income_q"] > f["net_income_prev_q"])
            start_decision()  # per-decision token cap counts one call, not the whole run
            res = fundamentals_node({"ticker": t, "as_of_date": d, "analyst_prompts": {}, "errors": []})
            sig = res.get("fundamentals_signal") or {}
            reasoning = (sig.get("reasoning") or "") + " " + " ".join(sig.get("key_factors") or [])
            rec = {"arm": arm, "ticker": t, "date": d, "loss_narrowed": narrowed,
                   "says_worse": bool(WORSE.search(reasoning)), "signal": sig.get("signal"),
                   "confidence": sig.get("confidence"), "reasoning": sig.get("reasoning"),
                   "key_factors": sig.get("key_factors"),
                   "prompt": (res.get("analyst_prompts") or {}).get("fundamentals"), "errors": res.get("errors")}
            with out.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, default=str) + "\n")
            print(f"{arm:8s} {t} {d}  {str(rec['signal']):8s} {rec['confidence']}  narrowed={narrowed} says_worse={rec['says_worse']}",
                  flush=True)

    rows = [json.loads(l) for l in out.read_text(encoding="utf-8").splitlines() if l.strip()]
    print("\n| arm | n | misread (says worse while loss narrowed) | signals |\n|---|---:|---:|---|")
    for arm in ("legacy", "explicit"):
        r = [x for x in rows if x["arm"] == arm and x.get("signal")]
        nar = [x for x in r if x["loss_narrowed"]]
        print(f"| {arm} | {len(r)} | {sum(x['says_worse'] for x in nar)}/{len(nar)} | {dict(Counter(x['signal'] for x in r))} |")


if __name__ == "__main__":
    main()
