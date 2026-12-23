"""Monthly ranked book (zero tokens): print and journal it, or score past books.

    python scripts/run_ranked_book.py --as-of 2026-12-07 [--universe all|main|mid]
    python scripts/run_ranked_book.py --history 2025-01-01 2026-12-31
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from argos.learn import ranker  # noqa: E402

LOG = REPO / "logs" / "books"


def _sha() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, text=True).strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def show_book(as_of: str, universe: str) -> None:
    b = ranker.book(as_of, universe=universe)
    if b is None:
        sys.exit(f"no ranker scores within {ranker.MAX_AGE_DAYS} days of {as_of}: refresh the panels and rank_table.py")
    b.update(argos_version=_sha(), at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    LOG.mkdir(parents=True, exist_ok=True)
    path = LOG / f"{universe}_{b['as_of']}.json"
    path.write_text(json.dumps(b, indent=1), encoding="utf-8")
    print(f"# Ranked book {b['as_of']} ({universe}, {b['n']} stocks ranked, top/bottom {b['frac']:.0%})\n")
    print(b["evidence"] + "\n")
    print(f"| long | rank of {b['n']} | | short | rank of {b['n']} |\n|---|---:|---|---|---:|")
    for i, (lg, sh) in enumerate(zip(b["long"], b["short"])):
        print(f"| {lg['ticker']} | {i + 1} | | {sh['ticker']} | {b['n'] - i} |")
    print(f"\njournal: {path.relative_to(REPO)}")


def show_history(start: str, end: str) -> None:
    print(f"# Monthly books {start}..{end}, net of {ranker.COST_PCT}% per spread\n")
    print("| universe | months | mean net % per month | months positive |\n|---|---:|---:|---:|")
    for u in ("all", "main", "mid"):
        h = ranker.history(start, end, universe=u)
        if h["n"]:
            print(f"| {u} | {h['n']} | {h['mean_net']:+.2f} | {h['share_positive']:.0%} |")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--as-of")
    # mid = the universe the ranker never trained on (the replicated result); all = one ranking across both
    # universes, which measured weaker (+0.39%/month 2016-2026 vs +0.90 main, +1.00 mid), so it is not the default
    ap.add_argument("--universe", default="mid", choices=("all", "main", "mid"))
    ap.add_argument("--history", nargs=2, metavar=("START", "END"))
    a = ap.parse_args()
    if a.history:
        show_history(*a.history)
    if a.as_of:
        show_book(a.as_of, a.universe)
    if not (a.history or a.as_of):
        ap.error("give --as-of or --history")
