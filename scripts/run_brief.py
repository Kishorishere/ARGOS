"""Run the trader brief + alerts (zero LLM by default).

  python scripts/run_brief.py --when auto          # for Task Scheduler (every 30 min)
  python scripts/run_brief.py --when postclose --dry-run
  python scripts/run_brief.py --when now --channels telegram

`auto` delivers the pre-open brief once in 08:30–09:29 ET and the post-close
brief once after 16:15 ET on NYSE sessions (DST handled in America/New_York),
so a fixed every-30-minutes local schedule is correct all year from Nepal.
Exit code 0 even when nothing is due. Output is a plain-text brief on stdout.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

# Windows consoles default to cp1252, which cannot print "──" / "—" and made
# every log line raise UnicodeEncodeError. Force UTF-8 (replace on failure).
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

from dotenv import load_dotenv  # noqa: E402

load_dotenv(REPO_ROOT / ".env", override=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--when", default="auto", choices=["auto", "preopen", "postclose", "weekly", "now"])
    ap.add_argument("--dry-run", action="store_true", help="compute + print, send/store nothing")
    ap.add_argument("--force", action="store_true", help="run on non-session days too")
    ap.add_argument("--channels", nargs="*", choices=["telegram", "email"])
    ap.add_argument("--json", action="store_true", help="print the full JSON result")
    args = ap.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")

    if args.when == "weekly":
        from argos.review import send_weekly
        res = send_weekly(dry_run=args.dry_run, channels=args.channels)
    else:
        from argos.alerts.engine import run
        res = run(when=args.when, dry_run=args.dry_run, force=args.force, channels=args.channels)
    if args.json:
        print(json.dumps({k: v for k, v in res.items() if k != "brief"}, indent=2, default=str))
    elif res.get("ran"):
        print(res.get("message", ""))
        print(f"\n[{res.get('kind')}] alerts={res.get('n_alerts')} new={res.get('n_new')} "
              f"stored={res.get('stored')} channels={res.get('channels')} dry_run={res.get('dry_run')}")
    else:
        print(f"nothing to do: {res.get('reason')} ({res.get('now_ny')})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
