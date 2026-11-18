/* Historical analog setups — "the last K times this ticker looked like
   today, here is what happened next". No LLM: the backend finds the K
   nearest past days in indicator-feature space (using only data before
   each day) and reports forward returns at 1 / 5 / 20 trading days.

   Base rate = share of ALL historical days that rose over the same horizon,
   so "up 62%" only means something next to "vs 55% base rate". */

import { useEffect, useState } from "react";
import { api, ApiError } from "../lib/api";
import type { AnalogResponse } from "../types/snapshot";
import { Chip, Panel } from "./ui";

const HORIZONS = ["1", "5", "20"] as const;
const K = 30;

function pctSigned(v: number | null | undefined, digits = 1): string {
  if (v == null || !Number.isFinite(v)) return "—";
  const x = v * 100;
  return `${x >= 0 ? "+" : ""}${x.toFixed(digits)}%`;
}

function pctPlain(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return "—";
  return `${Math.round(v * 100)}%`;
}

function tone(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return "text-faint";
  return v > 0 ? "text-bull" : v < 0 ? "text-bear" : "text-dim";
}

export default function AnalogCard({ ticker }: { ticker: string }) {
  const [data, setData] = useState<AnalogResponse | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    let alive = true;
    setData(null);
    setErr(null);
    setOpen(false);
    api
      .analog(ticker, K)
      .then((d) => alive && setData(d))
      .catch((e: unknown) => {
        if (!alive) return;
        if (e instanceof ApiError && e.status === 404) setErr("analog engine unavailable on this server");
        else setErr(typeof (e as ApiError)?.detail === "string" ? String((e as ApiError).detail) : (e as Error).message);
      });
    return () => {
      alive = false;
    };
  }, [ticker]);

  const h5 = data?.horizons?.["5"];
  const base5 = data?.base_rate?.["5"];

  return (
    <Panel
      title={`${ticker} · similar past setups`}
      right={
        <div className="flex items-center gap-2">
          <Chip tone="neutral">no LLM · 0 tokens</Chip>
          {data && <Chip tone="data">{data.k} of {data.n_history} days</Chip>}
        </div>
      }
    >
      <div className="min-h-[148px] space-y-3 px-3 py-3">
        {!data && !err && <div className="h-[124px] animate-pulse bg-panel-2/60" aria-label="loading analogs" />}
        {err && <div className="text-[11px] italic text-faint">{err}</div>}
        {data && (
          <>
            <div className="text-[13px] text-ink">
              Last {data.k} similar setups: 5-day median{" "}
              <span className={`tabular-nums ${tone(h5?.median)}`}>{pctSigned(h5?.median)}</span>, up{" "}
              <span className="tabular-nums">{pctPlain(h5?.p_up)}</span> of the time vs{" "}
              <span className="tabular-nums">{pctPlain(base5)}</span> base rate, worst{" "}
              <span className="tabular-nums text-bear">{pctSigned(h5?.worst)}</span>.
              {h5 && h5.n < 20 && <span className="ml-2 text-[11px] text-amber">small sample (n={h5.n})</span>}
            </div>

            {data.validation && (
              <div
                className={`border px-2 py-1.5 text-[11px] ${
                  data.validation.informative
                    ? "border-bull/40 bg-bull/5 text-dim"
                    : "border-amber/50 bg-amber/5 text-dim"
                }`}
              >
                <span className={`label-micro mr-2 ${data.validation.informative ? "text-bull" : "text-amber"}`}>
                  {data.validation.informative ? "validated" : "context only"}
                </span>
                {data.validation.verdict}{" "}
                <span className="text-faint">
                  (walk-forward {data.validation.window}, n={data.validation.n}, rank-IC{" "}
                  {data.validation.rank_ic?.toFixed(3)} [
                  {data.validation.rank_ic_ci95?.[0]?.toFixed(3)}, {data.validation.rank_ic_ci95?.[1]?.toFixed(3)}])
                </span>
              </div>
            )}

            <table className="w-full text-[12px] tabular-nums">
              <thead>
                <tr className="label-micro text-faint">
                  <th className="py-1 text-left font-normal">horizon</th>
                  <th className="text-right font-normal">n</th>
                  <th className="text-right font-normal">median</th>
                  <th className="text-right font-normal">mean</th>
                  <th className="text-right font-normal">% up</th>
                  <th className="text-right font-normal">base rate</th>
                  <th className="text-right font-normal">worst</th>
                  <th className="text-right font-normal">best</th>
                </tr>
              </thead>
              <tbody>
                {HORIZONS.map((h) => {
                  const st = data.horizons?.[h];
                  const base = data.base_rate?.[h];
                  const edge = st?.p_up != null && base != null ? st.p_up - base : null;
                  return (
                    <tr key={h} className="border-t border-hairline/60">
                      <td className="py-1 text-dim">{h}d</td>
                      <td className="text-right text-dim">{st?.n ?? "—"}</td>
                      <td className={`text-right ${tone(st?.median)}`}>{pctSigned(st?.median)}</td>
                      <td className={`text-right ${tone(st?.mean)}`}>{pctSigned(st?.mean)}</td>
                      <td className="text-right text-ink">
                        {pctPlain(st?.p_up)}
                        {edge != null && (
                          <span className={`ml-1 text-[10px] ${edge > 0 ? "text-bull" : edge < 0 ? "text-bear" : "text-faint"}`}>
                            ({edge >= 0 ? "+" : ""}
                            {Math.round(edge * 100)})
                          </span>
                        )}
                      </td>
                      <td className="text-right text-dim">{pctPlain(base)}</td>
                      <td className="text-right text-bear">{pctSigned(st?.worst)}</td>
                      <td className="text-right text-bull">{pctSigned(st?.best)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>

            <div>
              <button
                type="button"
                onClick={() => setOpen((o) => !o)}
                className="border border-hairline bg-panel-2 px-2 py-0.5 text-[10px] tracking-widest uppercase text-dim hover:border-data/60 hover:text-ink"
              >
                {open ? "hide matches" : `show ${data.matches.length} matches`}
              </button>
              {open && (
                <div className="mt-2 max-h-[260px] overflow-y-auto border border-hairline">
                  <table className="w-full text-[11.5px] tabular-nums">
                    <thead className="sticky top-0 bg-panel">
                      <tr className="label-micro text-faint">
                        <th className="px-2 py-1 text-left font-normal">date</th>
                        <th className="text-right font-normal">distance</th>
                        <th className="text-right font-normal">+1d</th>
                        <th className="text-right font-normal">+5d</th>
                        <th className="px-2 text-right font-normal">+20d</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.matches.map((m) => (
                        <tr key={m.date} className="border-t border-hairline/60">
                          <td className="px-2 py-0.5 text-data">{m.date}</td>
                          <td className="text-right text-faint">{m.distance.toFixed(2)}</td>
                          <td className={`text-right ${tone(m.fwd_1)}`}>{pctSigned(m.fwd_1)}</td>
                          <td className={`text-right ${tone(m.fwd_5)}`}>{pctSigned(m.fwd_5)}</td>
                          <td className={`px-2 text-right ${tone(m.fwd_20)}`}>{pctSigned(m.fwd_20)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </>
        )}
      </div>
    </Panel>
  );
}
