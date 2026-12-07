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

import { useCallback, useEffect, useMemo, useState } from "react";
import { api, ApiError } from "../lib/api";
import type { JournalRecord } from "../types/record";
import type { AnalyzeEstimate } from "../types/snapshot";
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

function fmtK(n: number): string {
  return n >= 1000 ? `${Math.round(n / 1000)}k` : String(n);
}

/** Turn a launch failure into one readable line — notably the server's
 *  429 budget refusal, whose `detail` is an object. */
function launchErrorText(e: unknown): string {
  if (e instanceof ApiError && e.status === 429) {
    const d = (e.detail ?? {}) as { error?: string; remaining_tokens?: number; estimate_tokens?: number };
    if (d.error === "budget_exceeded") {
      const rem = typeof d.remaining_tokens === "number" ? fmtK(d.remaining_tokens) : "?";
      const est = typeof d.estimate_tokens === "number" ? fmtK(d.estimate_tokens) : "?";
      return `Daily token budget reached — this run needs ~${est} tokens, only ${rem} left today. Raise DAILY_TOKEN_BUDGET or try tomorrow.`;
    }
    return "Rate-limited by the server (429). Try again shortly.";
  }
  return (e as Error)?.message ?? "launch failed";
}

interface Shown {
  record: JournalRecord;
  journalPath: string | null;
  runId: string;
  horizonText: string | null;
}

export default function CommitteeBand({
  ticker,
  held: heldProp,
}: {
  ticker: string;
  /** null/undefined while the snapshot is still loading — the intent row
   *  waits so it doesn't flip from "entry" to "manage" after render. */
  held?: boolean | null;
}) {
  const held = heldProp === true;
  const heldKnown = heldProp === true || heldProp === false;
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
      setLaunchErr(launchErrorText(e));
    } finally {
      setLaunching(false);
    }
  }, [ticker, held, horizonDays, canLaunch]);

  // Token estimate shown next to Analyze; refreshed after each finished run.
  const [estimate, setEstimate] = useState<AnalyzeEstimate | null>(null);
  const [estimateMissing, setEstimateMissing] = useState(false);
  const finished = state.status === "done";
  useEffect(() => {
    let alive = true;
    api
      .analyzeEstimate(ticker)
      .then((e) => {
        if (!alive) return;
        setEstimate(e);
        setEstimateMissing(false);
      })
      .catch(() => alive && setEstimateMissing(true));
    return () => {
      alive = false;
    };
  }, [ticker, finished]);

  // Keep the last finished result on screen (dimmed) while a new run
  // streams, instead of collapsing the whole section.
  const [shown, setShown] = useState<Shown | null>(null);
  useEffect(() => {
    if (state.status === "done" && state.record && runId) {
      setShown({
        record: state.record,
        journalPath: state.journalPath,
        runId,
        horizonText: held
          ? "on existing position"
          : horizonDays != null
            ? `hold for ${horizonN} ${horizonUnit} (${horizonDays}d)`
            : null,
      });
    }
    // Only snapshot on completion; horizon edits afterwards shouldn't relabel it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state.status, state.record, runId]);
  useEffect(() => {
    setShown(null);
    setRunId(null);
    setLaunchErr(null);
  }, [ticker]);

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
          <span className="inline-block min-w-[130px] text-right text-[10px] tracking-wider text-faint tabular-nums">
            {estimate
              ? `~${fmtK(estimate.estimate_tokens)} tok · ${fmtK(estimate.remaining_tokens)} left`
              : estimateMissing
                ? "estimate unavailable"
                : "estimating…"}
          </span>
          <button
            type="button"
            onClick={launch}
            disabled={launching || running || !canLaunch || !heldKnown}
            title={`Convenes the LLM committee${estimate ? ` (~${fmtK(estimate.estimate_tokens)} tokens)` : ""}. The "why is it moving" card above costs 0 tokens.`}
            className="border border-hairline bg-panel-2 px-3 py-1 text-[11px] tracking-widest uppercase text-ink hover:border-data/60 disabled:opacity-50"
          >
            {launching ? "launching…" : running ? "analyzing…" : done ? "re-run deep research" : "Deep research"}
          </button>
        </div>
      }
    >
      <div className="space-y-3 px-3 py-3">
        {/* Intent row — the question + (if entry) horizon picker. Held back
            until the snapshot says whether we hold the position, so it
            doesn't swap layouts after first paint. */}
        {!heldKnown ? (
          <div className="h-[38px] animate-pulse border border-hairline bg-panel-2" aria-label="loading position" />
        ) : (
        <div className="flex min-h-[38px] flex-wrap items-center gap-3 border border-hairline bg-panel-2 px-3 py-1 text-[12px]">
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
        )}

        {launchErr && (
          <div className="border-l-2 border-bear bg-bear/5 px-3 py-2 text-[12px] text-bear">{launchErr}</div>
        )}
        {!runId && !shown && !launchErr && (
          <Empty>
            {held
              ? "no committee run yet. click Deep research to ask the agents whether to stay in or exit."
              : "no committee run yet. pick a holding horizon above, then click Deep research."}
          </Empty>
        )}
        {runId && (running || state.status === "error") && (
          <>
            <PipelineRail nodes={state.nodes} done={done} />
            {state.error && <div className="text-[11px] text-bear">{state.error}</div>}
            {running && (
              <div className="text-[11px] text-faint italic">
                agents working… {state.nodes.length} nodes completed so far.
                {shown ? " Previous result shown dimmed below until this run finishes." : ""}
              </div>
            )}
          </>
        )}
        {shown && (
          <div className={`space-y-3 transition-opacity duration-200 ${running ? "pointer-events-none opacity-50" : ""}`}>
            <div className="flex flex-wrap items-center gap-2 border border-hairline bg-panel-2 px-2 py-1.5">
              <span className="label-micro text-faint">final</span>
              <Chip tone={verdictTone(shown.record.final_decision?.action ?? null, held ? "manage" : "entry")}>
                {verdictLabel(shown.record.final_decision?.action ?? null, held ? "manage" : "entry")}
              </Chip>
              {shown.horizonText && <span className="text-[11px] text-faint">· {shown.horizonText}</span>}
              <CalibratedChip rawConfidence={shown.record.final_decision?.confidence ?? null} />
              <span className="ml-auto">
                <OverrideButton
                  ticker={ticker}
                  asOf={shown.record.date}
                  record={shown.record}
                  runId={shown.record.run_id ?? shown.runId}
                  journalPath={shown.journalPath}
                />
              </span>
            </div>
            <RecordView
              key={shown.runId}
              record={shown.record}
              showJson={false}
              summarize={true}
              mode={held ? "manage" : "entry"}
              horizonLabel={shown.horizonText}
            />
          </div>
        )}
      </div>
    </Panel>
  );
}
