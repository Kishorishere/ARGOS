/* "Why is it moving?" — argos/explain.py (0 tokens) + optional narrative. */

export interface AttributionWindow {
  sessions: number;
  start: string;
  end: string;
  total_pct: number;
  market_pct: number;
  sector_pct: number;
  own_pct: number;
  own_z: number | null;
  own_label: "normal" | "unusual" | null;
  market_raw_pct: number;
}

export interface ExplainHeadline {
  id: string;
  session: string | null;
  datetime: string;
  headline: string;
  source: string;
  url: string;
  material: boolean;
}

export interface RuleState {
  rule?: string;
  date?: string;
  want?: number;
  state?: "entry" | "hold" | "exit" | "flat";
  oos_beats_bh_on?: string[];
  oos_worse_on?: string[];
  oos_mean_sharpe_diff?: number | null;
  oos_smaller_max_dd_on?: string[];
  error?: string;
}

export interface ExplainResponse {
  ticker: string;
  as_of: string;
  ok: boolean;
  error?: string;
  tokens: number;
  generated_at: string;
  sector: { name: string | null; etf: string | null };
  attribution?: {
    ok: boolean;
    error?: string;
    model?: {
      alpha_daily: number;
      beta_market: number;
      beta_sector: number | null;
      resid_sigma_daily_pct: number;
      fit_sessions: number;
      fit_start: string;
      fit_end: string;
    };
    windows?: Record<string, AttributionWindow>;
  };
  activity?: {
    volume_vs_20d: number | null;
    gap_atr: number | null;
    range_atr: number | null;
    atr: number;
    last_close: number;
    bar_date: string;
  };
  catalysts?: {
    headlines: ExplainHeadline[];
    earnings: string[];
    next_earnings: string | null;
    errors: string[];
  };
  direction?: {
    banner: string;
    trend: Record<string, { value: number; above: boolean; slope_10d_pct: number }>;
    trend_label: "up" | "down" | "mixed";
    regime: { label?: string; since?: string | null; reasons?: string[]; error?: string } | null;
    rules: RuleState[];
    analog_skill: { rank_ic: number; ci95: [number, number]; n: number } | null;
  };
  levels?: {
    nearest_resistance?: number | null;
    nearest_support?: number | null;
    high_20d?: number | null;
    low_20d?: number | null;
    stop_2atr?: number;
    error?: string;
  };
  summary?: string;
  narrate_estimate_tokens?: number;
}

export interface ExplainNarrative {
  ticker: string;
  as_of: string;
  estimate_tokens: number;
  bullets: string[];
  unexplained: boolean;
  confidence: number;
  reasoning: string;
  memo: { hit: boolean; key: string };
  tokens: number;
}

export interface MarketExplain {
  as_of: string;
  tokens: number;
  summary: string;
  leaders: string[];
  laggards: string[];
  vix?: { level: number; chg_1d: number };
}
