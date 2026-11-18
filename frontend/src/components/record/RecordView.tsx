import { useState } from "react";
import type { JournalRecord } from "../../types/record";
import { fmtTs, num } from "../../lib/format";
import { Chip, Panel } from "../ui";
import AnalystsRow from "./AnalystsRow";
import ForecastPanel from "./ForecastPanel";
import { DebateTheater, JudgeCard } from "./DebateAndJudge";
import { DecisionHero, ErrorsList, RiskPanel } from "./RiskAndDecision";
import JsonDrawer from "./JsonDrawer";
import SummaryCard, { KronosChip, type Mode } from "./SummaryCard";
import { isPregateSkip, kronosOffline, pregateReasons } from "../../lib/recordFlags";

function MetaBar({ r, attempt, of }: { r: JournalRecord; attempt: number; of: number }) {
  return (
    <div className="flex flex-wrap items-center gap-x-5 gap-y-1 border border-hairline bg-panel px-3 py-2 text-[11px] text-dim">
      <span className="text-[13px] font-bold text-ink">{r.ticker}</span>
      <span className="text-data">{r.date}</span>
      {of > 1 && <Chip tone="amber">attempt {attempt}/{of}</Chip>}
      <span>
        took <span className="text-ink tabular-nums">{num(r.duration_s, 1)}s</span>
      </span>
      <span>
        at <span className="text-ink">{fmtTs(r.attempted_at)}</span>
      </span>
      <span>
        ver <span className="text-ink">{r.argos_version ?? "—"}</span>
      </span>
      <span>
        bars <span className="text-ink tabular-nums">{r.ohlcv_summary?.rows ?? "—"}</span>
      </span>
      <span className="ml-auto flex gap-1.5">
        {kronosOffline(r) && <KronosChip detail={kronosOffline(r) ?? ""} />}
        {isPregateSkip(r) && <Chip tone="neutral">pre-gate skip · 0 tok</Chip>}
        {(r.errors ?? []).length > 0 && <Chip tone="bear">{r.errors.length} errors</Chip>}
        {r.indicator_signals_fired?.length > 0 && (
          <Chip tone="data">{r.indicator_signals_fired.length} signals</Chip>
        )}
      </span>
    </div>
  );
}

function Composite({ r }: { r: JournalRecord }) {
  const c = r.indicator_composite;
  if (!c) return null;
  return (
    <Panel title="Indicator Composite">
      <div className="grid grid-cols-2 gap-x-6 gap-y-1 p-3 text-[11px] sm:grid-cols-4">
        <div>
          <span className="label-micro">bull score</span>
          <div className="text-bull tabular-nums">{num(c.composite_bull_score, 3)}</div>
        </div>
        <div>
          <span className="label-micro">bear score</span>
          <div className="text-bear tabular-nums">{num(c.composite_bear_score, 3)}</div>
        </div>
        <div>
          <span className="label-micro">net bias</span>
          <div className={`tabular-nums ${c.net_bias_score >= 0 ? "text-bull" : "text-bear"}`}>
            {num(c.net_bias_score, 3)}
          </div>
        </div>
        <div>
          <span className="label-micro">regimes</span>
          <div className="text-ink">
            {c.trend_regime} / {c.vol_regime}
          </div>
        </div>
      </div>
    </Panel>
  );
}

export default function RecordView({
  record,
  attempt = 1,
  of = 1,
  showJson = true,
  summarize = false,
  horizonLabel = null,
  mode = "entry",
}: {
  record: JournalRecord;
  attempt?: number;
  of?: number;
  showJson?: boolean;
  /** If true, start collapsed — show SummaryCard + "show full reasoning".
   *  If false (default — used by journal drawer / history views), show
   *  the full expanded view directly. */
  summarize?: boolean;
  /** Optional horizon context ("hold for 2 weeks (14d)" or "on existing position") */
  horizonLabel?: string | null;
  /** Trader intent — drives the HOLD label (STAND ASIDE vs KEEP HOLDING). */
  mode?: Mode;
}) {
  const [expanded, setExpanded] = useState(!summarize);

  return (
    <div className="space-y-3">
      {summarize && (
        <SummaryCard
          record={record}
          horizonLabel={horizonLabel}
          expanded={expanded}
          onToggle={() => setExpanded((e) => !e)}
          mode={mode}
        />
      )}

      {expanded && (
        <>
          <MetaBar r={record} attempt={attempt} of={of} />
          {isPregateSkip(record) && (
            <div className="border-l-2 border-hairline-2 bg-panel-2 px-3 py-2 text-[12px] text-ink">
              Pre-gate: no notable setup — committee not convened (0 tokens).
              {pregateReasons(record).length > 0 && (
                <ul className="mt-1 list-disc pl-5 text-[11.5px] text-dim">
                  {pregateReasons(record).map((x, i) => (
                    <li key={i}>{x}</li>
                  ))}
                </ul>
              )}
            </div>
          )}
          <DecisionHero d={record.final_decision} />
          <AnalystsRow signals={record.analyst_signals} />
          <ForecastPanel f={record.multi_horizon_forecast} />
          <DebateTheater debate={record.debate} transcript={record.debate_transcript ?? []} />
          <div className="grid gap-3 lg:grid-cols-2">
            <JudgeCard verdict={record.judge_verdict ?? null} />
            <RiskPanel risk={record.risk_verdict} />
          </div>
          <Composite r={record} />
          <ErrorsList errors={record.errors} />
          {record.error && (
            <div className="border-l-2 border-bear bg-bear/5 px-3 py-2 text-[11px] text-bear">{record.error}</div>
          )}
          {showJson && <JsonDrawer data={record} label={`${record.ticker}_${record.date}`} />}
        </>
      )}
    </div>
  );
}
