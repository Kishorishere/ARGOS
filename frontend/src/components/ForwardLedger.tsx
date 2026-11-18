/* Forward ledger — every live decision (including pre-gate HOLDs) scored
   against what the price actually did afterwards. This is the only honest
   out-of-sample test the system has: the 2024 backtests may be contaminated
   by model memory, these dates are not.

   Hit rate is only meaningful next to the base rate ("it would have gone up
   anyway"), so both are always shown side by side. */

import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../lib/api";
import type { LedgerSummary } from "../types/snapshot";
import { Chip, Empty, Panel } from "./ui";

const HORIZONS = ["1", "5", "20"] as const;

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

export default function ForwardLedger() {
  const [data, setData] = useState<LedgerSummary | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const handle = (e: unknown) => {
    if (e instanceof ApiError && e.status === 404) setErr("forward ledger unavailable on this server");
    else setErr((e as Error).message);
  };

  useEffect(() => {
    let alive = true;
    api
      .ledgerSummary()
      .then((d) => alive && setData(d))
      .catch((e) => alive && handle(e));
    return () => {
      alive = false;
    };
  }, []);

  const scoreNow = useCallback(async () => {
    setBusy(true);
    setErr(null);
    try {
      setData(await api.ledgerScore());
    } catch (e) {
      handle(e);
    } finally {
      setBusy(false);
    }
  }, []);

  const rows = data ? [...data.rows].sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0)) : [];
  const preliminary = data != null && data.n_scored < 30;

  return (
    <Panel
      title="Forward ledger — live calls scored against what happened next"
      right={
        <div className="flex items-center gap-2">
          {data && (
            <Chip tone="data">
              {data.n_scored}/{data.n_total} scored
            </Chip>
          )}
          {preliminary && <Chip tone="amber">preliminary (n&lt;30)</Chip>}
          <button
            type="button"
            onClick={scoreNow}
            disabled={busy}
            className="min-w-[96px] border border-hairline bg-panel-2 px-2 py-0.5 text-center text-[10px] tracking-widest uppercase text-dim hover:border-data/60 hover:text-ink disabled:opacity-50"
          >
            {busy ? "scoring…" : "score now"}
          </button>
        </div>
      }
    >
      <div className="space-y-3 px-3 py-3">
        {err && <div className="text-[11px] italic text-faint">{err}</div>}
        {!data && !err && <div className="h-[120px] animate-pulse bg-panel-2/60" aria-label="loading ledger" />}
        {data && data.n_total === 0 && (
          <Empty>no live decisions recorded yet — run Analyze on a ticker and they will appear here.</Empty>
        )}
        {data && data.n_total > 0 && (
          <>
            <table className="w-full text-[12px] tabular-nums">
              <thead>
                <tr className="label-micro text-faint">
                  <th className="py-1 text-left font-normal">horizon</th>
                  <th className="text-right font-normal">scored</th>
                  <th className="text-right font-normal">hit rate</th>
                  <th className="text-right font-normal">base rate (up anyway)</th>
                  <th className="text-right font-normal">edge</th>
                  <th className="text-right font-normal">mean return</th>
                </tr>
              </thead>
              <tbody>
                {HORIZONS.map((h) => {
                  const st = data.by_horizon?.[h];
                  const edge = st?.hit_rate != null && st?.base_rate != null ? st.hit_rate - st.base_rate : null;
                  return (
                    <tr key={h} className="border-t border-hairline/60">
                      <td className="py-1 text-dim">{h}d</td>
                      <td className="text-right text-dim">{st?.n ?? 0}</td>
                      <td className="text-right text-ink">{pctPlain(st?.hit_rate)}</td>
                      <td className="text-right text-dim">{pctPlain(st?.base_rate)}</td>
                      <td className={`text-right ${tone(edge)}`}>
                        {edge == null ? "—" : `${edge >= 0 ? "+" : ""}${Math.round(edge * 100)} pts`}
                      </td>
                      <td className={`text-right ${tone(st?.mean_ret)}`}>{pctSigned(st?.mean_ret)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>

            {data.by_source && Object.keys(data.by_source).length > 0 && (
              <div>
                <div className="label-micro mb-1 text-faint">
                  by source · committee vs mechanical rules (forward, same scoring)
                </div>
                <table className="w-full text-[12px] tabular-nums">
                  <thead>
                    <tr className="label-micro text-faint">
                      <th className="py-1 text-left font-normal">source</th>
                      <th className="text-right font-normal">records</th>
                      {HORIZONS.map((h) => (
                        <th key={h} className="text-right font-normal">
                          {h}d n · hit · base
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(data.by_source)
                      .sort(([a], [b]) => (a === "committee" ? -1 : b === "committee" ? 1 : a < b ? -1 : 1))
                      .map(([src, v]) => (
                        <tr key={src} className="border-t border-hairline/60">
                          <td className="py-1 text-ink">{src}</td>
                          <td className="text-right text-dim">{v.n_total}</td>
                          {HORIZONS.map((h) => {
                            const st = v.by_horizon?.[h];
                            return (
                              <td key={h} className="text-right text-dim">
                                {st?.n ?? 0} · <span className="text-ink">{pctPlain(st?.hit_rate)}</span> ·{" "}
                                {pctPlain(st?.base_rate)}
                              </td>
                            );
                          })}
                        </tr>
                      ))}
                  </tbody>
                </table>
                <div className="mt-1 text-[10px] text-faint">
                  Rule rows count a "long" day as a BUY call; hit rate is only meaningful next to the base rate.
                </div>
              </div>
            )}

            <div className="max-h-[340px] overflow-y-auto border border-hairline">
              <table className="w-full text-[11.5px] tabular-nums">
                <thead className="sticky top-0 bg-panel">
                  <tr className="label-micro text-faint">
                    <th className="px-2 py-1 text-left font-normal">date</th>
                    <th className="text-left font-normal">ticker</th>
                    <th className="text-left font-normal">call</th>
                    <th className="text-right font-normal">conf</th>
                    <th className="text-right font-normal">+1d</th>
                    <th className="text-right font-normal">+5d</th>
                    <th className="text-right font-normal">+20d</th>
                    <th className="px-2 text-right font-normal">5d right?</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r, i) => (
                    <tr key={`${r.ticker}-${r.date}-${i}`} className="border-t border-hairline/60">
                      <td className="px-2 py-0.5 text-data">{r.date}</td>
                      <td className="text-ink">{r.ticker}</td>
                      <td className="text-dim">
                        {r.action ?? "—"}
                        {r.gated && <span className="ml-1 text-[10px] text-faint">(pre-gate)</span>}
                      </td>
                      <td className="text-right text-dim">{r.confidence != null ? Math.round(r.confidence * 100) : "—"}</td>
                      <td className={`text-right ${tone(r.fwd_1)}`}>{pctSigned(r.fwd_1)}</td>
                      <td className={`text-right ${tone(r.fwd_5)}`}>{pctSigned(r.fwd_5)}</td>
                      <td className={`text-right ${tone(r.fwd_20)}`}>{pctSigned(r.fwd_20)}</td>
                      <td className="px-2 text-right">
                        {r.correct_5 == null ? (
                          <span className="text-faint">pending</span>
                        ) : r.correct_5 ? (
                          <span className="text-bull">yes</span>
                        ) : (
                          <span className="text-bear">no</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </Panel>
  );
}
