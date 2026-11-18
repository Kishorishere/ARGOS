/* Collapsed trader-facing summary of a committee run.
   Lives in the committee band immediately after a run completes.

   Shows:
   - a one-line verdict (action · confidence · horizon-or-position-context)
   - the PM's rationale paragraph
   - 3 bullets: the strongest one-liner from each of the three analysts,
     ranked by their own confidence so the loudest voice leads
   - a one-line risk status + exit plan
   - a "show full reasoning" toggle that unhides the full RecordView body

   Design: this is the view a trader actually acts on. Full RecordView
   (debate theater, kelly trace, indicator composite, etc.) is dev-grade
   detail — one click away. */

import type { FinalDecision, JournalRecord, KeyFactorSummary, RiskVerdict } from "../../types/record";
import { num, pct } from "../../lib/format";
import { Chip } from "../ui";
import { isPregateSkip, kronosOffline, pregateReasons, totalTokens } from "../../lib/recordFlags";

export type Mode = "entry" | "manage";

/** The word HOLD is ambiguous — it means "don't buy" in entry mode and
 *  "don't sell" in manage mode. Map (action, mode) to an unambiguous label
 *  the trader can read in one glance. */
export function verdictLabel(action: string | undefined | null, mode: Mode): string {
  const a = (action || "").toLowerCase();
  if (a === "buy") return "BUY";
  if (a === "sell") return "SELL";
  if (a === "hold") return mode === "manage" ? "KEEP HOLDING" : "STAND ASIDE";
  return (action || "—").toString().toUpperCase();
}

export function verdictTone(
  action: string | undefined | null,
  mode: Mode,
): "bull" | "bear" | "amber" | "data" | "neutral" {
  const a = (action || "").toLowerCase();
  if (a === "buy") return "bull";
  if (a === "sell") return "bear";
  if (a === "hold") return mode === "manage" ? "data" : "amber";
  return "data";
}

function pickTopBullets(signals: JournalRecord["analyst_signals"]): Array<{
  who: string;
  conf: number;
  factor: string;
}> {
  const rows: Array<{ who: string; conf: number; factor: string }> = [];
  const take = (who: string, sig: KeyFactorSummary | null | undefined) => {
    if (!sig) return;
    const factors = Array.isArray(sig.key_factors) ? sig.key_factors : [];
    const first = factors.find((f: unknown) => typeof f === "string" && (f as string).trim().length > 0) as
      | string
      | undefined;
    if (!first) return;
    rows.push({ who, conf: sig.confidence ?? 0, factor: first });
  };
  take("Fundamentals", signals?.fundamentals);
  take("Sentiment", signals?.sentiment);
  take("Technicals", signals?.technicals);
  // Loudest voice first; ties broken by order above.
  rows.sort((a, b) => b.conf - a.conf);
  return rows;
}

function ExitPlanLine({ d }: { d: FinalDecision }) {
  const parts: string[] = [];
  if (d.stop_loss_pct != null) parts.push(`stop ${pct(d.stop_loss_pct, 1)}`);
  if (d.take_profit_pct != null) parts.push(`target ${pct(d.take_profit_pct, 1)}`);
  if (d.trailing_stop_atr != null) parts.push(`trail ${num(d.trailing_stop_atr, 1)} ATR`);
  if (d.time_stop_bars != null) parts.push(`time-stop ${d.time_stop_bars} bars`);
  if (parts.length === 0) return <span className="text-faint italic">no exit plan</span>;
  return <span className="text-dim">{parts.join(" · ")}</span>;
}

function RiskLine({ risk }: { risk: RiskVerdict | null | undefined }) {
  if (!risk) return <span className="text-faint italic">no risk verdict</span>;
  const tone = risk.veto ? "bear" : "bull";
  const label = risk.veto ? "vetoed" : "allowed";
  return (
    <span className="flex items-center gap-2">
      <Chip tone={tone}>{label}</Chip>
      <span className="text-dim">
        max position {pct(risk.max_position_size, 0)}
        {typeof risk.veto_count === "number" && risk.veto_votes?.length
          ? ` · ${risk.veto_count}/${risk.veto_votes.length} veto votes`
          : ""}
      </span>
    </span>
  );
}

export default function SummaryCard({
  record,
  horizonLabel,
  expanded,
  onToggle,
  mode = "entry",
}: {
  record: JournalRecord;
  horizonLabel?: string | null;
  expanded: boolean;
  onToggle: () => void;
  mode?: Mode;
}) {
  const d = record.final_decision;
  const action = d?.action ?? "—";
  const conf = typeof d?.confidence === "number" ? Math.round(d.confidence * 100) : null;
  const bullets = pickTopBullets(record.analyst_signals);
  const rationale = (d?.rationale ?? "").toString().trim();
  const dissent = (d?.dissent_notes ?? "").toString().trim();
  const kronos = kronosOffline(record);
  const tokens = totalTokens(record);

  if (isPregateSkip(record)) {
    const reasons = pregateReasons(record);
    return (
      <div className="space-y-2 border border-hairline bg-panel p-3">
        <div className="flex flex-wrap items-center gap-2 text-[13px]">
          <span className="label-micro text-faint">verdict</span>
          <Chip tone={verdictTone("hold", mode)}>{verdictLabel("hold", mode)}</Chip>
          <Chip tone="neutral">pre-gate</Chip>
          {kronos && <KronosChip detail={kronos} />}
          <span className="ml-auto text-dim">0 tokens</span>
        </div>
        <div className="border-l-2 border-hairline-2 bg-panel-2 px-3 py-2 text-[12.5px] text-ink">
          Pre-gate: no notable setup — committee not convened (0 tokens).
        </div>
        {reasons.length > 0 && (
          <ul className="list-disc space-y-0.5 pl-5 text-[12px] text-dim">
            {reasons.map((r, i) => (
              <li key={i}>{r}</li>
            ))}
          </ul>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-3 border border-hairline bg-panel p-3">
      {/* One-line verdict */}
      <div className="flex flex-wrap items-center gap-2 text-[13px]">
        <span className="label-micro text-faint">verdict</span>
        <Chip tone={verdictTone(action, mode)}>{verdictLabel(action, mode)}</Chip>
        {conf != null && <span className="text-dim">{conf}% confidence</span>}
        {horizonLabel && <span className="text-dim">· {horizonLabel}</span>}
        {kronos && <KronosChip detail={kronos} />}
        {tokens != null && <span className="text-[11px] text-faint">· {tokens.toLocaleString()} tok</span>}
        {d?.position_size != null && (
          <span className="ml-auto text-dim">
            position size <span className="tabular-nums text-ink">{pct(d.position_size, 2)}</span>
          </span>
        )}
      </div>

      {/* PM's rationale */}
      {rationale && (
        <div className="border-l-2 border-data/50 bg-panel-2 px-3 py-2 text-[12.5px] leading-relaxed text-ink">
          {rationale.length > 460 ? rationale.slice(0, 460) + "…" : rationale}
        </div>
      )}

      {/* Top 3 analyst key-factors */}
      {bullets.length > 0 && (
        <div>
          <div className="label-micro mb-1 text-faint">why — strongest points, ranked by agent confidence</div>
          <ul className="space-y-1 text-[12px]">
            {bullets.map((b, i) => (
              <li key={i} className="flex gap-2">
                <span className="mt-[1px] inline-block w-[90px] shrink-0 text-right text-[10px] uppercase tracking-wider text-faint">
                  {b.who} {Math.round(b.conf * 100)}%
                </span>
                <span className="text-ink">{b.factor}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Risk + exit plan one-liner */}
      <div className="grid grid-cols-1 gap-2 text-[11.5px] sm:grid-cols-2">
        <div>
          <div className="label-micro mb-1 text-faint">risk</div>
          <RiskLine risk={record.risk_verdict} />
        </div>
        {d && (
          <div>
            <div className="label-micro mb-1 text-faint">exit plan</div>
            <ExitPlanLine d={d} />
          </div>
        )}
      </div>

      {/* Dissent flag — PM voiced hesitation worth surfacing */}
      {dissent && (
        <div className="border-l-2 border-amber/60 bg-amber/5 px-3 py-1.5 text-[11.5px] italic text-dim">
          <span className="label-micro mr-1 not-italic text-amber">dissent</span>
          {dissent.length > 220 ? dissent.slice(0, 220) + "…" : dissent}
        </div>
      )}

      {/* Expand / collapse */}
      <div className="flex justify-end">
        <button
          type="button"
          onClick={onToggle}
          className="border border-hairline bg-panel-2 px-3 py-1 text-[11px] tracking-widest uppercase text-dim hover:border-data/60 hover:text-ink"
        >
          {expanded ? "hide full reasoning" : "show full reasoning"}
        </button>
      </div>
    </div>
  );
}

export function KronosChip({ detail }: { detail: string }) {
  return (
    <span title={detail}>
      <Chip tone="amber">Kronos offline</Chip>
    </span>
  );
}
