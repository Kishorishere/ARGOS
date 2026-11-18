/* Events band — live triggers for one ticker. Rendered between the chart
   and the four analyst panels on the Ticker page.

   Design: silent when nothing fires (per the "80% oracle" pattern in
   scripts/event_alerts.py). When a trigger does fire, every column needs
   to fit in one row with enough detail that a trader doesn't have to
   expand it: direction + kind + magnitude + the exact rule.

   The Edge Gate does NOT yet read these triggers (that A/B lives in
   Phase D). This band is observational — a lens, not a controller. */

import type { Trigger } from "../types/snapshot";
import { Chip, Empty, Panel } from "./ui";

/* Controlled: the Ticker page fetches triggers once and shares them with
   the earnings banner above the chart. `triggers === null` = loading. */
export default function EventsBand({
  ticker,
  triggers,
  err,
}: {
  ticker: string;
  triggers: Trigger[] | null;
  err: string | null;
}) {
  return (
    <Panel
      title={`${ticker} · events`}
      right={
        <div className="flex items-center gap-2">
          <Chip tone="data">Phase B · observational</Chip>
          <span className="inline-block min-w-[64px] text-right">
            <Chip tone={triggers && triggers.length ? "amber" : "neutral"}>
              {triggers ? `${triggers.length} fired` : "…"}
            </Chip>
          </span>
        </div>
      }
    >
      <div className="min-h-[76px] px-3 py-3">
        {err && <div className="text-[11px] text-bear">{err}</div>}
        {!triggers && !err && <div className="h-[44px] animate-pulse bg-panel-2/60" aria-label="scanning triggers" />}
        {triggers && triggers.length === 0 && (
          <Empty>no triggers fired for this ticker today — the loop would stay silent.</Empty>
        )}
        {triggers && triggers.length > 0 && (
          <ul className="space-y-1.5">
            {triggers.map((t, i) => (
              <li
                key={`${t.kind}-${i}`}
                className="flex items-center gap-2 border border-hairline bg-panel-2/60 px-2 py-1.5 text-[12px]"
              >
                <TriggerDirectionChip t={t} />
                {t.severity && <SeverityChip severity={t.severity} />}
                <span className="text-dim uppercase tracking-widest text-[10px]">{t.source}</span>
                <span className="text-ink">{t.kind}</span>
                <span className="text-faint">·</span>
                <span className="text-dim">{t.detail}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Panel>
  );
}

function TriggerDirectionChip({ t }: { t: Trigger }) {
  const tone: "bull" | "bear" | "amber" | "neutral" =
    t.direction === "bullish" ? "bull" : t.direction === "bearish" ? "bear" : "amber";
  return <Chip tone={tone}>{t.direction}</Chip>;
}

function SeverityChip({ severity }: { severity: "low" | "medium" | "high" }) {
  const tone: "bear" | "amber" | "neutral" = severity === "high" ? "bear" : severity === "medium" ? "amber" : "neutral";
  return <Chip tone={tone}>{severity} impact</Chip>;
}
