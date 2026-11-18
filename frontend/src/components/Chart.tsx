/* Price chart — one lightweight-charts v5 instance with native panes:
     pane 0: candles + MA20/50/200 + Bollinger(20,2) + volume overlay
     pane 1: RSI(14), scale pinned 0–100, 30/70 guides
     pane 2: MACD(12,26,9) — optional toggle
   The chart and every series are created ONCE per mount. Data, markers and
   toggles are pushed into the existing series, so a late-arriving decisions
   fetch (or any parent re-render) never tears down the canvas or resets the
   user's zoom. The visible range is only reset when the ticker changes.

   Indicators are computed on ~665 calendar days of history and the chart
   shows the most recent year, so MA200 / RSI seeds are valid on screen. */

import { useEffect, useMemo, useRef, useState } from "react";
import {
  CandlestickSeries,
  HistogramSeries,
  type IChartApi,
  type IPriceLine,
  type ISeriesApi,
  type ISeriesMarkersPluginApi,
  LineSeries,
  LineStyle,
  type MouseEventParams,
  type SeriesMarker,
  type Time,
  createChart,
  createSeriesMarkers,
} from "lightweight-charts";
import { api } from "../lib/api";
import type { DecisionRow, OhlcvBar } from "../types/snapshot";
import type { ChartLevel } from "../types/plan";
import { Chip, Panel } from "./ui";
import { bollinger, macd, rsi, sma } from "../lib/indicators";
import { fmt } from "../lib/pick";
import JournalDrawer from "./JournalDrawer";

const COLORS = {
  up: "#059669",
  down: "#dc2626",
  volUp: "#05966940",
  volDown: "#dc262640",
  ma20: "#2563eb",
  ma50: "#d97706",
  ma200: "#7c3aed",
  bb: "#0891b2",
  rsi: "#374151",
  macd: "#2563eb",
  macdSignal: "#d97706",
  grid: "#00000010",
  text: "#6b7280",
  bg: "transparent",
  entry: "#2563eb",
  zone: "#2563eb80",
} as const;

/* Calendar-day lookback: one displayed year + ~300 days of warm-up so the
   200-bar MA is defined across the whole visible window. */
const LOOKBACK_DAYS = 665;
const VISIBLE_DAYS = 365;

const BASE_HEIGHT = 520;   // price + RSI
const MACD_HEIGHT = 120;   // added when MACD pane is on

type Toggles = { bb: boolean; volume: boolean; macd: boolean; plan: boolean };

export default function Chart({ ticker, levels }: { ticker: string; levels?: ChartLevel[] }) {
  const [bars, setBars] = useState<OhlcvBar[] | null>(null);
  const [decisions, setDecisions] = useState<DecisionRow[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const [selected, setSelected] = useState<DecisionRow | null>(null);
  const [toggles, setToggles] = useState<Toggles>({ bb: true, volume: true, macd: false, plan: true });

  useEffect(() => {
    let alive = true;
    setBars(null);
    setDecisions([]);
    setErr(null);
    setSelected(null);
    api
      .ohlcv(ticker, { lookbackDays: LOOKBACK_DAYS })
      .then((o) => alive && setBars(o.ohlcv))
      .catch((e: Error) => alive && setErr(e.message));
    api
      .decisions(ticker)
      .then((d) => alive && setDecisions(d.decisions))
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, [ticker]);

  const flip = (k: keyof Toggles) => setToggles((t) => ({ ...t, [k]: !t[k] }));

  return (
    <Panel
      title={`${ticker} · chart`}
      right={
        <div className="flex items-center gap-2">
          <LegendDot color={COLORS.ma20} label="MA20" />
          <LegendDot color={COLORS.ma50} label="MA50" />
          <LegendDot color={COLORS.ma200} label="MA200" />
          <ToggleBtn on={toggles.bb} onClick={() => flip("bb")} color={COLORS.bb} label="BB 20·2" />
          <ToggleBtn on={toggles.volume} onClick={() => flip("volume")} color="#9ca3af" label="Vol" />
          <ToggleBtn on={toggles.macd} onClick={() => flip("macd")} color={COLORS.macd} label="MACD" />
          <ToggleBtn on={toggles.plan} onClick={() => flip("plan")} color={COLORS.entry} label="Plan" />
          <span className="inline-block w-[74px] text-right">
            <Chip tone="data">{bars ? `${bars.length} bars` : "— bars"}</Chip>
          </span>
          <Chip tone="neutral">{decisions.length} decisions</Chip>
        </div>
      }
    >
      <ChartCanvas
        ticker={ticker}
        bars={bars}
        decisions={decisions}
        toggles={toggles}
        err={err}
        onSelect={setSelected}
        levels={levels}
      />
      {selected && (
        <JournalDrawer ticker={ticker} decision={selected} onClose={() => setSelected(null)} />
      )}
    </Panel>
  );
}

function LegendDot({ color, label }: { color: string; label: string }) {
  return (
    <span className="flex items-center gap-1 text-[10px] uppercase tracking-widest text-faint">
      <span className="inline-block h-1.5 w-3" style={{ background: color }} />
      {label}
    </span>
  );
}

function ToggleBtn({
  on,
  onClick,
  color,
  label,
}: {
  on: boolean;
  onClick: () => void;
  color: string;
  label: string;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={on}
      className={`flex items-center gap-1 border px-1.5 py-px text-[10px] uppercase tracking-widest transition-colors ${
        on ? "border-hairline-2 text-ink" : "border-hairline text-faint opacity-60 hover:opacity-100"
      }`}
    >
      <span className="inline-block h-1.5 w-3" style={{ background: on ? color : "transparent", outline: `1px solid ${color}` }} />
      {label}
    </button>
  );
}

/* Snap a decision date to the nearest bar on/before it (weekly decisions can
   land on non-trading days, which v5 markers would otherwise drop). */
function snapToBar(dates: string[], d: string): string | null {
  if (!dates.length || d < dates[0]) return null;
  let lo = 0;
  let hi = dates.length - 1;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (dates[mid] <= d) lo = mid;
    else hi = mid - 1;
  }
  return dates[lo];
}

function shiftDays(iso: string, days: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

interface SeriesRefs {
  candle: ISeriesApi<"Candlestick">;
  ma20: ISeriesApi<"Line">;
  ma50: ISeriesApi<"Line">;
  ma200: ISeriesApi<"Line">;
  bbU: ISeriesApi<"Line">;
  bbM: ISeriesApi<"Line">;
  bbL: ISeriesApi<"Line">;
  vol: ISeriesApi<"Histogram">;
  rsi: ISeriesApi<"Line">;
}

interface MacdRefs {
  hist: ISeriesApi<"Histogram">;
  line: ISeriesApi<"Line">;
  signal: ISeriesApi<"Line">;
}

function ChartCanvas({
  ticker,
  bars,
  decisions,
  toggles,
  err,
  onSelect,
  levels,
}: {
  ticker: string;
  bars: OhlcvBar[] | null;
  decisions: DecisionRow[];
  toggles: Toggles;
  err: string | null;
  onSelect: (d: DecisionRow) => void;
  levels?: ChartLevel[];
}) {
  const container = useRef<HTMLDivElement>(null);
  const readout = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<SeriesRefs | null>(null);
  const macdRef = useRef<MacdRefs | null>(null);
  const markersRef = useRef<ISeriesMarkersPluginApi<Time> | null>(null);
  const fittedTicker = useRef<string | null>(null);
  const priceLinesRef = useRef<IPriceLine[]>([]);

  // Latest values for handlers subscribed once at mount.
  const barsRef = useRef<OhlcvBar[] | null>(bars);
  const decisionMapRef = useRef<Map<string, DecisionRow>>(new Map());
  const onSelectRef = useRef(onSelect);
  barsRef.current = bars;
  onSelectRef.current = onSelect;

  const ind = useMemo(() => {
    if (!bars || !bars.length) return null;
    return {
      ma20: sma(bars, 20),
      ma50: sma(bars, 50),
      ma200: sma(bars, 200),
      bb: bollinger(bars, 20, 2),
      rsi: rsi(bars, 14),
      macd: macd(bars, 12, 26, 9),
    };
  }, [bars]);

  // ── Create chart + series once ────────────────────────────────────────
  useEffect(() => {
    if (!container.current) return;
    const chart = createChart(container.current, {
      autoSize: true,
      layout: {
        background: { color: COLORS.bg },
        textColor: COLORS.text,
        fontSize: 11,
        panes: { separatorColor: "#e5e7eb", separatorHoverColor: "#d1d5db", enableResize: true },
      },
      grid: { vertLines: { color: COLORS.grid }, horzLines: { color: COLORS.grid } },
      rightPriceScale: { borderColor: COLORS.grid, minimumWidth: 72 },
      timeScale: { borderColor: COLORS.grid, timeVisible: false, secondsVisible: false },
      crosshair: { mode: 1 },
    });
    chartRef.current = chart;

    const line = (color: string, extra: Record<string, unknown> = {}, pane = 0) =>
      chart.addSeries(
        LineSeries,
        { color, lineWidth: 1, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false, ...extra },
        pane,
      );

    const candle = chart.addSeries(CandlestickSeries, {
      upColor: COLORS.up,
      downColor: COLORS.down,
      borderVisible: false,
      wickUpColor: COLORS.up,
      wickDownColor: COLORS.down,
    });
    candle.priceScale().applyOptions({ scaleMargins: { top: 0.06, bottom: 0.22 } });

    const vol = chart.addSeries(HistogramSeries, {
      priceScaleId: "vol",
      priceFormat: { type: "volume" },
      priceLineVisible: false,
      lastValueVisible: false,
    });
    chart.priceScale("vol").applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } });

    const bbU = line(COLORS.bb, { lineWidth: 1 });
    const bbM = line(COLORS.bb, { lineStyle: LineStyle.Dashed });
    const bbL = line(COLORS.bb, { lineWidth: 1 });
    const ma20 = line(COLORS.ma20);
    const ma50 = line(COLORS.ma50);
    const ma200 = line(COLORS.ma200);

    const rsiS = line(COLORS.rsi, {
      lastValueVisible: true,
      crosshairMarkerVisible: true,
      autoscaleInfoProvider: () => ({ priceRange: { minValue: 0, maxValue: 100 } }),
    }, 1);
    rsiS.createPriceLine({ price: 70, color: "#ef4444", lineWidth: 1, lineStyle: LineStyle.Dashed, axisLabelVisible: true, title: "70" });
    rsiS.createPriceLine({ price: 30, color: "#22c55e", lineWidth: 1, lineStyle: LineStyle.Dashed, axisLabelVisible: true, title: "30" });

    const panes = chart.panes();
    if (panes[1]) panes[1].setStretchFactor(0.25);
    if (panes[0]) panes[0].setStretchFactor(0.75);

    seriesRef.current = { candle, ma20, ma50, ma200, bbU, bbM, bbL, vol, rsi: rsiS };
    markersRef.current = createSeriesMarkers(candle, []);

    // Crosshair readout — written straight to the DOM so mouse moves never
    // re-render React.
    const onMove = (param: MouseEventParams<Time>) => {
      const el = readout.current;
      if (!el) return;
      const bar = param.seriesData.get(candle) as
        | { open: number; high: number; low: number; close: number }
        | undefined;
      if (!bar || typeof param.time !== "string") {
        el.textContent = "";
        return;
      }
      const v = param.seriesData.get(vol) as { value: number } | undefined;
      const r = param.seriesData.get(rsiS) as { value: number } | undefined;
      el.textContent =
        `${param.time}  O ${fmt(bar.open)}  H ${fmt(bar.high)}  L ${fmt(bar.low)}  C ${fmt(bar.close)}` +
        (v ? `  V ${(v.value / 1e6).toFixed(1)}M` : "") +
        (r ? `  RSI ${r.value.toFixed(1)}` : "");
    };
    chart.subscribeCrosshairMove(onMove);

    // Click → nearest decision (±3 days) → drawer.
    const onClick = (param: MouseEventParams<Time>) => {
      const t = param.time;
      if (typeof t !== "string") return;
      const map = decisionMapRef.current;
      let hit = map.get(t);
      for (let delta = 1; delta <= 3 && !hit; delta++) {
        hit = map.get(shiftDays(t, -delta)) ?? map.get(shiftDays(t, delta));
      }
      if (hit) onSelectRef.current(hit);
    };
    chart.subscribeClick(onClick);

    return () => {
      chart.unsubscribeCrosshairMove(onMove);
      chart.unsubscribeClick(onClick);
      chart.remove();
      chartRef.current = null;
      seriesRef.current = null;
      macdRef.current = null;
      markersRef.current = null;
      fittedTicker.current = null;
      priceLinesRef.current = [];
    };
  }, []);

  // ── Trade-plan / position levels as price lines (no chart rebuild) ────
  useEffect(() => {
    const candle = seriesRef.current?.candle;
    if (!candle) return;
    for (const pl of priceLinesRef.current) candle.removePriceLine(pl);
    priceLinesRef.current = [];
    if (!toggles.plan || !levels || !levels.length) return;
    const add = (price: number | undefined, color: string, style: LineStyle, title: string, width: 1 | 2 = 1, axis = true) => {
      if (price == null || !Number.isFinite(price)) return;
      priceLinesRef.current.push(
        candle.createPriceLine({ price, color, lineWidth: width, lineStyle: style, axisLabelVisible: axis, title }),
      );
    };
    for (const lv of levels) {
      const tag = lv.label ? `${lv.label} ` : "";
      add(lv.entry, COLORS.entry, LineStyle.Solid, `${tag}entry`, 1);
      add(lv.stop, COLORS.down, LineStyle.Dashed, `${tag}stop`, 2);
      add(lv.target, COLORS.up, LineStyle.Dashed, `${tag}target`, 2);
      // Zone upper bound is the entry itself; draw the lower bound only.
      if (lv.zone && lv.zone[0] !== lv.entry) add(lv.zone[0], COLORS.zone, LineStyle.Dotted, "zone low", 1, false);
    }
  }, [levels, toggles.plan]);

  // ── Push data into existing series ────────────────────────────────────
  useEffect(() => {
    const s = seriesRef.current;
    const chart = chartRef.current;
    if (!s || !chart) return;
    if (!bars || !ind) {
      // New ticker loading — clear so stale candles don't linger.
      for (const series of Object.values(s)) series.setData([]);
      if (macdRef.current) for (const series of Object.values(macdRef.current)) series.setData([]);
      markersRef.current?.setMarkers([]);
      return;
    }
    const pt = (p: { time: string; value: number }) => ({ time: p.time as Time, value: p.value });
    s.candle.setData(bars.map((b) => ({ time: b.date as Time, open: b.open, high: b.high, low: b.low, close: b.close })));
    s.vol.setData(
      bars.map((b) => ({ time: b.date as Time, value: b.volume, color: b.close >= b.open ? COLORS.volUp : COLORS.volDown })),
    );
    s.ma20.setData(ind.ma20.map(pt));
    s.ma50.setData(ind.ma50.map(pt));
    s.ma200.setData(ind.ma200.map(pt));
    s.bbU.setData(ind.bb.map((p) => ({ time: p.time as Time, value: p.upper })));
    s.bbM.setData(ind.bb.map((p) => ({ time: p.time as Time, value: p.middle })));
    s.bbL.setData(ind.bb.map((p) => ({ time: p.time as Time, value: p.lower })));
    s.rsi.setData(ind.rsi.map(pt));
    if (macdRef.current) {
      macdRef.current.hist.setData(
        ind.macd.map((p) => ({ time: p.time as Time, value: p.hist, color: p.hist >= 0 ? COLORS.volUp : COLORS.volDown })),
      );
      macdRef.current.line.setData(ind.macd.map((p) => ({ time: p.time as Time, value: p.macd })));
      macdRef.current.signal.setData(ind.macd.map((p) => ({ time: p.time as Time, value: p.signal })));
    }

    // Reset the visible window only once per ticker.
    if (fittedTicker.current !== ticker) {
      fittedTicker.current = ticker;
      const last = bars[bars.length - 1].date;
      const from = shiftDays(last, -VISIBLE_DAYS);
      if (bars[0].date < from) {
        chart.timeScale().setVisibleRange({ from: from as Time, to: last as Time });
      } else {
        chart.timeScale().fitContent();
      }
    }
  }, [bars, ind, ticker]);

  // ── Decision markers (no chart rebuild) ───────────────────────────────
  useEffect(() => {
    const m = markersRef.current;
    if (!m) return;
    if (!bars || !bars.length) {
      decisionMapRef.current = new Map();
      m.setMarkers([]);
      return;
    }
    const dates = bars.map((b) => b.date);
    const map = new Map<string, DecisionRow>();
    const markers: SeriesMarker<Time>[] = [];
    for (const d of decisions) {
      const snapped = snapToBar(dates, d.as_of);
      if (!snapped || d.as_of > dates[dates.length - 1]) continue;
      map.set(snapped, d);
      map.set(d.as_of, d);
      const action = d.action;
      const skipped = d.gate_skipped;
      const color = skipped ? "#64748b" : action === "buy" ? COLORS.up : action === "sell" ? COLORS.down : "#f59e0b";
      const conf = d.confidence != null ? ` ${Math.round(d.confidence * 100)}%` : "";
      markers.push({
        time: snapped as Time,
        position: action === "sell" ? "aboveBar" : "belowBar",
        color,
        shape: action === "buy" ? "arrowUp" : action === "sell" ? "arrowDown" : "circle",
        text: skipped ? "skip" : (action ?? "?") + conf,
        size: 1,
      });
    }
    markers.sort((a, b) => (String(a.time) < String(b.time) ? -1 : String(a.time) > String(b.time) ? 1 : 0));
    decisionMapRef.current = map;
    m.setMarkers(markers);
  }, [bars, decisions]);

  // ── Toggles ───────────────────────────────────────────────────────────
  useEffect(() => {
    const s = seriesRef.current;
    if (!s) return;
    s.bbU.applyOptions({ visible: toggles.bb });
    s.bbM.applyOptions({ visible: toggles.bb });
    s.bbL.applyOptions({ visible: toggles.bb });
    s.vol.applyOptions({ visible: toggles.volume });
  }, [toggles.bb, toggles.volume]);

  useEffect(() => {
    const chart = chartRef.current;
    if (!chart) return;
    if (toggles.macd && !macdRef.current) {
      const hist = chart.addSeries(HistogramSeries, { priceLineVisible: false, lastValueVisible: false }, 2);
      const line = chart.addSeries(LineSeries, { color: COLORS.macd, lineWidth: 1, priceLineVisible: false, lastValueVisible: false }, 2);
      const signal = chart.addSeries(LineSeries, { color: COLORS.macdSignal, lineWidth: 1, priceLineVisible: false, lastValueVisible: false }, 2);
      macdRef.current = { hist, line, signal };
      const panes = chart.panes();
      panes[0]?.setStretchFactor(0.6);
      panes[1]?.setStretchFactor(0.2);
      panes[2]?.setStretchFactor(0.2);
      if (ind) {
        hist.setData(ind.macd.map((p) => ({ time: p.time as Time, value: p.hist, color: p.hist >= 0 ? COLORS.volUp : COLORS.volDown })));
        line.setData(ind.macd.map((p) => ({ time: p.time as Time, value: p.macd })));
        signal.setData(ind.macd.map((p) => ({ time: p.time as Time, value: p.signal })));
      }
    } else if (!toggles.macd && macdRef.current) {
      const { hist, line, signal } = macdRef.current;
      chart.removeSeries(hist);
      chart.removeSeries(line);
      chart.removeSeries(signal);
      macdRef.current = null;
      if (chart.panes().length > 2) chart.removePane(2);
      const panes = chart.panes();
      panes[0]?.setStretchFactor(0.75);
      panes[1]?.setStretchFactor(0.25);
    }
  }, [toggles.macd, ind]);

  const last = bars && bars.length ? bars[bars.length - 1] : null;
  const prev = bars && bars.length >= 2 ? bars[bars.length - 2] : null;
  const changePct = last && prev && prev.close ? ((last.close - prev.close) / prev.close) * 100 : null;
  const height = BASE_HEIGHT + (toggles.macd ? MACD_HEIGHT : 0);

  return (
    <div className="space-y-2 px-3 py-3">
      {/* Fixed-height header row so nothing shifts when data lands. */}
      <div className="flex h-6 items-baseline gap-3">
        <span className="label-micro text-faint">last</span>
        <span className="w-[80px] text-ink tabular-nums text-[16px] font-medium">{last ? fmt(last.close) : "—"}</span>
        <span
          className={`w-[60px] text-[12px] tabular-nums ${
            changePct == null ? "text-faint" : changePct >= 0 ? "text-bull" : "text-bear"
          }`}
        >
          {changePct == null ? "—" : `${changePct >= 0 ? "+" : ""}${changePct.toFixed(2)}%`}
        </span>
        <span className="text-faint text-[10px] uppercase tracking-widest">
          {bars && bars.length ? `${bars[0].date} → ${bars[bars.length - 1].date}` : ""}
        </span>
        <div ref={readout} className="ml-auto truncate text-[11px] text-dim tabular-nums" />
      </div>
      <div className="relative" style={{ height, width: "100%" }}>
        <div ref={container} className="absolute inset-0" />
        {!bars && !err && (
          <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
            <div className="h-full w-full animate-pulse bg-panel-2/60" />
            <span className="absolute text-[11px] uppercase tracking-wider text-faint">loading candles…</span>
          </div>
        )}
        {err && (
          <div className="absolute inset-0 flex items-center justify-center text-[11px] text-bear">{err}</div>
        )}
      </div>
      <div className="flex h-4 items-center gap-3 text-[10px] uppercase tracking-widest text-faint">
        <span>pane 2 · RSI 14 (0–100)</span>
        {toggles.macd && <span>pane 3 · MACD 12/26/9</span>}
      </div>
    </div>
  );
}
