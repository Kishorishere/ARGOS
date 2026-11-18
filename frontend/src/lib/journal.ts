import type { DecisionRow } from "../types/snapshot";

/* Derive the market segment for /api/journals/{market}/{ticker}/{date}
   from a journal_path produced by /api/decisions. The journal_path shape
   depends on which namespace the decision lives in:
     logs/decisions/nasdaq_focus/{TICKER}/{TICKER}_{DATE}.jsonl       → "nasdaq"
     logs/decisions/live/{market}/{TICKER}/{TICKER}_{DATE}.jsonl      → that market
     logs/decisions/{TICKER}_{DATE}.jsonl                              → "legacy"
   This mapping is replicated in server/services/journal_reader.py; if
   either changes, change both. */
export function marketForDecision(d: DecisionRow): string {
  const parts = d.journal_path.split(/[\\/]/);
  // live / wf / paper all share the shape logs/decisions/<NS>/<MARKET>/<TICKER>/...
  if (d.source === "live" || d.source === "walk_forward" || d.source === "paper") {
    return parts[2] ?? "nasdaq";
  }
  if (parts[2] === "nasdaq_focus") return "nasdaq";
  return "legacy";
}
