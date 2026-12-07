/* Why is it moving, and which way? — the research desk's first question.

   Deterministic and free (0 tokens): the move over 1 / 5 / 20 sessions is
   split into market (β·SPY), sector (β·(sector ETF − SPY)) and the stock's
   own part, with β fitted only on sessions BEFORE the window. The own part
   gets a z-score against its usual noise ("unusual" at |z| ≥ 2). Dated
   headlines and earnings in the window sit next to it, and the direction
   context is labelled with its measured out-of-sample skill (none so far).

   "Narrate" is the only LLM call on this card: one cheap, capped call that
   restates the numbers in plain words, memoized so a repeat click is free. */

import { useEffect, useState } from "react";
import { api, ApiError, errorText } from "../lib/api";
import type { AttributionWindow, ExplainNarrative, ExplainResponse } from "../types/explain";
import { Chip, Panel } from "./ui";

const WINDOWS = ["1", "5", "20"] as const;

function sgn(v: number | null | undefined, d = 1): string {
  if (v == null || !Number.isFinite(v)) return "—";
  return `${v >= 0 ? "+" : ""}${v.toFixed(d)}`;
}

function toneOf(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v) || Math.abs(v) < 0.05) return "text-dim";
  return v > 0 ? "text-bull" : "text-bear";
}

/* One diverging bar per window: market / sector / own as adjacent segments
   left (negative) or right (positive) of a centre line. */
function SplitBar({ w, scale }: { w: AttributionWindow; scale: number }) {
  const parts = [
    { k: "mkt", v: w.market_pct, cls: "bg-data/70" },
    { k: "sector", v: w.sector_pct, cls: "bg-amber/70" },
    { k: "own", v: w.own_pct, cls: w.own_label === "unusual" ? "bg-ink" : "bg-dim/70" },
  ];
  const pos = parts.filter((p) => p.v > 0);
  const neg = parts.filter((p) => p.v < 0);
  // each half is 50% of the bar; a segment's width is its share of the largest window's total
  const pctW = (v: number) => `${Math.min(100, (Math.abs(v) / scale) * 100)}%`;
  return (
    <div className="relative h-2.5 w-full bg-panel-2" aria-hidden>
      <div className="absolute inset-y-0 left-0 flex w-1/2 flex-row-reverse">
        {neg.map((p) => (
          <div key={p.k} className={`h-full ${p.cls}`} style={{ width: pctW(p.v) }} title={`${p.k} ${sgn(p.v)}%`} />
        ))}
      </div>
      <div className="absolute inset-y-0 left-1/2 z-10 w-px bg-hairline-2" />
      <div className="absolute inset-y-0 left-1/2 flex w-1/2">
        {pos.map((p) => (
          <div key={p.k} className={`h-full ${p.cls}`} style={{ width: pctW(p.v) }} title={`${p.k} ${sgn(p.v)}%`} />
        ))}
      </div>
    </div>
  );
}

export default function WhyMovingCard({ ticker }: { ticker: string }) {
  const [data, setData] = useState<ExplainResponse | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [narr, setNarr] = useState<ExplainNarrative | null>(null);
  const [narrErr, setNarrErr] = useState<string | null>(null);
  const [narrating, setNarrating] = useState(false);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    let alive = true;
    setData(null);
    setErr(null);
    setNarr(null);
    setNarrErr(null);
    setOpen(false);
    api
      .explain(ticker)
      .then((d) => alive && setData(d))
      .catch((e: unknown) => {
        if (!alive) return;
        setErr(e instanceof ApiError && e.status === 404 ? "explainer unavailable on this server" : errorText(e));
      });
    return () => {
      alive = false;
    };
  }, [ticker]);

  const narrate = () => {
    setNarrating(true);
    setNarrErr(null);
    api
      .narrate(ticker)
      .then(setNarr)
      .catch((e: unknown) => setNarrErr(errorText(e)))
      .finally(() => setNarrating(false));
  };

  const wins = data?.attribution?.windows;
  const model = data?.attribution?.model;
  const scale = wins
    ? Math.max(1, ...WINDOWS.flatMap((k) => {
        const w = wins[k];
        return w ? [Math.abs(w.market_pct) + Math.abs(w.sector_pct) + Math.abs(w.own_pct)] : [];
      }))
    : 1;
  const w1 = wins?.["1"];
  const heads = data?.catalysts?.headlines ?? [];
  const dir = data?.direction;

  return (
    <Panel
      title={`${ticker} · why is it moving?`}
      right={
        <div className="flex items-center gap-2">
          <Chip tone="neutral">no LLM · 0 tokens</Chip>
          {model && (
            <Chip tone="data">
              β mkt {model.beta_market.toFixed(2)}
              {model.beta_sector != null ? ` · ${data?.sector?.etf ?? "sector"} ${model.beta_sector.toFixed(2)}` : ""}
            </Chip>
          )}
        </div>
      }
    >
      <div className="min-h-[168px] space-y-3 px-3 py-3">
        {!data && !err && <div className="h-[144px] animate-pulse bg-panel-2/60" aria-label="loading attribution" />}
        {err && <div className="text-[11px] italic text-faint">{err}</div>}
        {data && !data.ok && <div className="text-[11px] italic text-faint">{data.error}</div>}
        {data?.ok && data.attribution && !data.attribution.ok && (
          <div className="text-[11px] italic text-faint">{data.attribution.error}</div>
        )}

        {data?.ok && wins && (
          <>
            {w1 && (
              <div className="text-[13px] text-ink">
                Last session{" "}
                <span className={`tabular-nums ${toneOf(w1.total_pct)}`}>{sgn(w1.total_pct)}%</span>:{" "}
                market <span className={`tabular-nums ${toneOf(w1.market_pct)}`}>{sgn(w1.market_pct)}</span>, sector{" "}
                <span className={`tabular-nums ${toneOf(w1.sector_pct)}`}>{sgn(w1.sector_pct)}</span>, the stock
                itself <span className={`tabular-nums ${toneOf(w1.own_pct)}`}>{sgn(w1.own_pct)}</span>
                {w1.own_label && (
                  <span className="ml-2">
                    <Chip tone={w1.own_label === "unusual" ? "amber" : "neutral"}>
                      {w1.own_label}
                      {w1.own_z != null ? ` · z ${sgn(w1.own_z)}` : ""}
                    </Chip>
                  </span>
                )}
              </div>
            )}

            <table className="w-full text-[11px] tabular-nums">
              <thead>
                <tr className="text-faint">
                  <th className="w-10 text-left font-normal">window</th>
                  <th className="text-right font-normal">total</th>
                  <th className="text-right font-normal">market</th>
                  <th className="text-right font-normal">sector</th>
                  <th className="text-right font-normal">own</th>
                  <th className="w-[38%] pl-3 text-left font-normal">
                    <span className="text-data">■</span> mkt <span className="text-amber">■</span> sector{" "}
                    <span className="text-dim">■</span> own
                  </th>
                </tr>
              </thead>
              <tbody>
                {WINDOWS.map((k) => {
                  const w = wins[k];
                  if (!w) return null;
                  return (
                    <tr key={k} className="border-t border-hairline">
                      <td className="py-1 text-dim">{k}d</td>
                      <td className={`text-right ${toneOf(w.total_pct)}`}>{sgn(w.total_pct)}%</td>
                      <td className={`text-right ${toneOf(w.market_pct)}`}>{sgn(w.market_pct)}</td>
                      <td className={`text-right ${toneOf(w.sector_pct)}`}>{sgn(w.sector_pct)}</td>
                      <td className={`text-right ${toneOf(w.own_pct)}`}>
                        {sgn(w.own_pct)}
                        {w.own_label === "unusual" && <span className="ml-1 text-amber">!</span>}
                      </td>
                      <td className="pl-3">
                        <SplitBar w={w} scale={scale} />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>

            <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-dim">
              {data.activity?.volume_vs_20d != null && <span>volume {data.activity.volume_vs_20d.toFixed(1)}× 20d avg</span>}
              {data.activity?.gap_atr != null && <span>gap {sgn(data.activity.gap_atr)} ATR</span>}
              {data.activity?.range_atr != null && <span>range {data.activity.range_atr.toFixed(1)} ATR</span>}
              {data.catalysts?.earnings?.length ? (
                <span className="text-amber">earnings in window: {data.catalysts.earnings.join(", ")}</span>
              ) : null}
              {data.catalysts?.next_earnings && <span>next earnings {data.catalysts.next_earnings}</span>}
            </div>

            {/* Catalysts: only headlines that name the company, bucketed to the NY session they hit. */}
            <div>
              <div className="mb-1 text-[10px] uppercase tracking-widest text-faint">
                dated catalysts ({heads.length})
                {data.catalysts?.errors?.length ? (
                  <span className="ml-2 normal-case tracking-normal italic">{data.catalysts.errors[0]}</span>
                ) : null}
              </div>
              {heads.length === 0 ? (
                <div className="text-[11px] italic text-faint">
                  No headline naming {ticker} in the last 20 sessions — a stock-specific move without a dated catalyst.
                </div>
              ) : (
                <ul className="space-y-0.5">
                  {heads.slice(0, open ? 12 : 4).map((h) => (
                    <li key={h.id} className="truncate text-[11px]">
                      <span className="mr-1 text-[10px] tabular-nums text-faint">{(h.session ?? "").slice(5)}</span>
                      {h.material && <span className="mr-1 text-amber">●</span>}
                      <a href={h.url || "#"} target="_blank" rel="noreferrer" className="text-ink hover:text-data" title={h.headline}>
                        [{h.id}] {h.headline}
                      </a>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <button
              type="button"
              onClick={() => setOpen((o) => !o)}
              className="text-[10px] uppercase tracking-widest text-faint hover:text-ink"
            >
              {open ? "▾ hide direction context" : "▸ direction context & levels"}
            </button>

            {open && dir && (
              <div className="space-y-2 border-t border-hairline pt-2 text-[11px]">
                <div className="flex flex-wrap items-center gap-2">
                  <Chip tone={dir.trend_label === "up" ? "bull" : dir.trend_label === "down" ? "bear" : "neutral"}>
                    trend {dir.trend_label}
                  </Chip>
                  {Object.entries(dir.trend).map(([k, v]) => (
                    <span key={k} className="text-dim">
                      {v.above ? "above" : "below"} {k.toUpperCase()} ({sgn(v.slope_10d_pct)}% 10d)
                    </span>
                  ))}
                  {dir.regime?.label && <Chip tone={dir.regime.label === "risk-off" ? "bear" : dir.regime.label === "risk-on" ? "bull" : "neutral"}>market {dir.regime.label}</Chip>}
                </div>
                <div className="space-y-0.5">
                  {dir.rules.filter((r) => r.rule).map((r) => (
                    <div key={r.rule} className="text-dim">
                      <span className="text-ink">{r.rule}</span>: {r.state}
                      <span className="ml-2 text-faint">
                        out-of-sample: beat buy-and-hold on {r.oos_beats_bh_on?.length ? r.oos_beats_bh_on.join(", ") : "none"}
                        {r.oos_mean_sharpe_diff != null ? ` · mean ΔSharpe ${sgn(r.oos_mean_sharpe_diff, 2)}` : ""}
                        {r.oos_smaller_max_dd_on?.length ? ` · smaller drawdown on ${r.oos_smaller_max_dd_on.length}` : ""}
                      </span>
                    </div>
                  ))}
                  {dir.analog_skill && (
                    <div className="text-faint">
                      analog engine walk-forward rank-IC {dir.analog_skill.rank_ic.toFixed(3)} (95% CI{" "}
                      {dir.analog_skill.ci95.map((x) => x.toFixed(3)).join(" to ")}, n={dir.analog_skill.n})
                    </div>
                  )}
                </div>
                {data.levels && !data.levels.error && (
                  <div className="text-dim">
                    support {data.levels.nearest_support?.toFixed(2) ?? "—"} · resistance{" "}
                    {data.levels.nearest_resistance?.toFixed(2) ?? "—"} · 2×ATR stop {data.levels.stop_2atr?.toFixed(2) ?? "—"}
                  </div>
                )}
                <div className="text-[10px] italic text-amber">{dir.banner}</div>
              </div>
            )}

            {/* Optional narrative — the only token spend on this card. */}
            <div className="flex flex-wrap items-center gap-2 border-t border-hairline pt-2">
              <button
                type="button"
                onClick={narrate}
                disabled={narrating}
                className="border border-hairline-2 px-2 py-0.5 text-[11px] text-dim hover:text-ink disabled:opacity-50"
                title="One capped call to a small model that restates these numbers in plain words (memoized)."
              >
                {narrating ? "narrating…" : `Narrate (≈${(data.narrate_estimate_tokens ?? 0).toLocaleString()} tokens)`}
              </button>
              {narr && (
                <>
                  <Chip tone="neutral">{narr.memo?.hit ? "memo · 0 tokens" : `${narr.tokens.toLocaleString()} tokens`}</Chip>
                  {narr.unexplained && <Chip tone="amber">no matching catalyst</Chip>}
                </>
              )}
              {narrErr && <span className="text-[11px] text-bear">{narrErr}</span>}
            </div>
            {narr && (
              <ul className="list-disc space-y-0.5 pl-4 text-[12px] text-ink">
                {narr.bullets.map((b, i) => (
                  <li key={i}>{b}</li>
                ))}
              </ul>
            )}
          </>
        )}
      </div>
    </Panel>
  );
}
