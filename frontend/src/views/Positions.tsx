/* Positions — real + paper books, marked to market (zero LLM).
   Header tiles answer "how much am I risking right now?"; the table answers
   "which position needs me today?" (near stop, stop touched, time stop due). */
import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { api, errorText } from "../lib/api";
import type {
  Book,
  ClosedPosition,
  ExitReason,
  ImportPreview,
  Kind,
  MarkedPosition,
  PositionsResponse,
  Settings,
} from "../types/positions";
import { Chip, Empty, Panel } from "../components/ui";
import Modal, { Field } from "../components/Modal";
import PositionForm from "../components/PositionForm";
import {
  BTN,
  BTN_PRIMARY,
  INPUT,
  daysBetween,
  downloadJson,
  parseNum,
  pctFrac,
  price,
  rFmt,
  todayIso,
  tone,
  usd,
  usdSigned,
} from "../lib/desk";

export default function Positions() {
  const [data, setData] = useState<PositionsResponse | null>(null);
  const [settings, setSettings] = useState<Settings | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [book, setBook] = useState<Kind>("real");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const [importing, setImporting] = useState(false);
  const [editing, setEditing] = useState<MarkedPosition | null>(null);
  const [closing, setClosing] = useState<MarkedPosition | null>(null);

  const load = useCallback(async () => {
    try {
      const r = await api.positions();
      setData(r);
      setErr(null);
    } catch (e) {
      setErr(errorText(e));
    }
  }, []);

  useEffect(() => {
    load();
    api.settings().then((r) => setSettings(r.settings)).catch(() => {});
  }, [load]);

  async function refresh() {
    setBusy(true);
    setNote(null);
    try {
      const r = await api.refreshPositions();
      setData(r);
      setNote(r.persisted_updates ? `${r.persisted_updates} position(s) updated (trail / splits)` : "no trail or split changes");
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  async function backup() {
    try {
      downloadJson(`argos-positions-${todayIso()}.json`, await api.exportPositions());
    } catch (e) {
      setErr(errorText(e));
    }
  }

  const rows = useMemo(() => (data?.positions ?? []).filter((p) => p.kind === book), [data, book]);
  const closed = useMemo(
    () => (data?.closed ?? []).filter((p) => p.kind === book).sort((a, b) => String(b.exit_date).localeCompare(String(a.exit_date))),
    [data, book],
  );
  const b: Book | null = data ? data.books[book] : null;
  const nearR = settings?.near_stop_r ?? 0.5;

  return (
    <div className="space-y-4 p-4">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex gap-1">
          {(["real", "paper"] as const).map((k) => (
            <button
              key={k}
              type="button"
              onClick={() => setBook(k)}
              className={`border px-3 py-1 text-[11px] tracking-[0.15em] uppercase ${
                book === k ? "border-data/60 bg-data/10 text-ink" : "border-hairline text-dim hover:text-ink"
              }`}
            >
              {k} book
              <span className="ml-1.5 text-faint">{data ? data.books[k].n_open : "·"}</span>
            </button>
          ))}
        </div>
        <span className="text-[10px] uppercase tracking-widest text-faint">
          {data ? `marked ${data.as_of} · NY session ${data.session_date}` : "loading…"}
        </span>
        <span className="ml-auto flex items-center gap-2">
          {note && <span className="text-[11px] text-dim">{note}</span>}
          <button type="button" className={`${BTN} min-w-[190px]`} onClick={refresh} disabled={busy}>
            {busy ? "refreshing…" : "refresh & apply trails"}
          </button>
          <button type="button" className={BTN} onClick={() => setImporting(true)}>
            import csv
          </button>
          <button type="button" className={BTN} onClick={backup}>
            download backup
          </button>
          <button type="button" className={BTN_PRIMARY} onClick={() => setAdding(true)}>
            + add position
          </button>
        </span>
      </div>

      {err && <div className="border border-bear/40 bg-bear/10 px-3 py-2 text-[12px] text-bear">{err}</div>}

      <Tiles book={b} />
      <SectorBars book={b} />

      <Panel
        title={`open positions · ${book}`}
        right={b && b.over_heat_cap ? <Chip tone="bear">over heat cap</Chip> : undefined}
      >
        {!data ? (
          <div className="h-[180px] animate-pulse bg-panel-2/60" />
        ) : rows.length === 0 ? (
          <Empty>no open {book} positions — add one, import a CSV, or use a ticker's trade plan</Empty>
        ) : (
          <OpenTable rows={rows} nearR={nearR} onEdit={setEditing} onClose={setClosing} onChanged={load} />
        )}
      </Panel>

      <Panel title={`closed trades · ${book}`} right={<Chip tone="neutral">{closed.length}</Chip>}>
        {!data ? (
          <div className="h-[80px] animate-pulse bg-panel-2/60" />
        ) : closed.length === 0 ? (
          <Empty>no closed {book} trades yet</Empty>
        ) : (
          <ClosedTable rows={closed} />
        )}
      </Panel>

      {adding && (
        <PositionForm
          initial={{ kind: book }}
          onClose={() => setAdding(false)}
          onSaved={() => {
            setAdding(false);
            load();
          }}
        />
      )}
      {editing && (
        <EditDialog
          p={editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            load();
          }}
        />
      )}
      {closing && (
        <CloseDialog
          p={closing}
          onClose={() => setClosing(null)}
          onSaved={() => {
            setClosing(null);
            load();
          }}
        />
      )}
      {importing && (
        <ImportDialog
          defaultKind={book}
          onClose={() => setImporting(false)}
          onDone={() => {
            load();
          }}
        />
      )}
    </div>
  );
}

/* ── Header tiles ──────────────────────────────────────────────────────── */

function Tile({ label, value, sub, valueClass = "text-ink" }: { label: string; value: ReactNode; sub?: ReactNode; valueClass?: string }) {
  return (
    <div className="panel min-h-[76px] px-3 py-2">
      <div className="label-micro text-faint">{label}</div>
      <div className={`mt-1 text-[18px] font-medium tabular-nums ${valueClass}`}>{value}</div>
      {sub && <div className="mt-0.5 text-[10px] text-faint">{sub}</div>}
    </div>
  );
}

function Tiles({ book }: { book: Book | null }) {
  if (!book) {
    return (
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        {Array.from({ length: 6 }).map((_, i) => (
          <div key={i} className="panel h-[76px] animate-pulse bg-panel-2/60" />
        ))}
      </div>
    );
  }
  const heatPct = book.heat_pct ?? 0;
  const cap = book.heat_cap_pct || 0.06;
  const fill = Math.min(1, heatPct / cap);
  return (
    <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
      <Tile label="sizing equity" value={usd(book.sizing_equity)} sub={`realized ${usdSigned(book.realized_pnl)}`} />
      <div className="panel min-h-[76px] px-3 py-2">
        <div className="label-micro text-faint">open heat vs cap</div>
        <div className={`mt-1 text-[18px] font-medium tabular-nums ${book.over_heat_cap ? "text-bear" : "text-ink"}`}>
          {pctFrac(heatPct)} <span className="text-[11px] text-faint">/ {pctFrac(cap, 0)}</span>
        </div>
        <div className="mt-1 h-1.5 bg-panel-2">
          <div
            className={`h-full ${book.over_heat_cap ? "bg-bear" : fill > 0.8 ? "bg-amber" : "bg-data"}`}
            style={{ width: `${fill * 100}%` }}
          />
        </div>
      </div>
      <Tile label="risk budget left" value={usd(book.remaining_risk_budget)} sub={`heat ${usd(book.heat)} at risk vs entry`} />
      <Tile
        label="p&l if all stops hit"
        value={usdSigned(book.pnl_if_all_stops_hit)}
        valueClass={tone(book.pnl_if_all_stops_hit)}
        sub={`gives back ${usd(book.giveback_if_all_stops_hit)} from here`}
      />
      <Tile label="unrealized p&l" value={usdSigned(book.unrealized_pnl)} valueClass={tone(book.unrealized_pnl)} sub={`${book.n_open} open`} />
      <Tile label="exposure" value={pctFrac(book.exposure_pct)} sub={`notional ${usd(book.notional)} · cash ≈ ${usd(book.cash_estimate)}`} />
    </div>
  );
}

function SectorBars({ book }: { book: Book | null }) {
  const entries = book ? Object.entries(book.sector_exposure_pct) : [];
  const cap = book?.sector_cap_pct ?? 0.3;
  return (
    <Panel title="sector exposure vs cap" right={book ? <Chip tone="neutral">cap {pctFrac(cap, 0)}</Chip> : undefined}>
      <div className="min-h-[44px] space-y-1.5 px-3 py-2">
        {!book ? (
          <div className="h-[28px] animate-pulse bg-panel-2/60" />
        ) : entries.length === 0 ? (
          <div className="text-[11px] text-faint">no exposure</div>
        ) : (
          entries.map(([s, v]) => {
            const over = book.over_sector_cap.includes(s);
            const scale = Math.max(cap * 1.5, ...entries.map(([, x]) => x));
            return (
              <div key={s} className="flex items-center gap-3 text-[11px]">
                <span className="w-44 truncate text-dim">{s}</span>
                <div className="relative h-2 flex-1 bg-panel-2">
                  <div className={`h-full ${over ? "bg-bear" : "bg-data/70"}`} style={{ width: `${Math.min(1, v / scale) * 100}%` }} />
                  <div className="absolute top-[-2px] h-3 w-px bg-amber" style={{ left: `${(cap / scale) * 100}%` }} title="cap" />
                </div>
                <span className={`w-14 text-right tabular-nums ${over ? "text-bear" : "text-ink"}`}>{pctFrac(v)}</span>
              </div>
            );
          })
        )}
      </div>
    </Panel>
  );
}

/* ── Open positions table ─────────────────────────────────────────────── */

function OpenTable({
  rows,
  nearR,
  onEdit,
  onClose,
  onChanged,
}: {
  rows: MarkedPosition[];
  nearR: number;
  onEdit: (p: MarkedPosition) => void;
  onClose: (p: MarkedPosition) => void;
  onChanged: () => void;
}) {
  const [confirmDel, setConfirmDel] = useState<string | null>(null);
  const [delErr, setDelErr] = useState<string | null>(null);

  async function remove(id: string) {
    try {
      await api.deletePosition(id);
      setConfirmDel(null);
      onChanged();
    } catch (e) {
      setDelErr(errorText(e));
    }
  }

  return (
    <div className="overflow-x-auto">
      {delErr && <div className="px-3 py-1 text-[11px] text-bear">{delErr}</div>}
      <table className="w-full text-[12px] tabular-nums">
        <thead>
          <tr className="label-micro text-faint">
            <th className="px-3 py-1.5 text-left font-normal">ticker</th>
            <th className="text-right font-normal">qty</th>
            <th className="text-right font-normal">entry</th>
            <th className="text-right font-normal">mark</th>
            <th className="text-right font-normal">p&l</th>
            <th className="text-right font-normal">r</th>
            <th className="text-right font-normal">stop</th>
            <th className="text-right font-normal">to stop</th>
            <th className="text-right font-normal">target</th>
            <th className="text-right font-normal">bars / time stop</th>
            <th className="px-2 text-left font-normal">sector</th>
            <th className="px-3 text-right font-normal">actions</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((p) => {
            const danger = p.below_stop || p.stop_touched;
            const near = !danger && p.dist_to_stop_r != null && p.dist_to_stop_r <= nearR;
            return (
              <tr key={p.id} className={`border-t border-hairline/60 ${danger ? "bg-bear/5" : near ? "bg-amber/5" : ""}`}>
                <td className="px-3 py-1.5">
                  <Link to={`/t/${p.ticker}`} className="font-medium text-data hover:underline">
                    {p.ticker}
                  </Link>
                  {p.source === "plan" && <span className="ml-1.5 text-[9px] uppercase text-faint">plan</span>}
                  {p.error && <div className="text-[10px] text-bear">{p.error}</div>}
                </td>
                <td className="text-right text-dim">{p.qty.toLocaleString("en-US", { maximumFractionDigits: 4 })}</td>
                <td className="text-right text-dim">
                  {price(p.entry_price)}
                  <div className="text-[10px] text-faint">{p.entry_date}</div>
                </td>
                <td className="text-right text-ink">
                  {price(p.mark)}
                  <div className="text-[10px] text-faint">
                    {p.stale ? <span className="text-amber">stale · {p.mark_asof ?? "—"}</span> : p.mark_asof ?? "—"}
                  </div>
                </td>
                <td className={`text-right ${tone(p.unrealized_pnl)}`}>{usdSigned(p.unrealized_pnl)}</td>
                <td className={`text-right ${tone(p.unrealized_r)}`}>{rFmt(p.unrealized_r)}</td>
                <td className="text-right text-ink">
                  {price(p.stop)}
                  {p.stop_raised && (
                    <span className="ml-1 text-[9px] uppercase text-bull" title={`was ${price(p.stop_before_refresh)}`}>
                      ↑ trail
                    </span>
                  )}
                </td>
                <td className={`text-right ${danger ? "text-bear" : near ? "text-amber" : "text-dim"}`}>
                  {rFmt(p.dist_to_stop_r)}
                  <div className="text-[10px]">
                    {danger ? (p.below_stop ? "below stop" : "stop touched") : p.dist_to_stop_atr != null ? `${p.dist_to_stop_atr.toFixed(1)} ATR` : ""}
                  </div>
                </td>
                <td className="text-right text-dim">
                  {price(p.target)}
                  <div className={`text-[10px] ${p.target_touched ? "text-bull" : "text-faint"}`}>
                    {p.target_touched ? "target touched" : p.dist_to_target_r != null ? `${p.dist_to_target_r.toFixed(2)}R away` : ""}
                  </div>
                </td>
                <td className={`text-right ${p.time_stop_due ? "text-amber" : "text-dim"}`}>
                  {p.bars_held ?? "—"} / {p.time_stop_bars ?? "—"}
                  {p.time_stop_due && <div className="text-[10px]">time stop due</div>}
                </td>
                <td className="max-w-[140px] truncate px-2 text-dim">{p.sector ?? "—"}</td>
                <td className="whitespace-nowrap px-3 text-right">
                  <span className="inline-flex gap-1">
                    <button type="button" className={BTN} onClick={() => onEdit(p)}>
                      edit
                    </button>
                    <button type="button" className={BTN} onClick={() => onClose(p)}>
                      close
                    </button>
                    {confirmDel === p.id ? (
                      <>
                        <button type="button" className={`${BTN} border-bear/60 text-bear`} onClick={() => remove(p.id)}>
                          delete?
                        </button>
                        <button type="button" className={BTN} onClick={() => setConfirmDel(null)}>
                          ✕
                        </button>
                      </>
                    ) : (
                      <button type="button" className={BTN} onClick={() => setConfirmDel(p.id)} title="delete (no trade record)">
                        ×
                      </button>
                    )}
                  </span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function ClosedTable({ rows }: { rows: ClosedPosition[] }) {
  return (
    <div className="max-h-[340px] overflow-y-auto">
      <table className="w-full text-[12px] tabular-nums">
        <thead className="sticky top-0 bg-panel">
          <tr className="label-micro text-faint">
            <th className="px-3 py-1.5 text-left font-normal">exit date</th>
            <th className="text-left font-normal">ticker</th>
            <th className="text-right font-normal">entry → exit</th>
            <th className="text-right font-normal">r</th>
            <th className="text-right font-normal">p&l</th>
            <th className="px-2 text-left font-normal">reason</th>
            <th className="px-3 text-right font-normal">held (days)</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((p) => (
            <tr key={p.id} className="border-t border-hairline/60">
              <td className="px-3 py-1 text-dim">{p.exit_date ?? "—"}</td>
              <td>
                <Link to={`/t/${p.ticker}`} className="text-data hover:underline">
                  {p.ticker}
                </Link>
              </td>
              <td className="text-right text-dim">
                {price(p.entry_price)} → {price(p.exit_price ?? null)}
              </td>
              <td className={`text-right ${tone(p.realized_r)}`}>{rFmt(p.realized_r)}</td>
              <td className={`text-right ${tone(p.realized_pnl)}`}>{usdSigned(p.realized_pnl)}</td>
              <td className="px-2 text-dim">{p.exit_reason ?? "—"}</td>
              <td className="px-3 text-right text-dim">{p.exit_date ? daysBetween(p.entry_date, p.exit_date) : "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/* ── Edit / close dialogs ─────────────────────────────────────────────── */

function EditDialog({ p, onClose, onSaved }: { p: MarkedPosition; onClose: () => void; onSaved: () => void }) {
  const [stop, setStop] = useState(String(p.stop));
  const [target, setTarget] = useState(p.target != null ? String(p.target) : "");
  const [trail, setTrail] = useState(p.trail_atr_mult != null ? String(p.trail_atr_mult) : "");
  const [timeStop, setTimeStop] = useState(p.time_stop_bars != null ? String(p.time_stop_bars) : "");
  const [qty, setQty] = useState(String(p.qty));
  const [notes, setNotes] = useState(p.notes ?? "");
  const [confirmLower, setConfirmLower] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const newStop = parseNum(stop);
  const lowering = newStop != null && newStop < p.stop - 1e-9;

  async function save() {
    if (lowering && !confirmLower) {
      setConfirmLower(true);
      return;
    }
    setBusy(true);
    setErr(null);
    try {
      await api.updatePosition(p.id, {
        stop: newStop,
        target: parseNum(target),
        trail_atr_mult: parseNum(trail),
        time_stop_bars: parseNum(timeStop),
        qty: parseNum(qty),
        notes,
      });
      onSaved();
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal title={`edit ${p.ticker} · ${p.kind}`} onClose={onClose}>
      <div className="grid grid-cols-2 gap-3">
        <Field label="stop" hint={`initial ${price(p.initial_stop)} · 1R = ${price(p.entry_price - p.initial_stop)}`}>
          <input className={`${INPUT} w-full`} value={stop} onChange={(e) => { setStop(e.target.value); setConfirmLower(false); }} />
        </Field>
        <Field label="target">
          <input className={`${INPUT} w-full`} value={target} onChange={(e) => setTarget(e.target.value)} />
        </Field>
        <Field label="trail × ATR" hint="0 = no trail">
          <input className={`${INPUT} w-full`} value={trail} onChange={(e) => setTrail(e.target.value)} />
        </Field>
        <Field label="time stop (sessions)">
          <input className={`${INPUT} w-full`} value={timeStop} onChange={(e) => setTimeStop(e.target.value)} />
        </Field>
        <Field label="quantity">
          <input className={`${INPUT} w-full`} value={qty} onChange={(e) => setQty(e.target.value)} />
        </Field>
        <Field label="notes">
          <input className={`${INPUT} w-full`} value={notes} onChange={(e) => setNotes(e.target.value)} />
        </Field>
      </div>
      {lowering && (
        <div className="mt-3 border border-amber/50 bg-amber/10 px-2 py-1.5 text-[11px] text-amber">
          Lowering a stop widens your risk after entry — it is logged as a rule break ("manual LOWER") and shows up in the weekly review.
          {confirmLower ? " Click save again to confirm." : ""}
        </div>
      )}
      {p.stop_history.length > 0 && (
        <div className="mt-3">
          <div className="label-micro mb-1 text-faint">stop history</div>
          <ul className="max-h-[110px] space-y-0.5 overflow-y-auto text-[11px] text-dim tabular-nums">
            {p.stop_history.map((h, i) => (
              <li key={i}>
                <span className="text-faint">{String(h.at).slice(0, 10)}</span> · {price(h.stop)}
                {h.from != null && <span className="text-faint"> (from {price(h.from)})</span>} · {h.why}
              </li>
            ))}
          </ul>
        </div>
      )}
      {err && <div className="mt-2 text-[11px] text-bear">{err}</div>}
      <div className="mt-3 flex gap-2">
        <button type="button" className={lowering ? `${BTN_PRIMARY} border-amber/60 text-amber` : BTN_PRIMARY} onClick={save} disabled={busy}>
          {busy ? "saving…" : lowering && confirmLower ? "confirm lower stop" : "save"}
        </button>
        <button type="button" className={BTN} onClick={onClose}>
          cancel
        </button>
      </div>
    </Modal>
  );
}

const REASONS: ExitReason[] = ["stop", "target", "trailing", "time", "manual", "earnings", "other"];

function CloseDialog({ p, onClose, onSaved }: { p: MarkedPosition; onClose: () => void; onSaved: () => void }) {
  const [px, setPx] = useState(p.mark != null ? p.mark.toFixed(2) : "");
  const [date, setDate] = useState(todayIso());
  const [reason, setReason] = useState<ExitReason>(p.stop_touched ? "stop" : p.target_touched ? "target" : "manual");
  const [fees, setFees] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const exit = parseNum(px);
  const r = exit != null ? (exit - p.entry_price) / Math.max(p.entry_price - p.initial_stop, 1e-9) : null;

  async function save() {
    if (!exit) return;
    setBusy(true);
    setErr(null);
    try {
      await api.closePosition(p.id, { exit_price: exit, exit_date: date, exit_reason: reason, fees: parseNum(fees) ?? 0 });
      onSaved();
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal title={`close ${p.ticker} · ${p.kind}`} onClose={onClose} width="max-w-md">
      <div className="grid grid-cols-2 gap-3">
        <Field label="exit price">
          <input className={`${INPUT} w-full`} value={px} onChange={(e) => setPx(e.target.value)} />
        </Field>
        <Field label="exit date">
          <input className={`${INPUT} w-full`} type="date" value={date} onChange={(e) => setDate(e.target.value)} />
        </Field>
        <Field label="reason">
          <select className={`${INPUT} w-full`} value={reason} onChange={(e) => setReason(e.target.value as ExitReason)}>
            {REASONS.map((x) => (
              <option key={x} value={x}>
                {x}
              </option>
            ))}
          </select>
        </Field>
        <Field label="fees ($)">
          <input className={`${INPUT} w-full`} value={fees} onChange={(e) => setFees(e.target.value)} />
        </Field>
      </div>
      <div className="mt-3 border border-hairline bg-panel-2 px-2 py-1.5 text-[11px] text-dim tabular-nums">
        result ≈ <span className={tone(r)}>{rFmt(r)}</span> ·{" "}
        <span className={tone(exit != null ? (exit - p.entry_price) * p.qty : null)}>
          {usdSigned(exit != null ? (exit - p.entry_price) * p.qty - (parseNum(fees) ?? 0) : null)}
        </span>
      </div>
      {err && <div className="mt-2 text-[11px] text-bear">{err}</div>}
      <div className="mt-3 flex gap-2">
        <button type="button" className={BTN_PRIMARY} onClick={save} disabled={busy || !exit}>
          {busy ? "closing…" : "close position"}
        </button>
        <button type="button" className={BTN} onClick={onClose}>
          cancel
        </button>
      </div>
    </Modal>
  );
}

/* ── CSV import ───────────────────────────────────────────────────────── */

interface EditRow {
  include: boolean;
  ticker: string;
  qty: string;
  entry_price: string;
  entry_date: string;
  stop: string;
  warnings: string[];
}

function ImportDialog({ defaultKind, onClose, onDone }: { defaultKind: Kind; onClose: () => void; onDone: () => void }) {
  const [text, setText] = useState("");
  const [preview, setPreview] = useState<ImportPreview | null>(null);
  const [rows, setRows] = useState<EditRow[]>([]);
  const [kind, setKind] = useState<Kind>(defaultKind);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [result, setResult] = useState<{ created: number; errors: { ticker: string; error: string }[] } | null>(null);

  async function onFile(f: File | undefined) {
    if (!f) return;
    setText(await f.text());
  }

  async function runPreview() {
    setBusy(true);
    setErr(null);
    setResult(null);
    try {
      const p = await api.importPreview(text);
      setPreview(p);
      setRows(
        (p.rows ?? []).map((r) => ({
          include: true,
          ticker: r.ticker,
          qty: String(r.qty),
          entry_price: r.entry_price != null ? String(r.entry_price) : "",
          entry_date: r.entry_date ?? "",
          stop: "",
          warnings: r.warnings,
        })),
      );
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  const ready = rows.filter((r) => r.include && parseNum(r.qty) && parseNum(r.entry_price));

  async function commit() {
    setBusy(true);
    setErr(null);
    try {
      const res = await api.importCommit(
        ready.map((r) => ({
          ticker: r.ticker,
          qty: parseNum(r.qty)!,
          entry_price: parseNum(r.entry_price)!,
          entry_date: r.entry_date || null,
          stop: parseNum(r.stop) ?? null,
        })),
        kind,
      );
      setResult({ created: res.created.length, errors: res.errors });
      onDone();
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  const upd = (i: number, k: keyof EditRow, v: string | boolean) =>
    setRows((rs) => rs.map((r, j) => (j === i ? { ...r, [k]: v } : r)));

  return (
    <Modal title="import positions csv" onClose={onClose} width="max-w-3xl">
      <div className="space-y-2">
        <div className="text-[11px] text-dim">
          Broker exports from IBKR (Flex · Open Positions), Schwab and Fidelity are recognised; other layouts work if they have a
          symbol and quantity column. Nothing is saved until you commit. Blank stops default to entry − k×ATR (flagged auto-stop).
        </div>
        <div className="flex items-center gap-2">
          <input type="file" accept=".csv,text/csv" onChange={(e) => onFile(e.target.files?.[0])} className="text-[11px] text-dim" />
          <span className="text-[10px] text-faint">or paste below</span>
        </div>
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          rows={5}
          className="w-full border border-hairline bg-panel-2 px-2 py-1.5 font-mono text-[11px] text-ink outline-none focus:border-data/60"
          placeholder="Symbol,Quantity,Average Cost Basis&#10;NVDA,10,120.50"
        />
        <button type="button" className={BTN} onClick={runPreview} disabled={busy || !text.trim()}>
          {busy && !preview ? "parsing…" : "preview"}
        </button>

        {preview && !preview.ok && (
          <div className="border border-bear/40 bg-bear/10 px-2 py-1.5 text-[11px] text-bear">
            {preview.error}
            {preview.first_lines && <pre className="mt-1 whitespace-pre-wrap text-dim">{preview.first_lines.join("\n")}</pre>}
          </div>
        )}

        {preview?.ok && (
          <>
            <div className="text-[10px] text-faint">
              header on line {preview.header_line} · mapping{" "}
              {Object.entries(preview.mapping ?? {})
                .map(([k, v]) => `${k}←"${v}"`)
                .join(", ")}
            </div>
            <div className="max-h-[260px] overflow-y-auto border border-hairline">
              <table className="w-full text-[12px] tabular-nums">
                <thead className="sticky top-0 bg-panel">
                  <tr className="label-micro text-faint">
                    <th className="px-2 py-1 text-left font-normal">use</th>
                    <th className="text-left font-normal">ticker</th>
                    <th className="text-left font-normal">qty</th>
                    <th className="text-left font-normal">entry price</th>
                    <th className="text-left font-normal">entry date</th>
                    <th className="text-left font-normal">stop (opt.)</th>
                    <th className="px-2 text-left font-normal">warnings</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r, i) => (
                    <tr key={i} className="border-t border-hairline/60">
                      <td className="px-2">
                        <input type="checkbox" checked={r.include} onChange={(e) => upd(i, "include", e.target.checked)} />
                      </td>
                      <td className="text-ink">{r.ticker}</td>
                      <td>
                        <input className={`${INPUT} w-20`} value={r.qty} onChange={(e) => upd(i, "qty", e.target.value)} />
                      </td>
                      <td>
                        <input className={`${INPUT} w-24`} value={r.entry_price} onChange={(e) => upd(i, "entry_price", e.target.value)} />
                      </td>
                      <td>
                        <input className={`${INPUT} w-32`} type="date" value={r.entry_date} onChange={(e) => upd(i, "entry_date", e.target.value)} />
                      </td>
                      <td>
                        <input className={`${INPUT} w-20`} value={r.stop} onChange={(e) => upd(i, "stop", e.target.value)} />
                      </td>
                      <td className="px-2 text-[10px] text-amber">{r.warnings.join("; ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {(preview.skipped ?? []).length > 0 && (
              <div className="text-[10px] text-faint">
                skipped:{" "}
                {(preview.skipped ?? []).map((s) => `line ${s.line} ${s.symbol || "(blank)"} — ${s.reason}`).join(" · ")}
              </div>
            )}
            <div className="flex items-center gap-2">
              <span className="label-micro text-faint">import into</span>
              {(["real", "paper"] as const).map((k) => (
                <button
                  key={k}
                  type="button"
                  onClick={() => setKind(k)}
                  className={`border px-2 py-0.5 text-[11px] uppercase tracking-widest ${
                    kind === k ? "border-data/60 bg-data/10 text-ink" : "border-hairline text-dim"
                  }`}
                >
                  {k}
                </button>
              ))}
              <button type="button" className={`${BTN_PRIMARY} ml-auto`} onClick={commit} disabled={busy || ready.length === 0 || !!result}>
                {busy ? "importing…" : `commit ${ready.length} row(s)`}
              </button>
            </div>
          </>
        )}

        {result && (
          <div className="border border-hairline bg-panel-2 px-2 py-1.5 text-[11px]">
            <span className="text-bull">{result.created} created</span>
            {result.errors.length > 0 && (
              <ul className="mt-1 text-bear">
                {result.errors.map((e, i) => (
                  <li key={i}>
                    {e.ticker}: {e.error}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
        {err && <div className="text-[11px] text-bear">{err}</div>}
      </div>
    </Modal>
  );
}
