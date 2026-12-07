import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../lib/api";
import type { Snapshot, DecisionRow, Trigger } from "../types/snapshot";
import type { JournalRecord } from "../types/record";
import { Chip, Empty } from "../components/ui";
import { fmt, pct } from "../lib/pick";
import Chart from "../components/Chart";
import CommitteeBand from "../components/CommitteeBand";
import EventsBand from "../components/EventsBand";
import FundamentalsPanel from "../components/panels/FundamentalsPanel";
import TechnicalsPanel from "../components/panels/TechnicalsPanel";
import SentimentPanel from "../components/panels/SentimentPanel";
import RiskPanel from "../components/panels/RiskPanel";
import OwnershipPanel from "../components/panels/OwnershipPanel";
import JournalDrawer from "../components/JournalDrawer";
import AnalogCard from "../components/AnalogCard";
import TradePlanCard from "../components/TradePlanCard";
import WhyMovingCard from "../components/WhyMovingCard";
import type { ChartLevel } from "../types/plan";

type PanelFocus = "fundamentals" | "sentiment" | "technicals" | "risk";

export default function Ticker() {
  const { ticker: rawTicker } = useParams<{ ticker: string }>();
  const ticker = (rawTicker ?? "").toUpperCase();

  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [latest, setLatest] = useState<JournalRecord | null>(null);
  const [lastDecision, setLastDecision] = useState<DecisionRow | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [inspectFocus, setInspectFocus] = useState<PanelFocus | null>(null);
  const [triggers, setTriggers] = useState<Trigger[] | null>(null);
  const [triggersErr, setTriggersErr] = useState<string | null>(null);
  const [levels, setLevels] = useState<ChartLevel[]>([]);
  const onLevels = useCallback((l: ChartLevel[]) => setLevels(l), []);
  useEffect(() => setLevels([]), [ticker]);

  // Triggers are fetched once here and shared by the earnings banner and
  // the events band.
  useEffect(() => {
    if (!ticker) return;
    let alive = true;
    setTriggers(null);
    setTriggersErr(null);
    api
      .triggersFor(ticker)
      .then((r) => alive && setTriggers(r.triggers ?? []))
      .catch((e: Error) => alive && setTriggersErr(e.message));
    return () => {
      alive = false;
    };
  }, [ticker]);

  useEffect(() => {
    if (!ticker) return;
    let alive = true;
    setSnapshot(null);
    setLatest(null);
    setLastDecision(null);
    setErr(null);

    api.snapshot(ticker).then((s) => alive && setSnapshot(s)).catch((e: Error) => alive && setErr(e.message));

    // Pull the latest decision so panels can light up with the last committee's
    // reasoning even before the user clicks Analyze. Phase A streams the LIVE
    // run into these same panels via SSE.
    api
      .decisions(ticker)
      .then(async (d) => {
        if (!alive) return;
        const last = d.decisions.length ? d.decisions[d.decisions.length - 1] : null;
        setLastDecision(last);
        if (!last) return;
        try {
          // Walk the journal path to find the market segment for the detail call.
          // journal_path shape: "logs/decisions/{market_or_namespace}/.../{TICKER}_{DATE}.jsonl"
          const parts = last.journal_path.split(/[\\/]/);
          const market =
            last.source === "live"
              ? parts[2] ?? "nasdaq"            // logs/decisions/live/{market}/...
              : parts[2] === "nasdaq_focus"
                ? "nasdaq"
                : "legacy";
          const detail = await api.journalDetail(market, ticker, last.as_of, "latest");
          if (alive && detail.attempts && detail.attempts[0]) setLatest(detail.attempts[0]);
        } catch {
          /* no detail — panels will just show the Idle state */
        }
      })
      .catch(() => {});

    return () => {
      alive = false;
    };
  }, [ticker]);

  if (!ticker) return <Empty>unknown ticker</Empty>;

  const price = snapshot?.price;
  const change = price?.change_pct ?? null;
  const tone = change == null ? "neutral" : change > 0 ? "bull" : change < 0 ? "bear" : "neutral";
  const earnings = (triggers ?? []).find(
    (t) => t.kind === "earnings_within_window" && t.severity === "high",
  );

  return (
    <div className="flex flex-col">
      {/* Top strip */}
      <div className="flex items-center gap-4 border-b border-hairline bg-panel px-4 py-2">
        <Link to="/watchlist" className="text-[11px] tracking-widest uppercase text-faint hover:text-ink">
          ← watchlist
        </Link>
        <div className="flex items-baseline gap-3">
          <span className="text-[18px] font-bold tracking-wider text-ink">{ticker}</span>
          <span className="text-ink tabular-nums text-[14px]">{fmt(price?.last)}</span>
          <Chip tone={tone}>{change != null ? pct(change) : "—"}</Chip>
          {snapshot?.live && <Chip tone="data">LIVE</Chip>}
        </div>
        <span className="ml-auto text-[10px] uppercase tracking-widest text-faint">
          {snapshot?.freshness?.collected_at
            ? `snapshot ${snapshot.freshness.collected_at.replace("T", " ").replace("+00:00", "Z")}`
            : "loading…"}
        </span>
        {err && <span className="text-[10px] text-bear">{err}</span>}
      </div>

      {/* Earnings banner — gap risk is the one event a hands-off trader
          must not miss. */}
      {earnings && <EarningsBanner detail={earnings.detail} />}

      {/* Band 1 — chart */}
      <div className="p-4">
        <Chart ticker={ticker} levels={levels} />
      </div>

      {/* Band 1.05 — why is it moving (zero LLM): market / sector / own split + catalysts. */}
      <div className="px-4 pb-3">
        <WhyMovingCard ticker={ticker} />
      </div>

      {/* Band 1.1 — trade plan (zero LLM): size, stop, target, warnings. */}
      <div className="px-4 pb-3">
        <TradePlanCard ticker={ticker} onLevels={onLevels} />
      </div>

      {/* Band 1.25 — historical analogs (no LLM). */}
      <div className="px-4 pb-3">
        <AnalogCard ticker={ticker} />
      </div>

      {/* Band 1.5 — events. Silent when nothing's firing. */}
      <div className="px-4 pb-3">
        <EventsBand ticker={ticker} triggers={triggers} err={triggersErr} />
      </div>

      {/* Band 2 — five two-layer panels. Each panel pairs raw numbers with
          the structured verdict of the agent that already reasoned over
          them; the prompt ↗ button opens that agent's exact prompt +
          structured output in the shared journal drawer. */}
      <div className="grid grid-cols-1 gap-3 px-4 pb-4 md:grid-cols-2 xl:grid-cols-5">
        <FundamentalsPanel
          snapshot={snapshot}
          latestJournal={latest}
          onInspect={() => setInspectFocus("fundamentals")}
        />
        <TechnicalsPanel
          snapshot={snapshot}
          latestJournal={latest}
          onInspect={() => setInspectFocus("technicals")}
        />
        <SentimentPanel
          ticker={ticker}
          snapshot={snapshot}
          latestJournal={latest}
          onInspect={() => setInspectFocus("sentiment")}
        />
        <OwnershipPanel
          ticker={ticker}
          latestJournal={latest}
          onInspect={() => setInspectFocus("fundamentals")}
        />
        <RiskPanel
          snapshot={snapshot}
          latestJournal={latest}
          onInspect={() => setInspectFocus("risk")}
        />
      </div>

      {inspectFocus && latest && (
        <JournalDrawer
          ticker={ticker}
          record={latest}
          focus={inspectFocus}
          onClose={() => setInspectFocus(null)}
        />
      )}

      {/* Band 3 — committee */}
      <div className="px-4 pb-6">
        <CommitteeBand ticker={ticker} held={snapshot ? !!snapshot.portfolio?.held : null} />
        {lastDecision && (
          <div className="mt-2 text-[11px] text-faint">
            <span className="label-micro mr-2">last journalled decision</span>
            {lastDecision.as_of} · {lastDecision.action ?? "—"} · source={lastDecision.source}
            {latest?.final_decision?.rationale && (
              <span className="ml-3 italic">"{String(latest.final_decision.rationale).slice(0, 180)}…"</span>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

/* "Earnings in 0d (2026-11-18)" → "Earnings today (2026-11-18) — expect gap risk". */
function EarningsBanner({ detail }: { detail: string }) {
  const m = /in\s+(\d+)\s*d/i.exec(detail);
  const date = /\((\d{4}-\d{2}-\d{2})\)/.exec(detail)?.[1];
  const days = m ? parseInt(m[1], 10) : null;
  const when = days == null ? "soon" : days === 0 ? "today" : days === 1 ? "in 1 day" : `in ${days} days`;
  return (
    <div
      role="alert"
      className="mx-4 mt-3 flex items-center gap-3 border border-bear/50 bg-bear/10 px-4 py-2 text-[13px] text-bear"
    >
      <span className="label-micro text-bear">earnings</span>
      <span className="font-medium">
        Earnings {when}
        {date ? ` (${date})` : ""} — expect gap risk.
      </span>
      <span className="ml-auto text-[11px] text-dim">
        Overnight moves can blow through stops; size down or wait for the print.
      </span>
    </div>
  );
}
