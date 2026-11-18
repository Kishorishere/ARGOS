/* Rule-strategy backtests (GET /api/strategies/summary, /api/strategies/signals).
   All returns / drawdowns / exposure are DECIMAL fractions. */

export type RuleName = "buy_hold" | "faber_10m" | "trend_50_200" | "rsi2";
export type BtWindow = "in_sample" | "out_of_sample";

export interface VsBuyHold {
  sharpe_diff: number;
  sharpe_diff_ci95: [number, number];
  p_rule_better: number;
  maxdd_diff_ci95: [number, number];
}

export interface Deflated {
  deflated_probability: number;
  verdict: string;
  sharpe?: number;
  expected_max_sharpe?: number;
  n_trials?: number;
}

export interface RuleRow {
  ticker: string;
  window: BtWindow;
  rule: RuleName;
  gated: boolean;
  cost_bps: number;
  n_days?: number;
  start?: string;
  end?: string;
  total_return?: number;
  cagr?: number | null;
  vol?: number;
  sharpe?: number;
  sortino?: number | null;
  max_dd?: number;
  calmar?: number | null;
  exposure?: number | null;
  n_trades?: number;
  win_rate?: number | null;
  avg_trade?: number | null;
  stop_exits?: number;
  sharpe_ci95?: [number | null, number | null];
  vs_buy_hold?: VsBuyHold | Record<string, never>;
  deflated?: Deflated;
}

export interface RuleVerdict {
  n_tickers: number;
  beats_bh_sharpe_ci: string[];
  worse_than_bh_ci: string[];
  mean_sharpe_diff: number;
  dsr_real: string[];
  smaller_max_dd: string[];
  mean_exposure: number;
}

export interface RuleSignal {
  rule: RuleName;
  date: string;
  want: number;
  state: "entry" | "hold" | "exit" | "flat";
}

export interface RulesSummary {
  question: string;
  generated_at: string;
  protocol: {
    in_sample: [string, string];
    out_of_sample: [string, string];
    fills: string;
    costs_bps_per_side: number[];
    base_cost_bps: number;
    n_trials_for_dsr: number;
    bootstrap: string;
    sizing: string;
    parameters: string;
  };
  tickers: string[];
  results: RuleRow[];
  verdicts_oos: Record<string, RuleVerdict>;
  oos_curves_weekly?: Record<string, Record<string, [string, number][]>>;
  today_signals?: Record<string, RuleSignal[]>;
}

export interface RuleSignalsResponse {
  tickers: { ticker: string; signals: RuleSignal[]; error?: string }[];
  rule_verdicts_oos: Record<string, RuleVerdict>;
  note: string;
}
