/* GET /api/plan/{ticker} — zero-LLM trade plan (risk management, not a forecast). */

export interface PlanWarning {
  severity: "high" | "medium" | "low";
  code: string;
  message: string;
}

export interface TradePlan {
  plan_id: string;
  ticker: string;
  as_of: string;
  bar_date: string;
  entry: number;
  entry_zone: [number, number];
  stop: number;
  stop_source: string;
  target: number;
  target_source: string;
  risk_per_share: number;
  r_multiple_target: number;
  r_to_resistance: number | null;
  stop_pct: number;
  target_pct: number;
  atr: number | null;
  atr_pct: number | null;
  support: number | null;
  resistance: number | null;
  shares: number;
  risk_dollars: number;
  notional: number;
  sizing: {
    shares: number;
    binding: string;
    caps: Record<string, number>;
    risk_per_share: number;
    per_trade_risk: number;
    risk_allowed: number;
  };
  account: {
    equity: number;
    risk_pct: number;
    remaining_heat: number;
    heat_after_pct: number | null;
    heat_cap_pct: number;
    cash: number;
  };
  sector: string | null;
  trail_atr_mult: number | null;
  time_stop_bars: number;
  hold_end: string;
  earnings: { date: string; sessions_away: number; inside_hold: boolean } | null;
  regime: { label?: string } | null;
  warnings: PlanWarning[];
  edge_note: string;
}

/* Horizontal levels drawn on the price chart. */
export interface ChartLevel {
  entry?: number;
  stop?: number;
  target?: number;
  zone?: [number, number];
  label?: string;
}
