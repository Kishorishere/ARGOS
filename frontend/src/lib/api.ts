import type {
  JournalDetail,
  JournalTree,
  RunInfo,
  RunRequest,
  SummaryResponse,
  SystemStatus,
} from "../types/api";
import type { ExplainNarrative, ExplainResponse, MarketExplain } from "../types/explain";
import type {
  AbstentionResponse,
  AnalogResponse,
  AnalyzeEstimate,
  AnalyzeResponse,
  LedgerSummary,
  CalibrationResponse,
  CostTodayResponse,
  DecisionsResponse,
  NewsResponse,
  OhlcvResponse,
  OverrideBody,
  OverrideRow,
  OwnershipResponse,
  Snapshot,
  TriggersForTicker,
  TriggersIndex,
} from "../types/snapshot";
import type {
  ImportCommitResponse,
  ImportCommitRow,
  ImportPreview,
  Kind,
  Position,
  PositionCloseBody,
  PositionIn,
  PositionPatch,
  PositionsResponse,
  Settings,
  SettingsResponse,
} from "../types/positions";
import type { TradePlan } from "../types/plan";
import type { AlertRunResponse, AlertsResponse, Brief, Regime } from "../types/brief";
import type { RuleSignalsResponse, RulesSummary } from "../types/rules";
import type { Review, ReviewSendResponse } from "../types/review";

/** Error carrying the HTTP status and the raw `detail` payload (which may be
    an object, e.g. the analyze budget refusal). `message` is always a
    readable string. */
export class ApiError extends Error {
  status: number;
  detail: unknown;
  constructor(status: number, detail: unknown, fallback: string) {
    super(`${status}: ${typeof detail === "string" ? detail : detail != null ? JSON.stringify(detail) : fallback}`);
    this.status = status;
    this.detail = detail;
  }
}

async function readError(res: Response): Promise<ApiError> {
  let detail: unknown = res.statusText;
  try {
    const body = await res.json();
    detail = body?.detail ?? body ?? detail;
  } catch {
    /* non-JSON error body */
  }
  return new ApiError(res.status, detail, res.statusText);
}

async function get<T>(path: string): Promise<T> {
  const res = await fetch(path);
  if (!res.ok) throw await readError(res);
  return res.json() as Promise<T>;
}

async function post<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body ?? {}),
  });
  if (!res.ok) throw await readError(res);
  return res.json() as Promise<T>;
}

async function send<T>(method: "PUT" | "PATCH" | "DELETE", path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) throw await readError(res);
  return res.json() as Promise<T>;
}

const put = <T,>(path: string, body: unknown) => send<T>("PUT", path, body);
const patch = <T,>(path: string, body: unknown) => send<T>("PATCH", path, body);
const del = <T,>(path: string) => send<T>("DELETE", path);

/** FastAPI 422 detail → one readable line ("field: message; …"). */
export function errorText(e: unknown): string {
  if (e instanceof ApiError) {
    const d = e.detail;
    if (typeof d === "string") return d;
    if (Array.isArray(d)) {
      return d
        .map((x: { loc?: unknown[]; msg?: string }) => {
          const loc = Array.isArray(x?.loc) ? x.loc.filter((p) => p !== "body").join(".") : "";
          return `${loc ? `${loc}: ` : ""}${(x?.msg ?? "").replace(/^Value error, /, "")}`;
        })
        .join("; ");
    }
    return e.message;
  }
  return (e as Error)?.message ?? String(e);
}

export const api = {
  // ── Trader desk: settings / positions / plan ───────────────────────────
  settings: () => get<SettingsResponse>("/api/settings"),
  saveSettings: (s: Settings) => put<SettingsResponse>("/api/settings", s),

  positions: () => get<PositionsResponse>("/api/positions"),
  refreshPositions: () => post<PositionsResponse>("/api/positions/refresh", {}),
  createPosition: (body: PositionIn) => post<{ position: Position }>("/api/positions", body),
  updatePosition: (id: string, body: PositionPatch) =>
    patch<{ position: Position }>(`/api/positions/${encodeURIComponent(id)}`, body),
  closePosition: (id: string, body: PositionCloseBody) =>
    post<{ position: Position; realized_pnl: number | null; realized_r: number | null }>(
      `/api/positions/${encodeURIComponent(id)}/close`,
      body,
    ),
  deletePosition: (id: string) => del<{ deleted: string }>(`/api/positions/${encodeURIComponent(id)}`),
  importPreview: (text: string, mapping?: Record<string, string>) =>
    post<ImportPreview>("/api/positions/import", { text, mapping }),
  importCommit: (rows: ImportCommitRow[], kind: Kind) =>
    post<ImportCommitResponse>("/api/positions/import/commit", { rows, kind }),
  exportPositions: () => get<Record<string, unknown>>("/api/positions/export"),

  plan: (ticker: string, o: { asOf?: string; entry?: number; stop?: number; target?: number } = {}) => {
    const params = new URLSearchParams();
    if (o.asOf) params.set("as_of", o.asOf);
    if (o.entry) params.set("entry", String(o.entry));
    if (o.stop) params.set("stop", String(o.stop));
    if (o.target) params.set("target", String(o.target));
    const q = params.toString();
    return get<TradePlan>(`/api/plan/${encodeURIComponent(ticker)}${q ? `?${q}` : ""}`);
  },

  system: () => get<SystemStatus>("/api/system"),

  // ── Legacy journal/runs/report routes (kept for Phase A reuse) ────────────
  journalTree: (market: string) =>
    get<JournalTree>(`/api/journals?market=${encodeURIComponent(market)}`),

  journalDetail: (market: string, ticker: string, date: string, attempts: "latest" | "all" = "all") =>
    get<JournalDetail>(
      `/api/journals/${encodeURIComponent(market)}/${encodeURIComponent(ticker)}/${date}?attempts=${attempts}`,
    ),

  summary: () => get<SummaryResponse>("/api/reports/summary"),

  runs: () => get<{ runs: RunInfo[] }>("/api/runs"),

  startRun: async (body: RunRequest): Promise<string> => {
    const data = await post<{ run_id: string }>("/api/runs", body);
    return data.run_id;
  },

  // ── Phase 0 plumbing ─────────────────────────────────────────────────────
  snapshot: (ticker: string, asOf?: string) => {
    const q = asOf ? `?as_of=${encodeURIComponent(asOf)}` : "";
    return get<Snapshot>(`/api/snapshot/${encodeURIComponent(ticker)}${q}`);
  },

  ohlcv: (ticker: string, opts: { asOf?: string; lookbackDays?: number } = {}) => {
    const params = new URLSearchParams();
    if (opts.asOf) params.set("as_of", opts.asOf);
    if (opts.lookbackDays) params.set("lookback_days", String(opts.lookbackDays));
    const q = params.toString();
    return get<OhlcvResponse>(`/api/ohlcv/${encodeURIComponent(ticker)}${q ? `?${q}` : ""}`);
  },

  decisions: (
    ticker: string,
    opts: { from?: string; to?: string; includeLive?: boolean; sources?: string } = {},
  ) => {
    const params = new URLSearchParams();
    if (opts.from) params.set("from", opts.from);
    if (opts.to) params.set("to", opts.to);
    if (opts.includeLive === false) params.set("include_live", "false");
    if (opts.sources) params.set("sources", opts.sources);
    const q = params.toString();
    return get<DecisionsResponse>(`/api/decisions/${encodeURIComponent(ticker)}${q ? `?${q}` : ""}`);
  },

  analyze: (
    ticker: string,
    body: {
      market?: "nasdaq" | "nepse";
      as_of?: string;
      max_debate_rounds?: number;
      persist?: boolean;
      holding_mode?: "entry" | "manage";
      horizon_days?: number;
    } = {},
  ) => post<AnalyzeResponse>(`/api/analyze/${encodeURIComponent(ticker)}`, body),

  triggersAll: (asOf?: string) => {
    const q = asOf ? `?as_of=${encodeURIComponent(asOf)}` : "";
    return get<TriggersIndex>(`/api/triggers${q}`);
  },

  triggersFor: (ticker: string, asOf?: string) => {
    const q = asOf ? `?as_of=${encodeURIComponent(asOf)}` : "";
    return get<TriggersForTicker>(`/api/triggers/${encodeURIComponent(ticker)}${q}`);
  },

  // ── Phase E trust features ─────────────────────────────────────────────
  postOverride: (body: OverrideBody) =>
    post<{ stored: OverrideRow }>("/api/overrides", body),

  overrides: (opts: { ticker?: string; limit?: number } = {}) => {
    const params = new URLSearchParams();
    if (opts.ticker) params.set("ticker", opts.ticker);
    if (opts.limit) params.set("limit", String(opts.limit));
    const q = params.toString();
    return get<{ n: number; overrides: OverrideRow[] }>(`/api/overrides${q ? `?${q}` : ""}`);
  },

  calibration: (horizon = 5) =>
    get<CalibrationResponse>(`/api/calibration?horizon=${horizon}`),

  costToday: () => get<CostTodayResponse>("/api/cost/today"),

  abstention: () => get<AbstentionResponse>("/api/analytics/abstention"),

  // ── Phase C ownership + news ───────────────────────────────────────────
  ownership: (ticker: string, limit = 10) =>
    get<OwnershipResponse>(`/api/ownership/${encodeURIComponent(ticker)}?limit=${limit}`),

  news: (ticker: string, opts: { days?: number; limit?: number; fresh?: boolean } = {}) => {
    const params = new URLSearchParams();
    if (opts.days) params.set("days", String(opts.days));
    if (opts.limit) params.set("limit", String(opts.limit));
    if (opts.fresh) params.set("fresh", "1");
    const q = params.toString();
    return get<NewsResponse>(`/api/news/${encodeURIComponent(ticker)}${q ? `?${q}` : ""}`);
  },

  // ── Watchlist CRUD ─────────────────────────────────────────────────────
  watchlist: () => get<{ tickers: string[] }>("/api/watchlist"),
  addToWatchlist: (ticker: string) =>
    post<{ tickers: string[] }>("/api/watchlist", { ticker }),
  removeFromWatchlist: (ticker: string) =>
    fetch(`/api/watchlist/${encodeURIComponent(ticker)}`, { method: "DELETE" }).then(
      async (res) => {
        if (!res.ok) {
          const err = await res.json().catch(() => ({ detail: res.statusText }));
          throw new Error(String(err.detail ?? res.statusText));
        }
        return res.json() as Promise<{ tickers: string[] }>;
      },
    ),

  // ── Why is it moving? (0 tokens) + optional one-call narrative ────────
  explain: (ticker: string) => get<ExplainResponse>(`/api/explain/${encodeURIComponent(ticker)}`),
  explainMarket: () => get<MarketExplain>("/api/explain/market"),
  narrate: (ticker: string) =>
    post<ExplainNarrative>(`/api/explain/${encodeURIComponent(ticker)}/narrate`, {}),

  // ── Analog setups / forward ledger / cost estimate ─────────────────────
  analog: (ticker: string, k = 30) =>
    get<AnalogResponse>(`/api/analog/${encodeURIComponent(ticker)}?k=${k}`),

  ledgerSummary: () => get<LedgerSummary>("/api/ledger/summary"),
  ledgerScore: () => post<LedgerSummary>("/api/ledger/score", {}),

  analyzeEstimate: (ticker: string) =>
    get<AnalyzeEstimate>(`/api/analyze/estimate/${encodeURIComponent(ticker)}`),

  // Force-refresh triggers (bypass the 15-min backend cache).
  triggersAllForce: () => get<TriggersIndex>("/api/triggers?force=1"),

  // ── Trader desk: brief / alerts / regime ───────────────────────────────
  brief: () => get<Brief>("/api/brief"),
  alerts: (o: { since?: string; unacked?: boolean; limit?: number } = {}) => {
    const q = new URLSearchParams();
    if (o.since) q.set("since", o.since);
    if (o.unacked) q.set("unacked", "true");
    if (o.limit) q.set("limit", String(o.limit));
    const s = q.toString();
    return get<AlertsResponse>(`/api/alerts${s ? `?${s}` : ""}`);
  },
  ackAlert: (id: string) => post<{ acked: string }>(`/api/alerts/${encodeURIComponent(id)}/ack`, {}),
  ackAllAlerts: () => post<{ acked: number }>("/api/alerts/ack-all", {}),
  /** Always a dry run from the UI: computes the delivery text, sends/stores nothing. */
  alertsDryRun: () => post<AlertRunResponse>("/api/alerts/run?dry_run=true", {}),
  testChannel: (channel: "telegram" | "email") =>
    post<{ channel: string; status: string }>(`/api/alerts/test/${channel}`, {}),
  regime: (force = false) => get<Regime>(`/api/regime${force ? "?force=true" : ""}`),

  // ── Rule strategies + weekly review (M5/M6, zero LLM) ─────────────────
  rulesSummary: () => get<RulesSummary>("/api/strategies/summary?curves=true"),
  ruleSignals: (tickers?: string[]) =>
    get<RuleSignalsResponse>(
      `/api/strategies/signals${tickers && tickers.length ? `?tickers=${encodeURIComponent(tickers.join(","))}` : ""}`,
    ),
  review: (asOf?: string) => get<Review>(`/api/review${asOf ? `?as_of=${asOf}` : ""}`),
  /** Always a dry run from the UI: composes the weekly message, sends nothing. */
  reviewDryRun: () => post<ReviewSendResponse>("/api/review/send?dry_run=true", {}),
};
