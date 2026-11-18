/* Today's cumulative live-committee cost, rendered as a small chip in
   the app header. Polls every 60s so the user sees the meter tick as
   they fire Analyze buttons, without being a bandwidth hog. */

import { useEffect, useState } from "react";
import { api } from "../lib/api";
import type { CostTodayResponse } from "../types/snapshot";
import { Chip } from "./ui";

const POLL_MS = 60_000;

export default function CostChip() {
  const [cost, setCost] = useState<CostTodayResponse | null>(null);

  useEffect(() => {
    let alive = true;
    const pull = () => api.costToday().then((c) => alive && setCost(c)).catch(() => {});
    pull();
    const h = window.setInterval(pull, POLL_MS);
    return () => {
      alive = false;
      window.clearInterval(h);
    };
  }, []);

  const fmtK = (n: number) => (n >= 1000 ? `${Math.round(n / 1000)}k` : String(n));
  // Fixed min-width so the header doesn't shift when the numbers change.
  if (!cost) {
    return (
      <span className="inline-block min-w-[220px] text-right">
        <Chip tone="neutral">cost today: …</Chip>
      </span>
    );
  }
  const budget = cost.budget_tokens;
  const used = cost.total_tokens;
  const frac = budget ? used / budget : null;
  const tone: "bull" | "amber" | "bear" | "neutral" =
    frac != null
      ? frac < 0.6 ? "neutral" : frac < 0.9 ? "amber" : "bear"
      : cost.usd_estimate < 0.5 ? "neutral" : cost.usd_estimate < 2 ? "amber" : "bear";
  return (
    <span className="inline-block min-w-[220px] text-right tabular-nums">
      <Chip tone={tone}>
        today {budget ? `${fmtK(used)}/${fmtK(budget)} tok` : `${used.toLocaleString()} tok`} · $
        {cost.usd_estimate.toFixed(2)} · {cost.n_records} runs
      </Chip>
    </span>
  );
}
