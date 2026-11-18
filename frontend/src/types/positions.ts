/* Trader desk — settings + positions (GET/PUT /api/settings, /api/positions).
   All *_pct fields are DECIMAL fractions (0.01 = 1%). */

export interface AlertChannels {
  dashboard: boolean;
  telegram: boolean;
  email: boolean;
}

export interface Settings {
  schema_version: number;
  equity: number;
  equity_asof: string | null;
  risk_pct: number;
  max_open_risk_pct: number;
  max_sector_pct: number;
  stop_atr_mult: number;
  target_r: number;
  trail_atr_mult: number | null;
  time_stop_bars: number;
  near_stop_r: number;
  alert_channels: AlertChannels;
  brief_times_et: string[];
  watchlist_alerts: boolean;
}

export interface SettingsResponse {
  settings: Settings;
  channels_configured: { telegram: boolean; email: boolean };
}

export type Kind = "real" | "paper";
export type ExitReason = "stop" | "target" | "trailing" | "time" | "manual" | "earnings" | "other";

export interface StopHistoryEntry {
  at: string;
  stop: number;
  from?: number;
  why: string;
}

export interface Position {
  id: string;
  ticker: string;
  side: "long";
  kind: Kind;
  qty: number;
  entry_price: number;
  entry_date: string;
  initial_stop: number;
  stop: number;
  target: number | null;
  trail_atr_mult: number | null;
  highest_close: number | null;
  time_stop_bars: number | null;
  sector: string | null;
  status: "open" | "closed";
  exit_price?: number | null;
  exit_date?: string | null;
  exit_reason?: string | null;
  fees: number;
  notes: string;
  source: "manual" | "csv" | "plan";
  plan_id: string | null;
  split_factor_applied: number;
  splits_applied: string[];
  stop_history: StopHistoryEntry[];
  created_at: string;
  updated_at: string;
}

export interface MarkedPosition extends Position {
  mark?: number;
  mark_asof?: string | null;
  stale?: boolean;
  atr?: number | null;
  notional?: number;
  unrealized_pnl?: number;
  unrealized_r?: number;
  dist_to_stop_r?: number;
  dist_to_stop_atr?: number | null;
  dist_to_target_r?: number | null;
  bars_held?: number;
  time_stop_due?: boolean;
  stop_touched?: boolean;
  target_touched?: boolean;
  gap_atr?: number | null;
  below_stop?: boolean;
  stop_raised?: boolean;
  stop_before_refresh?: number;
  trail_level?: number | null;
  weight_pct?: number;
  error?: string | null;
}

export interface ClosedPosition extends Position {
  realized_pnl: number | null;
  realized_r: number | null;
}

export interface Book {
  sizing_equity: number;
  realized_pnl: number;
  unrealized_pnl: number;
  n_open: number;
  heat: number;
  heat_pct: number | null;
  heat_cap_pct: number;
  remaining_risk_budget: number;
  pnl_if_all_stops_hit: number;
  giveback_if_all_stops_hit: number;
  notional: number;
  exposure_pct: number | null;
  cash_estimate: number;
  sector_exposure_pct: Record<string, number>;
  sector_cap_pct: number;
  over_sector_cap: string[];
  over_heat_cap: boolean;
}

export interface PositionsResponse {
  as_of: string;
  session_date: string;
  last_completed_session: string;
  positions: MarkedPosition[];
  closed: ClosedPosition[];
  books: { real: Book; paper: Book };
  persisted_updates: number;
  pending_updates: number;
}

export interface PositionIn {
  ticker: string;
  kind: Kind;
  qty: number;
  entry_price: number;
  entry_date: string;
  stop?: number | null;
  target?: number | null;
  trail_atr_mult?: number | null;
  time_stop_bars?: number | null;
  fees?: number;
  notes?: string;
  source?: "manual" | "csv" | "plan";
  plan_id?: string | null;
}

export interface PositionPatch {
  stop?: number;
  target?: number;
  trail_atr_mult?: number;
  time_stop_bars?: number;
  notes?: string;
  qty?: number;
}

export interface PositionCloseBody {
  exit_price: number;
  exit_date: string;
  exit_reason: ExitReason;
  fees?: number;
}

export interface ImportPreviewRow {
  line: number;
  ticker: string;
  qty: number;
  entry_price: number | null;
  entry_date: string | null;
  warnings: string[];
}

export interface ImportPreview {
  ok: boolean;
  error?: string;
  first_lines?: string[];
  header_line?: number;
  header?: string[];
  mapping?: Record<string, string>;
  rows?: ImportPreviewRow[];
  skipped?: { line: number; symbol: string; reason: string }[];
  note?: string;
}

export interface ImportCommitRow {
  ticker: string;
  qty: number;
  entry_price: number;
  entry_date?: string | null;
  stop?: number | null;
}

export interface ImportCommitResponse {
  created: Position[];
  errors: { ticker: string; error: string }[];
}
