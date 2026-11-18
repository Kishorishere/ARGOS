/* Weekly review — did I follow my rules, and who was right: me, the
   committee, or the rules? Zero LLM; numbers from GET /api/review. */

import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, errorText } from "../lib/api";
import { BTN, rFmt, usdSigned } from "../lib/desk";
import type { BookReview, LedgerWeekSource, Review as ReviewT, ReviewSendResponse, TradeStats } from "../types/review";
import Modal from "../components/Modal";
import { Chip, Empty, KV, Panel } from "../components/ui";

const isNum = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
const pctPlain = (v: number | null | undefined) => (isNum(v) ? `${Math.round(v * 100)}%` : "—");
const pctSigned = (v: number | null | undefined) => (isNum(v) ? `${v >= 0 ? "+" : ""}${(v * 100).toFixed(1)}%` : "—");

function shiftIso(iso: string, days: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

function StatsBlock({ label, s }: { label: string; s: TradeStats }) {
  const exits = Object.entries(s.exit_reasons || {})
    .map(([k, v]) => `${k} ${v}`)
    .join(" · ");
  return (
    <div className="border border-hairline bg-panel px-3 py-2">
      <div className="label-micro mb-1 text-faint">{label}</div>
      {s.n === 0 ? (
        <div className="py-6 text-center text-[11px] text-faint">no closed trades</div>
      ) : (
        <>
          <KV k="closed trades" v={s.n} />
          <KV
            k="expectancy"
            v={<span className={isNum(s.expectancy_r) && s.expectancy_r < 0 ? "text-bear" : "text-bull"}>{rFmt(s.expectancy_r)}</span>}
          />
          <KV k="win rate" v={pctPlain(s.win_rate)} />
          <KV k="total R" v={rFmt(s.total_r, 1)} />
          <KV k="P&L" v={usdSigned(s.pnl)} />
          <KV k="profit factor" v={isNum(s.profit_factor) ? s.profit_factor.toFixed(2) : "—"} />
          <KV k="avg hold" v={isNum(s.avg_hold_sessions) ? `${s.avg_hold_sessions.toFixed(1)} sessions` : "—"} />
          <KV k="exits" v={exits || "—"} />
        </>
      )}
    </div>
  );
}

function BookCard({ kind, b }: { kind: "real" | "paper"; b: BookReview }) {
  return (
    <Panel title={`${kind} book`} right={<span className="text-[10px] text-faint">{b.opened_this_week} opened this week</span>}>
      <div className="grid grid-cols-2 gap-3 p-3">
        <StatsBlock label="this week" s={b.week} />
        <StatsBlock label="all time" s={b.all_time} />
      </div>
    </Panel>
  );
}

export default function Review() {
  const [asOf, setAsOf] = useState<string | undefined>(undefined);
  const [data, setData] = useState<ReviewT | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [preview, setPreview] = useState<ReviewSendResponse | null>(null);
  const [pvBusy, setPvBusy] = useState(false);
  const [pvErr, setPvErr] = useState<string | null>(null);
  const [latestEnd, setLatestEnd] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    setErr(null);
    api
      .review(asOf)
      .then((d) => {
        if (!alive) return;
        setData(d);
        if (!asOf) setLatestEnd(d.week.end);
      })
      .catch((e) => alive && setErr(errorText(e)))
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
  }, [asOf]);

  const go = (weeks: number) => {
    if (!data) return;
    // Friday of the target week (week.start is the Monday)
    setAsOf(shiftIso(data.week.start, 4 + weeks * 7));
  };
  const atLatest = !data || !latestEnd || data.week.end >= latestEnd;

  const doPreview = useCallback(async () => {
    setPvBusy(true);
    setPvErr(null);
    try {
      setPreview(await api.reviewDryRun());
    } catch (e) {
      setPvErr(errorText(e));
    } finally {
      setPvBusy(false);
    }
  }, []);

  const lw = data && !("error" in data.ledger_week) ? (data.ledger_week as Record<string, LedgerWeekSource>) : null;
  const sources = Array.from(new Set([...Object.keys(lw ?? {}), ...Object.keys(data?.ledger_all ?? {})])).sort();

  return (
    <div className="mx-auto max-w-[1280px] space-y-4 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-baseline gap-3">
          <h1 className="text-[15px] font-semibold text-ink">Weekly review</h1>
          <span className="min-w-[190px] text-[11px] text-dim tabular-nums">
            {data ? `${data.week.start} → ${data.week.end} (NY)` : "loading…"}
          </span>
        </div>
        <div className="flex items-center gap-2">
          <button type="button" className={BTN} onClick={() => go(-1)} disabled={!data || loading}>
            ← prev week
          </button>
          <button type="button" className={BTN} onClick={() => go(1)} disabled={atLatest || loading}>
            next week →
          </button>
          <button type="button" className={`${BTN} min-w-[250px]`} onClick={doPreview} disabled={pvBusy}>
            {pvBusy ? "composing…" : "preview weekly message (dry run)"}
          </button>
        </div>
      </div>
      {pvErr && <div className="text-[11px] text-bear">{pvErr}</div>}
      {err && (
        <Panel>
          <Empty>{err}</Empty>
        </Panel>
      )}

      {!data && !err && (
        <div className="space-y-4">
          <div className="grid gap-4 lg:grid-cols-2">
            <div className="h-[300px] animate-pulse bg-panel-2/60" />
            <div className="h-[300px] animate-pulse bg-panel-2/60" />
          </div>
          <div className="h-[160px] animate-pulse bg-panel-2/60" />
        </div>
      )}

      {data && (
        <div className={`space-y-4 transition-opacity ${loading ? "opacity-50" : ""}`}>
          <div className="grid gap-4 lg:grid-cols-2">
            <BookCard kind="real" b={data.real} />
            <BookCard kind="paper" b={data.paper} />
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Panel title="Discipline" right={data.discipline.length ? <Chip tone="bear">{data.discipline.length} flags</Chip> : undefined}>
              <div className="min-h-[100px] px-3 py-2">
                {data.discipline.length === 0 ? (
                  <div className="py-6 text-center text-[12px] text-bull">No rule breaks this week.</div>
                ) : (
                  <ul className="space-y-1 text-[12px]">
                    {data.discipline.map((d, i) => (
                      <li key={i} className="border-l-2 border-bear pl-2 text-bear">
                        <Link to={`/t/${d.ticker}`} className="font-semibold hover:underline">
                          {d.ticker}
                        </Link>{" "}
                        <span className="text-faint">[{d.kind}] {d.at}</span> — {d.issue}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </Panel>

            <Panel
              title="Overrides · you vs committee"
              right={data.overrides.preliminary ? <Chip tone="amber">preliminary (n&lt;30)</Chip> : undefined}
            >
              <div className="min-h-[100px] px-3 py-2">
                {data.overrides.n === 0 ? (
                  <div className="py-6 text-center text-[11px] text-faint">
                    no overrides yet — use "I disagree" on a committee decision
                  </div>
                ) : (
                  <>
                    <div className="mb-2 flex gap-6 text-[12px] tabular-nums">
                      <span>
                        you <span className="text-ink">{pctPlain(data.overrides.user_hit_rate)}</span>
                      </span>
                      <span>
                        committee <span className="text-ink">{pctPlain(data.overrides.committee_hit_rate)}</span>
                      </span>
                      <span className="text-faint">
                        right on 5-day moves · n={data.overrides.n_scored}/{data.overrides.n}
                      </span>
                    </div>
                    <div className="max-h-[180px] overflow-y-auto">
                      <table className="w-full text-[11.5px] tabular-nums">
                        <thead className="sticky top-0 bg-panel">
                          <tr className="label-micro text-faint">
                            <th className="py-1 text-left font-normal">date</th>
                            <th className="text-left font-normal">ticker</th>
                            <th className="text-left font-normal">committee</th>
                            <th className="text-left font-normal">you</th>
                            <th className="text-right font-normal">+5d</th>
                          </tr>
                        </thead>
                        <tbody>
                          {data.overrides.rows.map((o, i) => (
                            <tr key={i} className="border-t border-hairline/60">
                              <td className="py-0.5 text-dim">{o.as_of}</td>
                              <td className="text-ink">{o.ticker}</td>
                              <td className={o.committee_right == null ? "text-dim" : o.committee_right ? "text-bull" : "text-bear"}>
                                {o.committee_action ?? "—"}
                              </td>
                              <td className={o.user_right == null ? "text-dim" : o.user_right ? "text-bull" : "text-bear"}>
                                {o.user_action ?? "—"}
                              </td>
                              <td className="text-right text-dim">{o.fwd_5 == null ? "pending" : pctSigned(o.fwd_5)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </>
                )}
              </div>
            </Panel>
          </div>

          <Panel title="Closed this week" right={<span className="text-[10px] text-faint">{data.closed_this_week.length} trades</span>}>
            <div className="min-h-[80px] px-3 py-2">
              {data.closed_this_week.length === 0 ? (
                <div className="py-5 text-center text-[11px] text-faint">no trades closed this week</div>
              ) : (
                <table className="w-full text-[12px] tabular-nums">
                  <thead>
                    <tr className="label-micro text-faint">
                      <th className="py-1 text-left font-normal">exit</th>
                      <th className="text-left font-normal">ticker</th>
                      <th className="text-left font-normal">book</th>
                      <th className="text-left font-normal">entry</th>
                      <th className="text-right font-normal">R</th>
                      <th className="text-right font-normal">P&amp;L</th>
                      <th className="text-left font-normal pl-4">reason</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.closed_this_week.map((c) => (
                      <tr key={c.id} className="border-t border-hairline/60">
                        <td className="py-1 text-dim">{c.exit_date}</td>
                        <td>
                          <Link to={`/t/${c.ticker}`} className="text-data hover:underline">
                            {c.ticker}
                          </Link>
                        </td>
                        <td className="text-dim">{c.kind}</td>
                        <td className="text-dim">{c.entry_date}</td>
                        <td className={`text-right ${isNum(c.realized_r) && c.realized_r < 0 ? "text-bear" : "text-bull"}`}>
                          {rFmt(c.realized_r)}
                        </td>
                        <td className="text-right text-ink">{usdSigned(c.realized_pnl)}</td>
                        <td className="pl-4 text-dim">{c.exit_reason ?? "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </Panel>

          <Panel title="Forward ledger by source" right={<Link to="/analytics" className="text-[10px] text-data">analytics →</Link>}>
            <div className="min-h-[90px] px-3 py-2">
              {"error" in data.ledger_week && <div className="text-[11px] italic text-faint">{String(data.ledger_week.error)}</div>}
              {sources.length === 0 ? (
                <div className="py-5 text-center text-[11px] text-faint">no forward-ledger records yet</div>
              ) : (
                <table className="w-full text-[12px] tabular-nums">
                  <thead>
                    <tr className="label-micro text-faint">
                      <th className="py-1 text-left font-normal">source</th>
                      <th className="text-right font-normal">calls this week</th>
                      <th className="text-right font-normal">long</th>
                      <th className="text-right font-normal">right at 5d (so far)</th>
                      <th className="text-right font-normal">all-time 5d hit</th>
                      <th className="text-right font-normal">base rate</th>
                      <th className="text-right font-normal">n</th>
                    </tr>
                  </thead>
                  <tbody>
                    {sources.map((s) => {
                      const w = lw?.[s];
                      const a = data.ledger_all?.[s];
                      return (
                        <tr key={s} className="border-t border-hairline/60">
                          <td className="py-1 text-ink">{s}</td>
                          <td className="text-right text-dim">{w?.n ?? 0}</td>
                          <td className="text-right text-dim">{w?.n_long ?? 0}</td>
                          <td className="text-right text-dim">{w ? `${w.n_right_5d}/${w.n_scored_5d}` : "—"}</td>
                          <td className="text-right text-ink">{pctPlain(a?.hit_rate)}</td>
                          <td className="text-right text-dim">{pctPlain(a?.base_rate)}</td>
                          <td className="text-right text-dim">{a?.n ?? 0}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              )}
            </div>
          </Panel>

          <div className="text-[11px] text-faint">{data.note}</div>
        </div>
      )}

      {preview && (
        <Modal title="weekly message · dry run (nothing sent)" onClose={() => setPreview(null)} width="max-w-2xl">
          <pre className="max-h-[60vh] overflow-auto whitespace-pre-wrap border border-hairline bg-panel-2 p-3 text-[12px] leading-relaxed text-ink">
            {preview.message}
          </pre>
        </Modal>
      )}
    </div>
  );
}
