/* Add-position modal — used by the Positions page ("Add position") and by
   the Trade Plan card ("Add as paper position" / "I bought it"), which
   prefills ticker/qty/entry/stop/target with source:"plan". */
import { useEffect, useMemo, useState } from "react";
import { api, errorText } from "../lib/api";
import type { Kind, Position, PositionIn, Settings } from "../types/positions";
import Modal, { Field } from "./Modal";
import { BTN, BTN_PRIMARY, INPUT, parseNum, price, todayIso, usd } from "../lib/desk";

export interface PositionFormInitial {
  ticker?: string;
  kind?: Kind;
  qty?: number;
  entry_price?: number;
  entry_date?: string;
  stop?: number;
  target?: number;
  notes?: string;
  source?: PositionIn["source"];
  plan_id?: string | null;
}

const s = (v: number | undefined) => (v == null ? "" : String(v));

export default function PositionForm({
  initial = {},
  title,
  onClose,
  onSaved,
}: {
  initial?: PositionFormInitial;
  title?: string;
  onClose: () => void;
  onSaved: (p: Position) => void;
}) {
  const [settings, setSettings] = useState<Settings | null>(null);
  const [ticker, setTicker] = useState(initial.ticker ?? "");
  const [kind, setKind] = useState<Kind>(initial.kind ?? "real");
  const [qty, setQty] = useState(s(initial.qty));
  const [entry, setEntry] = useState(s(initial.entry_price));
  const [date, setDate] = useState(initial.entry_date ?? todayIso());
  const [stop, setStop] = useState(s(initial.stop));
  const [target, setTarget] = useState(s(initial.target));
  const [trail, setTrail] = useState("");
  const [timeStop, setTimeStop] = useState("");
  const [notes, setNotes] = useState(initial.notes ?? "");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    api.settings().then((r) => setSettings(r.settings)).catch(() => {});
  }, []);

  const q = parseNum(qty);
  const e = parseNum(entry);
  const st = parseNum(stop);
  const tg = parseNum(target);
  const preview = useMemo(() => {
    if (!e) return null;
    const accountRisk = settings ? settings.equity * settings.risk_pct : null;
    if (st == null) return { r: null, risk: null, accountRisk };
    const r = e - st;
    return { r, risk: q && r > 0 ? q * r : null, accountRisk };
  }, [e, st, q, settings]);

  const invalid =
    !ticker.trim() || !q || q <= 0 || !e || e <= 0 || !date ||
    (st != null && st >= e) || (tg != null && e != null && tg <= e);

  async function submit() {
    if (invalid || !q || !e) return;
    setBusy(true);
    setErr(null);
    try {
      const body: PositionIn = {
        ticker: ticker.trim().toUpperCase(),
        kind,
        qty: q,
        entry_price: e,
        entry_date: date,
        stop: st ?? null,
        target: tg ?? null,
        trail_atr_mult: parseNum(trail) ?? null,
        time_stop_bars: parseNum(timeStop) ?? null,
        notes,
        source: initial.source ?? "manual",
        plan_id: initial.plan_id ?? null,
      };
      const r = await api.createPosition(body);
      onSaved(r.position);
    } catch (x) {
      setErr(errorText(x));
    } finally {
      setBusy(false);
    }
  }

  const overRisk = preview?.risk != null && preview.accountRisk != null && preview.risk > preview.accountRisk * 1.0001;

  return (
    <Modal title={title ?? "add position"} onClose={onClose}>
      <div className="grid grid-cols-2 gap-3">
        <Field label="ticker">
          <input className={`${INPUT} w-full uppercase`} value={ticker} onChange={(x) => setTicker(x.target.value)} placeholder="NVDA" />
        </Field>
        <Field label="book">
          <div className="flex gap-1">
            {(["real", "paper"] as const).map((k) => (
              <button
                key={k}
                type="button"
                onClick={() => setKind(k)}
                className={`border px-2 py-0.5 text-[11px] tracking-widest uppercase ${
                  kind === k ? "border-data/60 bg-data/10 text-ink" : "border-hairline text-dim hover:text-ink"
                }`}
              >
                {k}
              </button>
            ))}
          </div>
        </Field>
        <Field label="quantity (shares)">
          <input className={`${INPUT} w-full`} inputMode="decimal" value={qty} onChange={(x) => setQty(x.target.value)} />
        </Field>
        <Field label="entry price">
          <input className={`${INPUT} w-full`} inputMode="decimal" value={entry} onChange={(x) => setEntry(x.target.value)} />
        </Field>
        <Field label="entry date">
          <input className={`${INPUT} w-full`} type="date" value={date} onChange={(x) => setDate(x.target.value)} />
        </Field>
        <Field label="stop" hint={settings ? `blank → entry − ${settings.stop_atr_mult}×ATR` : undefined}>
          <input className={`${INPUT} w-full`} inputMode="decimal" value={stop} onChange={(x) => setStop(x.target.value)} />
        </Field>
        <Field label="target" hint={settings ? `blank → entry + ${settings.target_r}R` : undefined}>
          <input className={`${INPUT} w-full`} inputMode="decimal" value={target} onChange={(x) => setTarget(x.target.value)} />
        </Field>
        <Field label="trail × ATR" hint={settings ? `blank → ${settings.trail_atr_mult ?? "none"}; 0 = no trail` : undefined}>
          <input className={`${INPUT} w-full`} inputMode="decimal" value={trail} onChange={(x) => setTrail(x.target.value)} />
        </Field>
        <Field label="time stop (sessions)" hint={settings ? `blank → ${settings.time_stop_bars}` : undefined}>
          <input className={`${INPUT} w-full`} inputMode="numeric" value={timeStop} onChange={(x) => setTimeStop(x.target.value)} />
        </Field>
        <Field label="notes">
          <input className={`${INPUT} w-full`} value={notes} onChange={(x) => setNotes(x.target.value)} />
        </Field>
      </div>

      <div className="mt-3 min-h-[38px] border border-hairline bg-panel-2 px-2 py-1.5 text-[11px] text-dim tabular-nums">
        {!preview ? (
          <span className="text-faint">enter an entry price to preview risk</span>
        ) : preview.r == null ? (
          <span>
            1R from the default ATR stop (computed on save) · account risk per trade {usd(preview.accountRisk)}
          </span>
        ) : preview.r <= 0 ? (
          <span className="text-bear">stop must be below entry</span>
        ) : (
          <span>
            1R = {price(preview.r)} / share · $ risk {usd(preview.risk)}{" "}
            <span className={overRisk ? "text-amber" : "text-faint"}>
              vs account risk per trade {usd(preview.accountRisk)}
              {overRisk ? " — above your per-trade risk" : ""}
            </span>
          </span>
        )}
      </div>
      {tg != null && e != null && tg <= e && <div className="mt-1 text-[11px] text-bear">target must be above entry</div>}

      {err && <div className="mt-2 text-[11px] text-bear">{err}</div>}
      <div className="mt-3 flex items-center gap-2">
        <button type="button" className={BTN_PRIMARY} disabled={invalid || busy} onClick={submit}>
          {busy ? "saving…" : `add ${kind} position`}
        </button>
        <button type="button" className={BTN} onClick={onClose}>
          cancel
        </button>
        {initial.source === "plan" && <span className="ml-auto text-[10px] text-faint">prefilled from trade plan</span>}
      </div>
    </Modal>
  );
}
