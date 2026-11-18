/* Client-side indicator math for the chart overlays.
   The server already computes a full IndicatorSnapshot (argos/indicators/engine.py),
   but the chart needs per-bar values to draw overlays and sub-panes, not just
   today's values. Definitions match TradingView defaults:
     - SMA: simple arithmetic mean of closes
     - RSI(14): Wilder smoothing (SMA seed over first `period` deltas, then
       (n-1)/n recursion); RSI = 100 when there are no down moves
     - Bollinger(20, 2): SMA middle, population std (ddof=0) bands
     - MACD(12, 26, 9): EMA seeded with the SMA of the first `period` closes
   Callers should pass extra warm-up history and only *display* the recent
   window so the first values on screen are not seed artefacts. */

import type { OhlcvBar } from "../types/snapshot";

export interface Point {
  time: string; // ISO YYYY-MM-DD; lightweight-charts accepts this as a time
  value: number;
}

export function sma(bars: OhlcvBar[], period: number): Point[] {
  const out: Point[] = [];
  if (bars.length < period) return out;
  let sum = 0;
  for (let i = 0; i < bars.length; i++) {
    sum += bars[i].close;
    if (i >= period) sum -= bars[i - period].close;
    if (i >= period - 1) out.push({ time: bars[i].date, value: sum / period });
  }
  return out;
}

function rsiFrom(avgGain: number, avgLoss: number): number {
  if (avgLoss === 0) return avgGain === 0 ? 50 : 100;
  const rs = avgGain / avgLoss;
  return 100 - 100 / (1 + rs);
}

export function rsi(bars: OhlcvBar[], period = 14): Point[] {
  const out: Point[] = [];
  if (bars.length <= period) return out;
  let avgGain = 0;
  let avgLoss = 0;
  for (let i = 1; i <= period; i++) {
    const d = bars[i].close - bars[i - 1].close;
    if (d >= 0) avgGain += d;
    else avgLoss -= d;
  }
  avgGain /= period;
  avgLoss /= period;
  out.push({ time: bars[period].date, value: rsiFrom(avgGain, avgLoss) });
  for (let i = period + 1; i < bars.length; i++) {
    const d = bars[i].close - bars[i - 1].close;
    const gain = d > 0 ? d : 0;
    const loss = d < 0 ? -d : 0;
    avgGain = (avgGain * (period - 1) + gain) / period;
    avgLoss = (avgLoss * (period - 1) + loss) / period;
    out.push({ time: bars[i].date, value: rsiFrom(avgGain, avgLoss) });
  }
  return out;
}

export interface BollingerPoint {
  time: string;
  upper: number;
  middle: number;
  lower: number;
}

export function bollinger(bars: OhlcvBar[], period = 20, mult = 2): BollingerPoint[] {
  const out: BollingerPoint[] = [];
  if (bars.length < period) return out;
  for (let i = period - 1; i < bars.length; i++) {
    let sum = 0;
    for (let j = i - period + 1; j <= i; j++) sum += bars[j].close;
    const mean = sum / period;
    let sq = 0;
    for (let j = i - period + 1; j <= i; j++) {
      const d = bars[j].close - mean;
      sq += d * d;
    }
    const sd = Math.sqrt(sq / period); // population std, matches TradingView
    out.push({ time: bars[i].date, upper: mean + mult * sd, middle: mean, lower: mean - mult * sd });
  }
  return out;
}

/** EMA over a numeric series, seeded with the SMA of the first `period`
    values. Returns an array aligned to the input (NaN before the seed). */
function emaSeries(values: number[], period: number): number[] {
  const out = new Array<number>(values.length).fill(NaN);
  if (values.length < period) return out;
  const k = 2 / (period + 1);
  let seed = 0;
  for (let i = 0; i < period; i++) seed += values[i];
  let prev = seed / period;
  out[period - 1] = prev;
  for (let i = period; i < values.length; i++) {
    prev = values[i] * k + prev * (1 - k);
    out[i] = prev;
  }
  return out;
}

export interface MacdPoint {
  time: string;
  macd: number;
  signal: number;
  hist: number;
}

export function macd(bars: OhlcvBar[], fast = 12, slow = 26, signalPeriod = 9): MacdPoint[] {
  const closes = bars.map((b) => b.close);
  const ef = emaSeries(closes, fast);
  const es = emaSeries(closes, slow);
  const line: number[] = [];
  const lineIdx: number[] = [];
  for (let i = 0; i < closes.length; i++) {
    if (!Number.isNaN(ef[i]) && !Number.isNaN(es[i])) {
      line.push(ef[i] - es[i]);
      lineIdx.push(i);
    }
  }
  const sig = emaSeries(line, signalPeriod);
  const out: MacdPoint[] = [];
  for (let j = 0; j < line.length; j++) {
    if (Number.isNaN(sig[j])) continue;
    out.push({ time: bars[lineIdx[j]].date, macd: line[j], signal: sig[j], hist: line[j] - sig[j] });
  }
  return out;
}
