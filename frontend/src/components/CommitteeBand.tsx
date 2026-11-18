/* Live committee band — calls POST /api/analyze/{ticker}, then subscribes
   to /api/runs/{id}/stream and renders the pipeline as it executes.
   When the run completes, the full RecordView drops in below.

   Analyze is the only user-triggered LLM call on the per-ticker page.
   Everything else (snapshot, decisions, chart) is free static data — this
   is where the tokens go.

   Trader intent:
     - If we are FLAT (`held=false`), the user picks a horizon (N + unit)
       and the committee produces a BUY / HOLD call for that horizon.
     - If we are HOLDING (`held=true`), no horizon is needed — the
       question is SELL vs HOLD on the existing position. */

import { useCallback, useMemo, useState } from "react";
import { api } from "../lib/api";
import { useRunStream } from "../lib/useRunStream";
import PipelineRail from "./PipelineRail";
import RecordView from "./record/RecordView";
import OverrideButton from "./OverrideButton";
import CalibratedChip from "./CalibratedChip";
import { verdictLabel, verdictTone } from "./record/SummaryCard";
import { Chip, Empty, Panel } from "./ui";

type Unit = "days" | "weeks" | "months" | "years";
const UNIT_DAYS: Record<Unit, number> = {
  days: 1,
  weeks: 7,
  months: 30,
  years: 365,
};

export default function CommitteeBand({
  ticker,
  held = false,
}: {
  ticker: string;
  held?: boolean;
}) {
  const [runId, setRunId] = useState<string | null>(null);
  const [launching, setLaunching] = useState(false);
  const [launchErr, setLaunchErr] = useState<string | null>(null);
  const [horizonN, setHorizonN] = useState<string>("1");
  const [horizonUnit, setHorizonUnit] = useState<Unit>("weeks");
  const { state } = useRunStream(runId);

  const horizonDays = useMemo(() => {
    const n = parseInt(horizonN, 10);
    if (!Number.isFinite(n) || n <= 0) return null;
    return Math.min(n * UNIT_DAYS[horizonUnit], 3650);
  }, [horizonN, horizonUnit]);

  const canLaunch = held ? true : horizonDays != null;

  const launch = useCallback(async () => {
    if (!canLaunch) return;
    setLaunching(true);
    setLaunchErr(null);
    try {
      const r = await api.analyze(ticker, {
        market: "nasdaq",
        holding_mode: held ? "manage" : "entry",
        horizon_days: held ? undefined : horizonDays ?? undefined,
      });
      setRunId(r.run_id);
    } catch (e) {
      setLaunchErr((e as Error).message);
    } finally {
      setLaunching(false);
    }
  }, [ticker, held, horizonDays, canLaunch]);

  const running = state.status === "running" || state.status === "connecting";
  const done = state.status === "done";

  // Clamp horizon input to max 3 digits per the user's spec.
  const onHorizonChange = (v: string) => {
    const clean = v.replace(/\D/g, "").slice(0, 3);
    setHorizonN(clean);
  };

  const modeLabel = held ? "Position management" : "Entry decision";
  const actionLabel = held ? "Should I sell or hold?" : "Should I buy or hold?";

  return (
    <Panel
      title={`${ticker} · committee`}
      right={
        <div className="flex items-center gap-2">
          {done && state.persisted && <Chip tone="neutral">journalled</Chip>}
          {running && <Chip tone="amber">running</Chip>}
          {state.status === "error" && <Chip tone="bear">error</Chip>}
          <button
            type="button"
            onClick={launch}
            disabled={launching || running || !canLaunch}
            className="border border-hairline bg-panel-2 px-3 py-1 text-[11px] tracking-widest uppercase text-ink hover:border-data/60 disabled:opacity-50"
          >
            {launching ? "launching…" : running ? "analyzing…" : done ? "re-analyze" : "Analyze"}
          </button>
        </div>
      }
    >
      <div className="space-y-3 px-3 py-3">
        {/* Intent row — the question + (if entry) horizon picker */}
        <div className="flex flex-wrap items-center gap-3 border border-hairline bg-panel-2 px-3 py-2 text-[12px]">
          <span className="label-micro text-faint">{modeLabel}</span>
          <span className="text-ink">{actionLabel}</span>
          {!held && (
            <>
              <span className="ml-auto text-faint">hold for</span>
              <input
                type="text"
                inputMode="numeric"
                maxLength={3}
                value={horizonN}
                onChange={(e) => onHorizonChange(e.target.value)}
                className="w-14 border border-hairline bg-panel-2 px-2 py-0.5 text-center text-ink focus:border-data/60 focus:outline-none"
                aria-label="horizon amount"
              />
              <select
                value={horizonUnit}
                onChange={(e) => setHorizonUnit(e.target.value as Unit)}
                className="border border-hairline bg-panel-2 px-2 py-0.5 text-ink focus:border-data/60 focus:outline-none"
                aria-label="horizon unit"
              >
                <option value="days">days</option>
                <option value="weeks">weeks</option>
                <option value="months">months</option>
                <option value="years">years</option>
              </select>
              {horizonDays != null && (
                <Chip tone="neutral">{horizonDays}d</Chip>
              )}
            </>
          )}
          {held && (
            <span className="ml-auto text-faint italic">
              horizon not applicable — we're already in the position
            </span>
          )}
        </div>

        {launchErr && <div className="text-[11px] text-bear">{launchErr}</div>}
        {!runId && !launchErr && (
          <Empty>
            {held
              ? "no committee run yet. click Analyze to ask the agents whether to stay in or exit."
              : "no committee run yet. pick a holding horizon above, then click Analyze."}
          </Empty>
        )}
        {runId && (
          <>
            <PipelineRail nodes={state.nodes} done={done} />
            {state.error && <div className="text-[11px] text-bear">{state.error}</div>}
            {done && state.record && (
              <>
                <div className="flex flex-wrap items-center gap-2 border border-hairline bg-panel-2 px-2 py-1.5">
                  <span className="label-micro text-faint">final</span>
                  <Chip tone={verdictTone(state.record.final_decision?.action ?? null, held ? "manage" : "entry")}>
                    {verdictLabel(state.record.final_decision?.action ?? null, held ? "manage" : "entry")}
                  </Chip>
                  {!held && horizonDays != null && (
                    <span className="text-[11px] text-faint">
                      · for {horizonN} {horizonUnit} ({horizonDays}d)
                    </span>
                  )}
                  {held && (
                    <span className="text-[11px] text-faint">· on existing position</span>
                  )}
                  <CalibratedChip rawConfidence={state.record.final_decision?.confidence ?? null} />
                  <span className="ml-auto">
                    <OverrideButton
                      ticker={ticker}
                      asOf={state.record.date}
                      record={state.record}
                      runId={state.record.run_id ?? runId}
                      journalPath={state.journalPath}
                    />
                  </span>
                </div>
                <RecordView
                  record={state.record}
                  showJson={false}
                  summarize={true}
                  mode={held ? "manage" : "entry"}
                  horizonLabel={
                    held
                      ? "on existing position"
                      : horizonDays != null
                      ? `hold for ${horizonN} ${horizonUnit} (${horizonDays}d)`
                      : null
                  }
                />
              </>
            )}
            {running && !state.record && (
              <div className="text-[11px] text-faint italic">
                agents working… {state.nodes.length} nodes completed so far.
              </div>
            )}
          </>
        )}
      </div>
    </Panel>
  );
}
