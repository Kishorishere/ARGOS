/* Rules — honest out-of-sample test of simple published rules vs buy-and-hold.

   Everything shown is read from reports/rules/summary.json (zero LLM). The
   headline verdict is DERIVED from the data, never hardcoded: a rule only
   "beats" buy-and-hold if the 95% CI of ΔSharpe sits entirely above 0. */

import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { type IChartApi, type ISeriesApi, LineSeries, createChart, type Time } from "lightweight-charts";
import { api, ApiError, errorText } from "../lib/api";
import { BTN } from "../lib/desk";
import type { RuleRow, RuleSignal, RuleSignalsResponse, RulesSummary } from "../types/rules";
import { Chip, Empty, Panel } from "../components/ui";

const VARIANTS = [
  "buy_hold",
  "faber_10m",
  "faber_10m+regime",
  "trend_50_200",
  "trend_50_200+regime",
  "rsi2",
  "rsi2+regime",
] as const;

const COLORS: Record<string, string> = {
  buy_hold: "#111827",
  faber_10m: "#2563eb",
  "faber_10m+regime": "#93c5fd",
  trend_50_200: "#059669",
  "trend_50_200+regime": "#6ee7b7",
  rsi2: "#d97706",
  "rsi2+regime": "#fcd34d",
};

const variantOf = (r: RuleRow) => r.rule + (r.gated ? "+regime" : "");
const isNum = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
const pct = (v: number | null | undefined, d = 1) => (isNum(v) ? `${v >= 0 ? "+" : ""}${(v * 100).toFixed(d)}%` : "—");
const pctPlain = (v: number | null | undefined) => (isNum(v) ? `${Math.round(v * 100)}%` : "—");
const num = (v: number | null | undefined, d = 2) => (isNum(v) ? `${v >= 0 ? "+" : ""}${v.toFixed(d)}` : "—");

function ciText(ci?: [number | null, number | null]) {
  if (!ci || !isNum(ci[0]) || !isNum(ci[1])) return "";
  return `[${num(ci[0])}, ${num(ci[1])}]`;
}

/* ── Equity curve: one chart, created once; data pushed on ticker change ── */
function EquityChart({ curves }: { curves: Record<string, [string, number][]> | undefined }) {
  const box = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const series = useRef<Record<string, ISeriesApi<"Line">>>({});
  const [hidden, setHidden] = useState<Record<string, boolean>>({
    "faber_10m+regime": true,
    "trend_50_200+regime": true,
    "rsi2+regime": true,
  });

  useEffect(() => {
    if (!box.current) return;
    const chart = createChart(box.current, {
      autoSize: true,
      layout: { background: { color: "transparent" }, textColor: "#6b7280", fontSize: 11 },
      grid: { vertLines: { color: "#00000010" }, horzLines: { color: "#00000010" } },
      rightPriceScale: { borderColor: "#00000010", minimumWidth: 64 },
      timeScale: { borderColor: "#00000010" },
      crosshair: { mode: 1 },
    });
    chartRef.current = chart;
    for (const v of VARIANTS) {
      series.current[v] = chart.addSeries(LineSeries, {
        color: COLORS[v],
        lineWidth: v === "buy_hold" ? 2 : 1,
        priceLineVisible: false,
        lastValueVisible: false,
        title: "",
      });
    }
    return () => {
      chart.remove();
      chartRef.current = null;
      series.current = {};
    };
  }, []);

  useEffect(() => {
    for (const v of VARIANTS) {
      const s = series.current[v];
      if (!s) continue;
      const pts = (curves?.[v] ?? []).map(([d, nav]) => ({ time: d as Time, value: nav }));
      s.setData(pts);
    }
    chartRef.current?.timeScale().fitContent();
  }, [curves]);

  useEffect(() => {
    for (const v of VARIANTS) series.current[v]?.applyOptions({ visible: !hidden[v] });
  }, [hidden]);

  return (
    <div>
      <div className="mb-2 flex flex-wrap gap-1.5">
        {VARIANTS.map((v) => (
          <button
            key={v}
            type="button"
            onClick={() => setHidden((h) => ({ ...h, [v]: !h[v] }))}
            className={`flex items-center gap-1.5 border px-2 py-0.5 text-[10px] tracking-wider uppercase ${
              hidden[v] ? "border-hairline text-faint" : "border-hairline-2 text-ink"
            }`}
          >
            <span className="inline-block h-0.5 w-3" style={{ background: COLORS[v], opacity: hidden[v] ? 0.3 : 1 }} />
            {v.replace("_", " ")}
          </button>
        ))}
      </div>
      <div ref={box} className="h-[300px] w-full" />
      <div className="mt-1 text-[10px] text-faint">
        Out-of-sample weekly NAV, each line rebased to 1.0 at the first week · base cost.
      </div>
    </div>
  );
}

function StateChip({ s }: { s: RuleSignal["state"] }) {
  const tone = s === "entry" ? "bull" : s === "exit" ? "bear" : s === "hold" ? "data" : "neutral";
  return <Chip tone={tone}>{s}</Chip>;
}

export default function Rules() {
  const [data, setData] = useState<RulesSummary | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [sig, setSig] = useState<RuleSignalsResponse | null>(null);
  const [sigErr, setSigErr] = useState<string | null>(null);
  const [ticker, setTicker] = useState<string | null>(null);
  const [win, setWin] = useState<"out_of_sample" | "in_sample">("out_of_sample");

  useEffect(() => {
    let alive = true;
    api
      .rulesSummary()
      .then((d) => {
        if (!alive) return;
        setData(d);
        setTicker((t) => t ?? d.tickers[0] ?? null);
      })
      .catch((e) => {
        if (!alive) return;
        if (e instanceof ApiError && e.status === 404)
          setErr("No rules report yet — run `python scripts/backtest_rules.py` to generate reports/rules/summary.json.");
        else setErr(errorText(e));
      });
    api
      .ruleSignals()
      .then((d) => alive && setSig(d))
      .catch((e) => alive && setSigErr(errorText(e)));
    return () => {
      alive = false;
    };
  }, []);

  const verdict = useMemo(() => {
    if (!data) return null;
    const vs = Object.entries(data.verdicts_oos);
    const cases = vs.reduce((a, [, v]) => a + v.n_tickers, 0);
    const beats = vs.reduce((a, [, v]) => a + v.beats_bh_sharpe_ci.length, 0);
    const worse = vs.reduce((a, [, v]) => a + v.worse_than_bh_ci.length, 0);
    const trend = vs.filter(([k]) => k === "faber_10m" || k === "trend_50_200");
    const ddTickers = new Set(trend.flatMap(([, v]) => v.smaller_max_dd));
    const nT = trend.length ? Math.max(...trend.map(([, v]) => v.n_tickers)) : 0;
    const exp = trend.length ? trend.reduce((a, [, v]) => a + v.mean_exposure, 0) / trend.length : null;
    const regimeHelps = vs
      .filter(([k]) => k.endsWith("+regime"))
      .map(([k, v]) => {
        const base = data.verdicts_oos[k.replace("+regime", "")];
        return base ? v.mean_sharpe_diff - base.mean_sharpe_diff : 0;
      });
    const regimeDelta = regimeHelps.length ? regimeHelps.reduce((a, b) => a + b, 0) / regimeHelps.length : null;
    return { cases, beats, worse, ddN: ddTickers.size, nT, exp, regimeDelta };
  }, [data]);

  const rows = useMemo(() => {
    if (!data || !ticker) return [];
    return data.results
      .filter((r) => r.ticker === ticker && r.window === win && r.cost_bps === data.protocol.base_cost_bps)
      .sort((a, b) => VARIANTS.indexOf(variantOf(a) as never) - VARIANTS.indexOf(variantOf(b) as never));
  }, [data, ticker, win]);

  const stress = useMemo(() => {
    if (!data || !ticker) return [];
    const by: Record<string, Record<number, number | undefined>> = {};
    for (const r of data.results) {
      if (r.ticker !== ticker || r.window !== win || r.rule === "buy_hold") continue;
      (by[variantOf(r)] ??= {})[r.cost_bps] = r.sharpe;
    }
    return Object.entries(by).sort((a, b) => VARIANTS.indexOf(a[0] as never) - VARIANTS.indexOf(b[0] as never));
  }, [data, ticker, win]);

  const p = data?.protocol;

  return (
    <div className="mx-auto max-w-[1280px] space-y-4 p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h1 className="text-[15px] font-semibold text-ink">Rule strategies vs buy-and-hold</h1>
        <span className="text-[11px] text-faint">
          {data ? `report generated ${data.generated_at.replace("T", " ")}` : "zero LLM · reports/rules"}
        </span>
      </div>

      {err && (
        <Panel>
          <Empty>{err}</Empty>
        </Panel>
      )}

      {!data && !err && (
        <div className="space-y-4">
          <div className="h-[120px] animate-pulse bg-panel-2/60" />
          <div className="h-[260px] animate-pulse bg-panel-2/60" />
          <div className="h-[420px] animate-pulse bg-panel-2/60" />
        </div>
      )}

      {data && p && verdict && (
        <>
          <Panel>
            <div className="space-y-2 px-3 py-3">
              <div className="text-[12.5px] text-ink">{data.question}</div>
              <div className="text-[11px] text-dim">
                In-sample {p.in_sample[0]} → {p.in_sample[1]} · out-of-sample {p.out_of_sample[0]} → {p.out_of_sample[1]} ·
                fills {p.fills} · {p.base_cost_bps} bps/side (stress {p.costs_bps_per_side.join(" / ")}) · {p.sizing} ·{" "}
                {p.parameters} · DSR n_trials={p.n_trials_for_dsr} · {p.bootstrap}
              </div>
              <div
                className={`border px-3 py-2 text-[12.5px] ${
                  verdict.beats === 0 ? "border-amber/50 bg-amber/5 text-ink" : "border-bull/50 bg-bull/5 text-ink"
                }`}
              >
                <span className={`label-micro mr-2 ${verdict.beats === 0 ? "text-amber" : "text-bull"}`}>verdict</span>
                Out-of-sample,{" "}
                {verdict.beats === 0 ? "no rule beat" : `${verdict.beats} case(s) beat`} buy-and-hold on risk-adjusted
                return ({verdict.beats} of {verdict.cases} ticker×variant cases with ΔSharpe CI &gt; 0;{" "}
                {verdict.worse} significantly worse). Trend rules (Faber, 50/200) cut max drawdown by ≥2 pts on{" "}
                {verdict.ddN}/{verdict.nT} tickers at ~{pctPlain(verdict.exp)} exposure — a risk benefit, not alpha.
                {verdict.regimeDelta != null && (
                  <>
                    {" "}
                    The regime filter changed mean ΔSharpe by {num(verdict.regimeDelta)} on average.
                  </>
                )}
              </div>
            </div>
          </Panel>

          <Panel title="Pooled verdicts · out-of-sample · base cost">
            <div className="overflow-x-auto px-3 py-2">
              <table className="w-full text-[12px] tabular-nums">
                <thead>
                  <tr className="label-micro text-faint">
                    <th className="py-1 text-left font-normal">variant</th>
                    <th className="text-left font-normal">beats B&amp;H (CI&gt;0)</th>
                    <th className="text-left font-normal">worse (CI&lt;0)</th>
                    <th className="text-right font-normal">mean ΔSharpe</th>
                    <th className="text-left font-normal pl-4">smaller max DD</th>
                    <th className="text-left font-normal" title="Deflated Sharpe: is the rule's OWN Sharpe real after the number of trials? Not a test vs buy-and-hold.">
                      DSR "real" ⓘ
                    </th>
                    <th className="text-right font-normal">exposure</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(data.verdicts_oos).map(([k, v]) => (
                    <tr key={k} className="border-t border-hairline/60">
                      <td className="py-1 text-ink">{k}</td>
                      <td className={v.beats_bh_sharpe_ci.length ? "text-bull" : "text-faint"}>
                        {v.beats_bh_sharpe_ci.join(", ") || "none"}
                      </td>
                      <td className={v.worse_than_bh_ci.length ? "text-bear" : "text-faint"}>
                        {v.worse_than_bh_ci.join(", ") || "none"}
                      </td>
                      <td className={`text-right ${v.mean_sharpe_diff < 0 ? "text-bear" : "text-bull"}`}>
                        {num(v.mean_sharpe_diff)}
                      </td>
                      <td className="pl-4 text-dim">{v.smaller_max_dd.join(", ") || "none"}</td>
                      <td className="text-dim">{v.dsr_real.join(", ") || "none"}</td>
                      <td className="text-right text-dim">{pctPlain(v.mean_exposure)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>

          <Panel
            title={`${ticker ?? ""} · ${win === "out_of_sample" ? "out-of-sample" : "in-sample"} · ${p.base_cost_bps} bps`}
            right={
              <div className="flex items-center gap-1">
                {(["out_of_sample", "in_sample"] as const).map((w) => (
                  <button
                    key={w}
                    type="button"
                    onClick={() => setWin(w)}
                    className={`border px-2 py-0.5 text-[10px] tracking-widest uppercase ${
                      win === w ? "border-data/60 bg-data/10 text-data" : "border-hairline text-dim hover:text-ink"
                    }`}
                  >
                    {w === "out_of_sample" ? "OOS" : "IS"}
                  </button>
                ))}
              </div>
            }
          >
            <div className="space-y-3 px-3 py-3">
              <div className="flex flex-wrap gap-1">
                {data.tickers.map((t) => (
                  <button
                    key={t}
                    type="button"
                    onClick={() => setTicker(t)}
                    className={`min-w-[56px] border px-2 py-0.5 text-[11px] tracking-wider ${
                      ticker === t ? "border-bull/50 bg-bull/10 text-bull" : "border-hairline text-dim hover:text-ink"
                    }`}
                  >
                    {t}
                  </button>
                ))}
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-[12px] tabular-nums">
                  <thead>
                    <tr className="label-micro text-faint">
                      <th className="py-1 text-left font-normal">strategy</th>
                      <th className="text-right font-normal">CAGR</th>
                      <th className="text-right font-normal">Sharpe [95% CI]</th>
                      <th className="text-right font-normal">ΔSharpe vs B&amp;H [95% CI]</th>
                      <th className="text-right font-normal">max DD</th>
                      <th className="text-right font-normal">exposure</th>
                      <th className="text-right font-normal">trades</th>
                      <th
                        className="text-right font-normal"
                        title="Deflated-Sharpe probability that this rule's OWN Sharpe is > 0 after the number of variants tried. It is not a comparison with buy-and-hold."
                      >
                        DSR p ⓘ
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((r) => {
                      const vs = r.vs_buy_hold && "sharpe_diff_ci95" in r.vs_buy_hold ? r.vs_buy_hold : null;
                      const ci = vs?.sharpe_diff_ci95;
                      const sig = ci ? (ci[0] > 0 ? "text-bull" : ci[1] < 0 ? "text-bear" : "text-dim") : "text-faint";
                      return (
                        <tr key={variantOf(r)} className="border-t border-hairline/60">
                          <td className={`py-1 ${r.rule === "buy_hold" ? "font-semibold text-ink" : "text-ink"}`}>
                            <span className="mr-1.5 inline-block h-0.5 w-3 align-middle" style={{ background: COLORS[variantOf(r)] }} />
                            {variantOf(r)}
                          </td>
                          <td className="text-right text-ink">{pct(r.cagr)}</td>
                          <td className="text-right text-ink">
                            {num(r.sharpe)} <span className="text-faint">{ciText(r.sharpe_ci95)}</span>
                          </td>
                          <td className={`text-right ${sig}`}>
                            {vs ? (
                              <>
                                {num(vs.sharpe_diff)} <span className="opacity-70">{ciText(ci)}</span>
                              </>
                            ) : (
                              "—"
                            )}
                          </td>
                          <td className="text-right text-bear">{pct(r.max_dd)}</td>
                          <td className="text-right text-dim">{pctPlain(r.exposure)}</td>
                          <td className="text-right text-dim">{r.n_trades ?? "—"}</td>
                          <td className="text-right text-dim">
                            {r.deflated ? r.deflated.deflated_probability.toFixed(2) : "—"}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
                <div className="mt-1 text-[10px] text-faint">
                  ΔSharpe is coloured only when its 95% CI excludes 0 (green = rule better, red = worse).
                </div>
              </div>

              <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
                <div>
                  {win === "out_of_sample" ? (
                    <EquityChart curves={ticker ? data.oos_curves_weekly?.[ticker] : undefined} />
                  ) : (
                    <div className="flex h-[330px] items-center justify-center border border-hairline text-[11px] text-faint">
                      equity curves are stored for the out-of-sample window only
                    </div>
                  )}
                </div>
                <div>
                  <div className="label-micro mb-1 text-faint">cost stress · Sharpe</div>
                  <table className="w-full text-[12px] tabular-nums">
                    <thead>
                      <tr className="label-micro text-faint">
                        <th className="py-1 text-left font-normal">strategy</th>
                        {p.costs_bps_per_side.map((c) => (
                          <th key={c} className="text-right font-normal">
                            {c} bps
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {stress.map(([v, byCost]) => (
                        <tr key={v} className="border-t border-hairline/60">
                          <td className="py-1 text-dim">{v}</td>
                          {p.costs_bps_per_side.map((c) => (
                            <td key={c} className="text-right text-ink">
                              {num(byCost[c])}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <div className="mt-1 text-[10px] text-faint">
                    High-turnover rules (RSI(2)) lose the most as costs rise.
                  </div>
                </div>
              </div>
            </div>
          </Panel>
        </>
      )}

      <Panel
        title="Today's rule state · watchlist"
        right={<span className="text-[10px] text-faint">mechanical rule state — none beat buy-and-hold OOS</span>}
      >
        <div className="min-h-[120px] px-3 py-2">
          {sigErr && <div className="text-[11px] italic text-faint">{sigErr}</div>}
          {!sig && !sigErr && <div className="h-[100px] animate-pulse bg-panel-2/60" />}
          {sig && sig.tickers.length === 0 && <Empty>watchlist is empty</Empty>}
          {sig && sig.tickers.length > 0 && (
            <table className="w-full text-[12px] tabular-nums">
              <thead>
                <tr className="label-micro text-faint">
                  <th className="py-1 text-left font-normal">ticker</th>
                  <th className="text-left font-normal">bar</th>
                  <th className="text-left font-normal">faber 10m</th>
                  <th className="text-left font-normal">trend 50/200</th>
                  <th className="text-left font-normal">rsi(2)</th>
                </tr>
              </thead>
              <tbody>
                {sig.tickers.map((t) => {
                  const by = Object.fromEntries(t.signals.map((s) => [s.rule, s]));
                  return (
                    <tr key={t.ticker} className="border-t border-hairline/60">
                      <td className="py-1">
                        <Link to={`/t/${t.ticker}`} className="text-data hover:underline">
                          {t.ticker}
                        </Link>
                      </td>
                      <td className="text-faint">{t.error ?? t.signals[0]?.date ?? "—"}</td>
                      {(["faber_10m", "trend_50_200", "rsi2"] as const).map((r) => (
                        <td key={r}>{by[r] ? <StateChip s={by[r].state} /> : <span className="text-faint">—</span>}</td>
                      ))}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
          {sig && <div className="mt-2 text-[10px] text-faint">{sig.note}</div>}
        </div>
      </Panel>

      <div className="flex justify-end">
        <Link to="/analytics" className={BTN}>
          forward ledger by source →
        </Link>
      </div>
    </div>
  );
}
