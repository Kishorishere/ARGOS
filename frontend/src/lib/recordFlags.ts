/* Small derived flags read off a journal record by several views. */
import type { JournalRecord } from "../types/record";

/** True when the deterministic pre-gate stopped the run before any LLM call. */
export function isPregateSkip(r: JournalRecord | null | undefined): boolean {
  const g = r?.gate_verdict;
  return !!g && g.proceed === false && g.source === "pregate";
}

export function pregateReasons(r: JournalRecord | null | undefined): string[] {
  const g = r?.gate_verdict;
  if (!g) return [];
  if (Array.isArray(g.reasons) && g.reasons.length) return g.reasons.map(String);
  if (g.reasoning) return [String(g.reasoning)];
  return [];
}

/** First "kronos_unavailable: ..." error, if the forecast service was down. */
export function kronosOffline(r: JournalRecord | null | undefined): string | null {
  const hit = (r?.errors ?? []).find((e) => typeof e === "string" && e.startsWith("kronos_unavailable"));
  return hit ?? null;
}

export function totalTokens(r: JournalRecord | null | undefined): number | null {
  const t = r?.token_usage?.totals?.total_tokens;
  return typeof t === "number" ? t : null;
}
