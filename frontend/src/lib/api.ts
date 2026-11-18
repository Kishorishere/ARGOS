import type {
  JournalDetail,
  JournalTree,
  RunInfo,
  RunRequest,
  SummaryResponse,
  SystemStatus,
} from "../types/api";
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

export const api = {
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

  news: (ticker: string, opts: { days?: number; limit?: number } = {}) => {
    const params = new URLSearchParams();
    if (opts.days) params.set("days", String(opts.days));
    if (opts.limit) params.set("limit", String(opts.limit));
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

  // ── Analog setups / forward ledger / cost estimate ─────────────────────
  analog: (ticker: string, k = 30) =>
    get<AnalogResponse>(`/api/analog/${encodeURIComponent(ticker)}?k=${k}`),

  ledgerSummary: () => get<LedgerSummary>("/api/ledger/summary"),
  ledgerScore: () => post<LedgerSummary>("/api/ledger/score", {}),

  analyzeEstimate: (ticker: string) =>
    get<AnalyzeEstimate>(`/api/analyze/estimate/${encodeURIComponent(ticker)}`),

  // Force-refresh triggers (bypass the 15-min backend cache).
  triggersAllForce: () => get<TriggersIndex>("/api/triggers?force=1"),
};
