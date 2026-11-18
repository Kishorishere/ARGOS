import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { fmt, num, pct, pick } from "../lib/pick";
import type { DecisionRow, Snapshot, Trigger } from "../types/snapshot";
import { Chip, Panel } from "../components/ui";
import StageBadge from "../components/StageBadge";

interface Row {
  ticker: string;
  snapshot: Snapshot | null;
  lastDecision: DecisionRow | null;
  triggers: Trigger[] | null;
  error?: string;
}

const EMPTY_ROW = (ticker: string): Row => ({
  ticker,
  snapshot: null,
  lastDecision: null,
  triggers: null,
});

// Poll the trigger scan every 5 min while the dashboard is open. The
// backend caches per-ticker triggers for 15 min, so most polls are
// cheap no-op cache hits — the point of polling is to pick up any
// cache rolls while the user is looking.
const TRIGGER_POLL_MS = 5 * 60 * 1000;

export default function Dashboard() {
  const [tickers, setTickers] = useState<string[] | null>(null);
  const [rows, setRows] = useState<Row[]>([]);
  const [addInput, setAddInput] = useState("");
  const [addErr, setAddErr] = useState<string | null>(null);
  const [addBusy, setAddBusy] = useState(false);
  const [triggerStamp, setTriggerStamp] = useState<number | null>(null);
  const [triggerBusy, setTriggerBusy] = useState(false);
  const inflight = useRef<Set<string>>(new Set());

  // Fetch watchlist on mount.
  useEffect(() => {
    let alive = true;
    api
      .watchlist()
      .then((r) => alive && setTickers(r.tickers))
      .catch(() => alive && setTickers([]));
    return () => {
      alive = false;
    };
  }, []);

  // Sync rows to the ticker list (preserve any already-loaded cells).
  useEffect(() => {
    if (tickers == null) return;
    setRows((prev) => {
      const byT = new Map(prev.map((r) => [r.ticker, r]));
      return tickers.map((t) => byT.get(t) ?? EMPTY_ROW(t));
    });
  }, [tickers]);

  // Mounted flag — used instead of a per-effect `alive` so that a fetch
  // started by one run of the effect still lands after the ticker list
  // changes (previously the cleanup dropped the result while the inflight
  // key blocked a refetch, leaving rows stuck on "—").
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  // Load snapshot + last decision per ticker, then write the row ONCE so
  // cells don't pop in one at a time.
  useEffect(() => {
    if (tickers == null) return;
    tickers.forEach((ticker) => {
      const key = `row:${ticker}`;
      if (inflight.current.has(key)) return;
      const existing = rows.find((r) => r.ticker === ticker);
      if (existing?.snapshot) return;
      inflight.current.add(key);
      Promise.allSettled([api.snapshot(ticker), api.decisions(ticker)])
        .then(([snap, dec]) => {
          if (!mounted.current) return;
          const patch: Partial<Row> = {};
          if (snap.status === "fulfilled") patch.snapshot = snap.value;
          else patch.error = (snap.reason as Error)?.message ?? "snapshot failed";
          if (dec.status === "fulfilled") {
            const ds = dec.value.decisions;
            patch.lastDecision = ds.length ? ds[ds.length - 1] : null;
          }
          // Rows for tickers removed meanwhile simply don't match.
          setRows((r) => r.map((row) => (row.ticker === ticker ? { ...row, ...patch } : row)));
        })
        .finally(() => inflight.current.delete(key));
    });
    // tickers is the trigger; row content is stale-OK inside the effect.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tickers]);

  // Trigger scan: on mount and every 5 min while open. All tickers are
  // merged in a single state update.
  const scanTriggers = useCallback(async (force = false) => {
    setTriggerBusy(true);
    try {
      const r = force ? await api.triggersAllForce() : await api.triggersAll();
      if (!mounted.current) return;
      const byTicker = new Map(r.tickers.map((t) => [t.ticker, t]));
      setRows((prev) =>
        prev.map((row) => {
          const t = byTicker.get(row.ticker);
          return t ? { ...row, triggers: t.triggers ?? [] } : row;
        }),
      );
      setTriggerStamp(Date.now());
    } catch {
      /* non-fatal — leave previous triggers */
    } finally {
      if (mounted.current) setTriggerBusy(false);
    }
  }, []);

  useEffect(() => {
    if (tickers == null) return;
    scanTriggers(false);
    const id = window.setInterval(() => scanTriggers(false), TRIGGER_POLL_MS);
    return () => window.clearInterval(id);
  }, [tickers, scanTriggers]);

  // Tick every 30s so "refreshed Xm ago" actually advances.
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = window.setInterval(() => setNow(Date.now()), 30_000);
    return () => window.clearInterval(id);
  }, []);
  const stampLabel = useMemo(() => {
    if (!triggerStamp) return "never";
    const mins = Math.max(0, Math.floor((now - triggerStamp) / 60000));
    return mins === 0 ? "just now" : `${mins}m ago`;
  }, [triggerStamp, now]);

  // Add ticker.
  const onAdd = useCallback(async () => {
    const t = addInput.trim().toUpperCase();
    if (!t) return;
    setAddBusy(true);
    setAddErr(null);
    try {
      const r = await api.addToWatchlist(t);
      setTickers(r.tickers);
      setAddInput("");
      // Immediately refresh triggers so the new row doesn't sit on "…".
      scanTriggers(false);
    } catch (e) {
      setAddErr((e as Error).message);
    } finally {
      setAddBusy(false);
    }
  }, [addInput, scanTriggers]);

  // Remove ticker.
  const onRemove = useCallback(async (ticker: string) => {
    try {
      const r = await api.removeFromWatchlist(ticker);
      setTickers(r.tickers);
    } catch (e) {
      // Surface a soft error; keep the row visible.
      setAddErr((e as Error).message);
    }
  }, []);

  return (
    <div className="p-4">
      <Panel
        title="Watchlist"
        right={
          <div className="flex items-center gap-3">
            <span className="inline-block min-w-[170px] text-right text-[11px] text-faint">
              triggers refreshed {stampLabel}
            </span>
            <button
              type="button"
              onClick={() => scanTriggers(true)}
              disabled={triggerBusy}
              className="min-w-[84px] border border-hairline bg-panel-2 px-2 py-0.5 text-center text-[10px] tracking-widest uppercase text-dim hover:border-data/60 hover:text-ink disabled:opacity-50"
              title="bypass the 15-min cache and re-fetch"
            >
              {triggerBusy ? "scanning…" : "refresh"}
            </button>
            <Chip tone="data">{rows.length} tickers</Chip>
          </div>
        }
      >
        {/* Add-ticker row */}
        <div className="flex items-center gap-2 border-b border-hairline px-3 py-2 text-[12px]">
          <span className="label-micro text-faint">add ticker</span>
          <input
            type="text"
            value={addInput}
            onChange={(e) => setAddInput(e.target.value.toUpperCase().slice(0, 10))}
            onKeyDown={(e) => {
              if (e.key === "Enter") onAdd();
            }}
            placeholder="e.g. AAPL"
            className="w-28 border border-hairline bg-panel-2 px-2 py-0.5 text-ink focus:border-data/60 focus:outline-none"
            aria-label="new ticker symbol"
            disabled={addBusy}
          />
          <button
            type="button"
            onClick={onAdd}
            disabled={addBusy || !addInput.trim()}
            className="border border-hairline bg-panel-2 px-2 py-0.5 text-[11px] tracking-widest uppercase text-ink hover:border-data/60 disabled:opacity-50"
          >
            {addBusy ? "adding…" : "add"}
          </button>
          {addErr && <span className="text-[11px] text-bear">{addErr}</span>}
          <span className="ml-auto text-[11px] text-faint italic">
            new tickers show empty verdict until the committee has analyzed them once
          </span>
        </div>

        <div className="divide-y divide-hairline">
          <div className="grid grid-cols-[80px_110px_90px_80px_90px_110px_1fr_140px] items-center gap-2 border-b border-hairline px-3 py-2 label-micro text-faint">
            <span>Ticker</span>
            <span className="text-right">Last</span>
            <span className="text-right">Chg %</span>
            <span className="text-right">RSI14</span>
            <span className="text-right">Vol 20d</span>
            <span className="text-right">Triggers</span>
            <span className="pl-2">Last verdict</span>
            <span className="text-right">Actions</span>
          </div>
          {rows.length === 0 && (
            <div className="px-3 py-6 text-center text-[12px] text-faint italic">
              {tickers == null
                ? "loading watchlist…"
                : "no tickers yet — add one above."}
            </div>
          )}
          {rows.map((r) => (
            <WatchlistRow key={r.ticker} row={r} onRemove={() => onRemove(r.ticker)} />
          ))}
        </div>
      </Panel>
      <div className="mt-3 text-[11px] text-faint">
        <span className="label-micro mr-2">tip</span>
        Triggers auto-refresh every 5 minutes while this page is open. The backend
        caches per-ticker trigger results for 15 minutes to keep upstream calls cheap.
      </div>
    </div>
  );
}

function WatchlistRow({ row, onRemove }: { row: Row; onRemove: () => void }) {
  const s = row.snapshot;
  const price = s?.price;
  const rsi = num(pick(s?.indicators, "momentum.rsi_14"));
  const vol20 = num(pick(s?.indicators, "volatility.realized_vol_20d_ann"));
  const changePct = price?.change_pct ?? null;
  const changeTone =
    changePct == null ? "neutral" : changePct > 0 ? "bull" : changePct < 0 ? "bear" : "neutral";
  const d = row.lastDecision;
  const verdictTone: "bull" | "bear" | "amber" | "neutral" =
    d?.action === "buy" ? "bull" : d?.action === "sell" ? "bear" : d?.gate_skipped ? "neutral" : "amber";

  const triggers = row.triggers;
  const nTriggers = triggers?.length ?? null;
  const triggersTone: "bull" | "bear" | "amber" | "neutral" =
    nTriggers == null
      ? "neutral"
      : nTriggers === 0
        ? "neutral"
        : triggers!.some((t) => t.direction === "bullish")
          ? "bull"
          : triggers!.some((t) => t.direction === "bearish")
            ? "bear"
            : "amber";

  const [confirmingRemove, setConfirmingRemove] = useState(false);

  return (
    <div className="grid grid-cols-[80px_110px_90px_80px_90px_110px_1fr_140px] items-center gap-2 px-3 py-2 text-[12px] hover:bg-panel-2/40">
      <Link to={`/t/${row.ticker}`} className="font-medium text-data hover:text-ink">
        {row.ticker}
      </Link>
      <span className="text-right text-ink tabular-nums">{s ? fmt(price?.last) : <span className="text-faint">…</span>}</span>
      <span className="text-right tabular-nums">
        <Chip tone={changeTone}>{changePct != null ? pct(changePct) : "—"}</Chip>
      </span>
      <span className="text-right text-ink tabular-nums">{fmt(rsi, 1)}</span>
      <span className="text-right text-ink tabular-nums">{vol20 != null ? `${vol20.toFixed(1)}%` : "—"}</span>
      <span className="text-right">
        {nTriggers == null ? (
          <span className="text-faint">…</span>
        ) : nTriggers === 0 ? (
          <Chip tone="neutral">silent</Chip>
        ) : (
          <Chip tone={triggersTone}>{nTriggers} fired</Chip>
        )}
      </span>
      <span className="flex items-center gap-1 pl-2">
        {d ? (
          <>
            <Chip tone={verdictTone}>
              {d.as_of} · {d.action ?? (d.gate_skipped ? "skipped" : "—")}
            </Chip>
            <StageBadge stage={d.stage} />
          </>
        ) : (
          <span className="text-faint italic">no journal yet</span>
        )}
      </span>
      <span className="flex items-center justify-end gap-1">
        <Link
          to={`/t/${row.ticker}`}
          className="border border-hairline bg-panel-2 px-2 py-1 text-[10px] tracking-widest uppercase text-ink hover:border-data/60"
        >
          open
        </Link>
        {confirmingRemove ? (
          <>
            <button
              type="button"
              onClick={() => {
                setConfirmingRemove(false);
                onRemove();
              }}
              className="border border-bear/50 bg-panel-2 px-2 py-1 text-[10px] tracking-widest uppercase text-bear hover:border-bear"
              title="confirm remove"
            >
              remove
            </button>
            <button
              type="button"
              onClick={() => setConfirmingRemove(false)}
              className="border border-hairline bg-panel-2 px-2 py-1 text-[10px] text-faint hover:text-ink"
              title="cancel"
            >
              ×
            </button>
          </>
        ) : (
          <button
            type="button"
            onClick={() => setConfirmingRemove(true)}
            className="border border-hairline bg-panel-2 px-2 py-1 text-[10px] text-faint hover:border-bear/50 hover:text-bear"
            title="remove from watchlist"
            aria-label={`remove ${row.ticker}`}
          >
            ×
          </button>
        )}
      </span>
    </div>
  );
}
