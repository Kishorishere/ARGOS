/* Types for the trader-desk brief, alerts and market regime APIs
   (GET /api/brief, /api/alerts, /api/regime). All pct/returns are DECIMAL. */
import type { Book } from "./positions";

export type Severity = "high" | "medium" | "low";
export type AlertKind = "real" | "paper" | "watch" | "book" | "market";

export interface Alert {
  rule: string;
  ticker: string;
  severity: Severity;
  message: string;
  session_date: string;
  level: string;
  kind: AlertKind;
  payload: Record<string, unknown>;
  dedupe_key: string;
}

export interface StoredAlert extends Alert {
  id: string;
  created_at: string;
  channels: Record<string, string>;
  ack_at: string | null;
}

export interface AlertsResponse {
  alerts: StoredAlert[];
  n_unacked: number;
}

export interface AlertRunResponse {
  ran: boolean;
  reason?: string;
  kind?: string;
  dry_run?: boolean;
  session_date?: string;
  n_alerts?: number;
  n_new?: number;
  stored?: number;
  channels?: Record<string, string>;
  message?: string;
}

export interface SectorRS {
  etf: string;
  ret_20d: number;
  ret_60d: number;
  rs_20d: number;
  rs_60d: number;
  above_sma50: boolean;
  score: number;
  rank: number;
}

export interface IndexTrend {
  close: number;
  sma50: number;
  sma200: number;
  ret_20d: number | null;
}

export type RegimeLabel = "risk-on" | "neutral" | "risk-off";

export interface Regime {
  ok: boolean;
  error?: string;
  as_of?: string;
  bar_date?: string;
  label?: RegimeLabel;
  since?: string | null;
  reasons?: string[];
  spy?: IndexTrend;
  qqq?: IndexTrend | null;
  vix?: { level: number | null; pct_1y: number | null };
  breadth?: { above_sma50: number; of: number };
  sectors?: SectorRS[];
  thresholds?: Record<string, number>;
  note?: string;
}

export interface BriefWatchRow {
  ticker: string;
  held: boolean;
  last: number | null;
  bar_date: string | null;
  earnings: { date: string; sessions_away: number | null } | null;
  setup: boolean;
  reasons: string[];
  error: string | null;
}

export interface Brief {
  generated_at: string;
  as_of: string;
  session_date: string;
  last_completed_session: string;
  regime: Regime;
  books: { real: Book; paper: Book };
  act_today: Alert[];
  alerts: Alert[];
  positions: {
    n_open_real: number;
    n_open_paper: number;
    heat_pct: number | null;
    heat_cap_pct: number | null;
    unrealized_pnl: number | null;
    pnl_if_all_stops_hit: number | null;
    closest_to_stop: { ticker: string; dist_to_stop_r: number; stop: number; mark: number | null }[];
  };
  risk: {
    over_heat_cap: boolean | null;
    over_sector_cap: string[] | null;
    remaining_risk_budget: number | null;
    earnings_inside_holds: { ticker: string; kind: string; earnings: string; sessions_away: number }[];
  };
  watchlist: BriefWatchRow[];
  /** "why things moved" — argos/explain.py, 0 tokens; null when BRIEF_MOVES=0 */
  moves?: {
    market: { summary?: string; leaders?: string[]; laggards?: string[]; error?: string } | null;
    tickers: { ticker: string; line?: string; own_z?: number | null; own_label?: string | null;
               total_pct?: number | null; error?: string }[];
  } | null;
  scoreboard: {
    n_total?: number;
    n_scored?: number;
    preliminary?: boolean;
    hit_rate_5d?: number | null;
    base_rate_5d?: number | null;
    n_5d?: number | null;
    error?: string;
  };
  disclaimer: string;
  duration_s: number | null;
  new_alert_keys: string[];
  text: string;
  llm_summary?: { ok: boolean; bullets?: string[]; confidence?: number; reasoning?: string; error?: string };
}
