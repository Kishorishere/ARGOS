/* Morning brief — the landing page. One screen: what needs attention today.
   Deterministic (GET /api/brief, zero LLM). Setups are screens, not buy
   signals; regime is context, not a forecast. */
import { useCallback, useEffect, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { tickerHref, sevTone } from "../components/AlertsInbox";
import DryRunPreview from "../components/DryRunPreview";
import { regimeTone } from "../components/RegimeStrip";
import { Chip, Panel } from "../components/ui";
import { api, errorText } from "../lib/api";
import { BTN, pctFrac, price, rFmt, tone, usd, usdSigned } from "../lib/desk";
import type { Alert, Brief as BriefT } from "../types/brief";

function Skeleton({ h }: { h: string }) {
  return <div className={`${h} animate-pulse bg-panel-2/60`} />;
}

function AlertList({ alerts, newKeys, empty }: { alerts: Alert[]; newKeys: Set<string>; empty: ReactNode }) {
  if (!alerts.length) return <div className="px-3 py-3 text-[12px]">{empty}</div>;
  return (
    <ul className="divide-y divide-hairline/60">
      {alerts.map((a) => {
        const href = tickerHref(a.ticker);
        return (
          <li key={a.dedupe_key} className="flex items-start gap-2 px-3 py-2 text-[12px]">
            <Chip tone={sevTone(a.severity)}>{a.severity}</Chip>
            {href ? (
              <Link to={href} className="min-w-[52px] font-bold text-data hover:underline">
                {a.ticker}
              </Link>
            ) : (
              <span className="min-w-[52px] font-bold text-ink">{a.ticker}</span>
            )}
            <span className="flex-1 text-dim">{a.message}</span>
            {a.kind === "paper" && <Chip tone="neutral">paper</Chip>}
            {newKeys.has(a.dedupe_key) && <Chip tone="data">new</Chip>}
          </li>
        );
      })}
    </ul>
  );
}

function HeatBar({ v, cap }: { v: number | null | undefined; cap: number | null | undefined }) {
  const frac = v != null && cap ? Math.min(v / cap, 1.5) : 0;
  const over = v != null && cap != null && v > cap;
  return (
    <div className="h-1.5 w-full bg-panel-2">
      <div
        className={`h-full ${over ? "bg-bear" : frac > 0.75 ? "bg-amber" : "bg-bull"}`}
        style={{ width: `${Math.min(frac, 1) * 100}%` }}
      />
    </div>
  );
}

export default function Brief() {
  const [b, setB] = useState<BriefT | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [showLow, setShowLow] = useState(false);

  const load = useCallback(() => {
    setBusy(true);
    setErr(null);
    api
      .brief()
      .then(setB)
      .catch((e) => setErr(errorText(e)))
      .finally(() => setBusy(false));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const newKeys = new Set(b?.new_alert_keys ?? []);
  const high = b?.alerts.filter((a) => a.severity === "high") ?? [];
  const medium = b?.alerts.filter((a) => a.severity === "medium") ?? [];
  const low = b?.alerts.filter((a) => a.severity === "low") ?? [];
  const reg = b?.regime;
  const gen = b ? new Date(b.generated_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : null;
  const sb = b?.scoreboard;
  const sectors = reg?.sectors ?? [];

  return (
    <div className="mx-auto max-w-6xl space-y-4 p-4">
      <div className="flex flex-wrap items-center gap-3">
        <div className="text-[15px] font-bold tracking-wider text-ink">Daily brief</div>
        <span className="min-w-[260px] text-[11px] text-dim tabular-nums">
          {b ? (
            <>
              NY session <span className="text-ink">{b.session_date}</span> · generated {gen} local
              {b.duration_s != null && <> · {b.duration_s}s</>}
            </>
          ) : (
            "loading…"
          )}
        </span>
        <div className="ml-auto flex items-center gap-2">
          <DryRunPreview />
          <button type="button" className={`${BTN} min-w-[90px]`} onClick={load} disabled={busy}>
            {busy ? "loading…" : "refresh"}
          </button>
        </div>
      </div>
      {err && <div className="border border-bear/40 bg-bear/5 px-3 py-2 text-[12px] text-bear">{err}</div>}

      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="act today" right={b && <Chip tone={high.length ? "bear" : "bull"}>{high.length}</Chip>}>
          <div className="min-h-[96px]">
            {!b ? (
              <div className="p-3"><Skeleton h="h-[72px]" /></div>
            ) : (
              <AlertList alerts={high} newKeys={newKeys} empty={<span className="text-bull">Nothing urgent today.</span>} />
            )}
          </div>
        </Panel>
        <Panel title="watch" right={b && <Chip tone={medium.length ? "amber" : "neutral"}>{medium.length}</Chip>}>
          <div className="min-h-[96px]">
            {!b ? (
              <div className="p-3"><Skeleton h="h-[72px]" /></div>
            ) : (
              <AlertList alerts={medium} newKeys={newKeys} empty={<span className="text-faint">Nothing to watch.</span>} />
            )}
          </div>
        </Panel>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="book" right={<Link to="/positions" className="label-micro text-data hover:underline">positions →</Link>}>
          <div className="min-h-[168px] space-y-3 px-3 py-3 text-[12px]">
            {!b ? (
              <Skeleton h="h-[140px]" />
            ) : (
              <>
                <div>
                  <div className="mb-1 flex items-baseline justify-between tabular-nums">
                    <span className="label-micro text-faint">open heat vs cap (real)</span>
                    <span className={b.risk.over_heat_cap ? "text-bear" : "text-ink"}>
                      {pctFrac(b.positions.heat_pct)} / {pctFrac(b.positions.heat_cap_pct, 0)}
                    </span>
                  </div>
                  <HeatBar v={b.positions.heat_pct} cap={b.positions.heat_cap_pct} />
                </div>
                <div className="grid grid-cols-3 gap-2 tabular-nums">
                  <div>
                    <div className="label-micro text-faint">open</div>
                    <div className="text-ink">
                      {b.positions.n_open_real} real · {b.positions.n_open_paper} paper
                    </div>
                  </div>
                  <div>
                    <div className="label-micro text-faint">unrealized</div>
                    <div className={tone(b.positions.unrealized_pnl)}>{usdSigned(b.positions.unrealized_pnl)}</div>
                  </div>
                  <div>
                    <div className="label-micro text-faint">if all stops hit</div>
                    <div className={tone(b.positions.pnl_if_all_stops_hit)}>{usdSigned(b.positions.pnl_if_all_stops_hit)}</div>
                  </div>
                </div>
                <div>
                  <div className="label-micro mb-1 text-faint">closest to stop</div>
                  {b.positions.closest_to_stop.length === 0 ? (
                    <div className="text-faint">no open real positions</div>
                  ) : (
                    <ul className="space-y-0.5 tabular-nums">
                      {b.positions.closest_to_stop.map((c) => (
                        <li key={c.ticker} className="flex gap-3">
                          <Link to="/positions" className="min-w-[52px] font-bold text-data hover:underline">{c.ticker}</Link>
                          <span className={c.dist_to_stop_r <= 0.5 ? "text-amber" : "text-dim"}>{rFmt(c.dist_to_stop_r)} to stop</span>
                          <span className="text-faint">stop {price(c.stop)} · last {price(c.mark)}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
                {(b.risk.earnings_inside_holds.length > 0 || (b.risk.over_sector_cap ?? []).length > 0) && (
                  <div className="text-[11px] text-amber">
                    {b.risk.earnings_inside_holds.map((e) => (
                      <div key={e.ticker}>
                        {e.ticker}{e.kind === "paper" ? " (paper)" : ""}: earnings {e.earnings} inside the hold ({e.sessions_away} sessions)
                      </div>
                    ))}
                    {(b.risk.over_sector_cap ?? []).map((s) => (
                      <div key={s}>{s} over the sector cap</div>
                    ))}
                  </div>
                )}
                <div className="text-[11px] text-faint">risk budget left for new trades: {usd(b.risk.remaining_risk_budget)}</div>
              </>
            )}
          </div>
        </Panel>

        <Panel title="market" right={<span className="label-micro text-faint">context, not a forecast</span>}>
          <div className="min-h-[168px] space-y-2 px-3 py-3 text-[12px]">
            {!b ? (
              <Skeleton h="h-[140px]" />
            ) : !reg?.ok ? (
              <div className="text-faint">regime unavailable{reg?.error ? `: ${reg.error}` : ""}</div>
            ) : (
              <>
                <div className="flex items-center gap-2 tabular-nums">
                  <Chip tone={regimeTone(reg.label)}>{reg.label}</Chip>
                  <span className="text-dim">since {reg.since ?? "—"}</span>
                  <span className="ml-auto text-dim">
                    VIX {reg.vix?.level != null ? reg.vix.level.toFixed(1) : "—"} ({pctFrac(reg.vix?.pct_1y, 0)} 1y pct) · breadth{" "}
                    {reg.breadth?.above_sma50}/{reg.breadth?.of}
                  </span>
                </div>
                <ul className="list-disc space-y-0.5 pl-4 text-dim">
                  {(reg.reasons ?? []).map((x) => (
                    <li key={x}>{x}</li>
                  ))}
                </ul>
                <div className="grid grid-cols-2 gap-3 pt-1 text-[11px] tabular-nums">
                  <div>
                    <div className="label-micro mb-0.5 text-faint">leading sectors (rs 20d)</div>
                    {sectors.slice(0, 3).map((s) => (
                      <div key={s.etf} className="flex justify-between">
                        <span className="text-ink">{s.etf}</span>
                        <span className={tone(s.rs_20d)}>{(s.rs_20d * 100).toFixed(1)}%</span>
                      </div>
                    ))}
                  </div>
                  <div>
                    <div className="label-micro mb-0.5 text-faint">lagging sectors (rs 20d)</div>
                    {sectors.slice(-3).reverse().map((s) => (
                      <div key={s.etf} className="flex justify-between">
                        <span className="text-ink">{s.etf}</span>
                        <span className={tone(s.rs_20d)}>{(s.rs_20d * 100).toFixed(1)}%</span>
                      </div>
                    ))}
                  </div>
                </div>
              </>
            )}
          </div>
        </Panel>
      </div>

      <Panel
        title="why things moved"
        right={<span className="label-micro text-faint">market · sector · own split · 0 tokens</span>}
      >
        <div className="min-h-[96px] space-y-1 px-3 py-3 text-[12px]">
          {!b ? (
            <Skeleton h="h-[72px]" />
          ) : !b.moves ? (
            <div className="text-faint">move attribution is off (BRIEF_MOVES=0).</div>
          ) : (
            <>
              {b.moves.market?.summary && <div className="text-ink">{b.moves.market.summary}</div>}
              {b.moves.tickers.length === 0 && <div className="text-faint">no held or watched tickers.</div>}
              <ul className="space-y-0.5 tabular-nums">
                {b.moves.tickers.map((r) => (
                  <li key={r.ticker} className="flex items-center gap-2">
                    <Link to={`/t/${r.ticker}`} className="min-w-0 flex-1 truncate text-dim hover:text-ink">
                      {r.line ?? `${r.ticker}: ${r.error ?? "unavailable"}`}
                    </Link>
                    {r.own_label === "unusual" && <Chip tone="amber">unusual own move</Chip>}
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      </Panel>

      <Panel title="watchlist setups" right={<span className="label-micro text-faint">screens, not buy signals</span>}>
        <div className="min-h-[120px]">
          {!b ? (
            <div className="p-3"><Skeleton h="h-[96px]" /></div>
          ) : b.watchlist.length === 0 ? (
            <div className="px-3 py-3 text-[12px] text-faint">
              Watchlist empty (or watchlist alerts are off in <Link to="/settings" className="text-data">settings</Link>).
            </div>
          ) : (
            <table className="w-full text-[12px] tabular-nums">
              <thead>
                <tr className="label-micro text-faint">
                  <th className="px-3 py-1.5 text-left font-normal">ticker</th>
                  <th className="text-right font-normal">last</th>
                  <th className="px-3 text-left font-normal">flags</th>
                  <th className="text-left font-normal">why</th>
                </tr>
              </thead>
              <tbody>
                {b.watchlist.map((w) => {
                  const soon = w.earnings?.sessions_away != null && w.earnings.sessions_away <= 5;
                  return (
                    <tr key={w.ticker} className="border-t border-hairline/60 align-top">
                      <td className="px-3 py-1.5">
                        <Link to={`/t/${w.ticker}`} className="font-bold text-data hover:underline">{w.ticker}</Link>
                      </td>
                      <td className="py-1.5 text-right text-ink">{price(w.last)}</td>
                      <td className="space-x-1 px-3 py-1.5 whitespace-nowrap">
                        {w.setup ? <Chip tone="data">setup</Chip> : <Chip tone="neutral">quiet</Chip>}
                        {w.held && <Chip tone="bull">held</Chip>}
                        {soon && (
                          <Chip tone="amber">
                            earnings {w.earnings!.sessions_away === 0 ? "today" : `in ${w.earnings!.sessions_away}`}
                          </Chip>
                        )}
                      </td>
                      <td className="py-1.5 pr-3 text-[11px] text-dim">
                        {w.error ? <span className="text-bear">{w.error}</span> : w.setup ? w.reasons.join("; ") : "—"}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
      </Panel>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="scoreboard · forward ledger" right={<Link to="/analytics" className="label-micro text-data hover:underline">analytics →</Link>}>
          <div className="min-h-[72px] px-3 py-3 text-[12px] tabular-nums">
            {!b ? (
              <Skeleton h="h-[48px]" />
            ) : sb?.error ? (
              <span className="text-faint">ledger unavailable: {sb.error}</span>
            ) : (
              <div className="flex flex-wrap items-center gap-4">
                <span className="text-dim">
                  scored <span className="text-ink">{sb?.n_scored ?? 0}</span> / {sb?.n_total ?? 0} live calls
                </span>
                <span className="text-dim">
                  5d hit <span className="text-ink">{pctFrac(sb?.hit_rate_5d, 0)}</span> vs base{" "}
                  <span className="text-ink">{pctFrac(sb?.base_rate_5d, 0)}</span> (n={sb?.n_5d ?? 0})
                </span>
                {sb?.preliminary && <Chip tone="amber">preliminary (n&lt;30)</Chip>}
              </div>
            )}
          </div>
        </Panel>
        <Panel title="notes" right={b && <Chip tone="neutral">{low.length}</Chip>}>
          <div className="min-h-[72px]">
            {!b ? (
              <div className="p-3"><Skeleton h="h-[48px]" /></div>
            ) : low.length === 0 ? (
              <div className="px-3 py-3 text-[12px] text-faint">No low-priority notes.</div>
            ) : (
              <>
                <button
                  type="button"
                  className="px-3 py-2 text-[11px] tracking-widest text-dim uppercase hover:text-ink"
                  onClick={() => setShowLow((v) => !v)}
                >
                  {showLow ? "hide" : "show"} {low.length} note{low.length === 1 ? "" : "s"}
                </button>
                {showLow && <AlertList alerts={low} newKeys={newKeys} empty={null} />}
              </>
            )}
          </div>
        </Panel>
      </div>

      {b?.llm_summary?.ok && (b.llm_summary.bullets ?? []).length > 0 && (
        <Panel title="summary (optional LLM, restates the numbers above)">
          <ul className="list-disc space-y-0.5 px-7 py-3 text-[12px] text-dim">
            {b.llm_summary.bullets!.map((x, i) => (
              <li key={i}>{x}</li>
            ))}
          </ul>
        </Panel>
      )}

      {b && <div className="text-[11px] text-faint">{b.disclaimer}</div>}
    </div>
  );
}
