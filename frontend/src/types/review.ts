/* Weekly review (GET /api/review). */
import type { ClosedPosition, Kind } from "./positions";

export interface TradeStats {
  n: number;
  win_rate: number | null;
  expectancy_r: number | null;
  avg_win_r: number | null;
  avg_loss_r: number | null;
  total_r: number;
  pnl: number;
  profit_factor: number | null;
  avg_hold_sessions: number | null;
  exit_reasons: Record<string, number>;
}

export interface BookReview {
  week: TradeStats;
  all_time: TradeStats;
  opened_this_week: number;
}

export interface DisciplineFlag {
  ticker: string;
  kind: Kind;
  at: string;
  issue: string;
}

export interface OverrideScoreRow {
  ticker: string;
  as_of: string;
  user_action?: string;
  committee_action?: string;
  fwd_5: number | null;
  user_right: boolean | null;
  committee_right: boolean | null;
  user_reason?: string;
}

export interface LedgerWeekSource {
  n: number;
  n_long: number;
  n_right_5d: number;
  n_scored_5d: number;
}

export interface LedgerH5 {
  n: number;
  n_realized_all?: number;
  hit_rate: number | null;
  base_rate: number | null;
  mean_ret: number | null;
}

export interface Review {
  week: { start: string; end: string };
  real: BookReview;
  paper: BookReview;
  closed_this_week: ClosedPosition[];
  discipline: DisciplineFlag[];
  overrides: {
    n: number;
    n_scored: number;
    user_hit_rate: number | null;
    committee_hit_rate: number | null;
    rows: OverrideScoreRow[];
    preliminary: boolean;
  };
  ledger_week: Record<string, LedgerWeekSource> | { error: string };
  ledger_all?: Record<string, LedgerH5 | null | undefined>;
  note: string;
  text: string;
}

export interface ReviewSendResponse {
  ran: boolean;
  kind: string;
  dry_run: boolean;
  channels: Record<string, string>;
  message: string;
}
