/* Header bell + right-side drawer with stored alerts (logs/alerts.jsonl).
   Polls the unacked count every 2 minutes. */
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api, errorText } from "../lib/api";
import { BTN } from "../lib/desk";
import type { StoredAlert } from "../types/brief";
import { Chip, Empty } from "./ui";

const POLL_MS = 120_000;

export function sevTone(s: string): "bear" | "amber" | "neutral" {
  return s === "high" ? "bear" : s === "medium" ? "amber" : "neutral";
}

export function tickerHref(t: string): string | null {
  return /^[A-Z][A-Z0-9.\-]{0,9}$/.test(t) && !["BOOK", "MARKET"].includes(t) ? `/t/${t}` : null;
}

function Drawer({ onClose, onChanged }: { onClose: () => void; onChanged: () => void }) {
  const [rows, setRows] = useState<StoredAlert[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [onlyUnacked, setOnlyUnacked] = useState(false);

  const load = useCallback(() => {
    api
      .alerts({ limit: 300 })
      .then((r) => setRows(r.alerts))
      .catch((e) => setErr(errorText(e)));
  }, []);

  useEffect(() => {
    load();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [load, onClose]);

  const groups = useMemo(() => {
    const g: [string, StoredAlert[]][] = [];
    for (const a of (rows ?? []).filter((x) => !onlyUnacked || !x.ack_at)) {
      const last = g[g.length - 1];
      if (last && last[0] === a.session_date) last[1].push(a);
      else g.push([a.session_date, [a]]);
    }
    return g;
  }, [rows, onlyUnacked]);

  async function ack(id: string) {
    try {
      await api.ackAlert(id);
      setRows((rs) => (rs ?? []).map((r) => (r.id === id ? { ...r, ack_at: new Date().toISOString() } : r)));
      onChanged();
    } catch (e) {
      setErr(errorText(e));
    }
  }

  async function ackAll() {
    try {
      await api.ackAllAlerts();
      load();
      onChanged();
    } catch (e) {
      setErr(errorText(e));
    }
  }

  return (
    <div className="fixed inset-0 z-40">
      <div className="absolute inset-0 bg-ink/30 backdrop-blur-[1px]" onClick={onClose} role="button" aria-label="close alerts" />
      <aside className="absolute top-0 right-0 flex h-full w-full max-w-[560px] flex-col border-l border-hairline bg-panel shadow-2xl">
        <header className="flex items-center gap-3 border-b border-hairline px-4 py-2">
          <span className="label-micro text-ink">alerts</span>
          <label className="flex items-center gap-1 text-[11px] text-dim">
            <input type="checkbox" checked={onlyUnacked} onChange={(e) => setOnlyUnacked(e.target.checked)} />
            unacked only
          </label>
          <button type="button" className={`${BTN} ml-auto`} onClick={ackAll}>
            ack all
          </button>
          <button type="button" className={BTN} onClick={onClose}>
            close
          </button>
        </header>
        <div className="min-h-0 flex-1 space-y-4 overflow-y-auto p-3">
          {err && <div className="text-[11px] text-bear">{err}</div>}
          {!rows && !err && <Empty>loading alerts…</Empty>}
          {rows && groups.length === 0 && (
            <Empty>No stored alerts yet. Alerts are stored when the scheduled brief runs (not by previews).</Empty>
          )}
          {groups.map(([day, list]) => (
            <section key={day}>
              <div className="label-micro mb-1 text-faint">session {day}</div>
              <ul className="space-y-1">
                {list.map((a) => {
                  const href = tickerHref(a.ticker);
                  return (
                    <li
                      key={a.id}
                      className={`border border-hairline px-2 py-1.5 text-[12px] ${a.ack_at ? "opacity-55" : "bg-panel-2/50"}`}
                    >
                      <div className="flex items-center gap-2">
                        <Chip tone={sevTone(a.severity)}>{a.severity}</Chip>
                        {href ? (
                          <Link to={href} onClick={onClose} className="font-bold text-data hover:underline">
                            {a.ticker}
                          </Link>
                        ) : (
                          <span className="font-bold text-ink">{a.ticker}</span>
                        )}
                        <span className="text-[10px] tracking-widest text-faint uppercase">{a.rule.replace(/_/g, " ")}</span>
                        {!a.ack_at && (
                          <button type="button" className="ml-auto text-[10px] tracking-widest text-dim uppercase hover:text-ink" onClick={() => ack(a.id)}>
                            ack
                          </button>
                        )}
                      </div>
                      <div className="mt-0.5 text-dim">{a.message}</div>
                      {Object.keys(a.channels ?? {}).length > 0 && (
                        <div className="mt-0.5 text-[10px] text-faint">
                          {Object.entries(a.channels).map(([c, s]) => `${c}: ${s}`).join(" · ")}
                        </div>
                      )}
                    </li>
                  );
                })}
              </ul>
            </section>
          ))}
        </div>
      </aside>
    </div>
  );
}

export default function AlertsInbox() {
  const [n, setN] = useState<number | null>(null);
  const [open, setOpen] = useState(false);

  const pull = useCallback(() => {
    api
      .alerts({ unacked: true, limit: 1000 })
      .then((r) => setN(r.n_unacked))
      .catch(() => {});
  }, []);

  useEffect(() => {
    let alive = true;
    const tick = () => alive && pull();
    tick();
    const h = window.setInterval(tick, POLL_MS);
    return () => {
      alive = false;
      window.clearInterval(h);
    };
  }, [pull]);

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className={`min-w-[72px] border px-2 py-0.5 text-[10px] tracking-widest uppercase tabular-nums ${
          n ? "border-bear/50 bg-bear/10 text-bear" : "border-hairline bg-panel-2 text-dim"
        } hover:border-data/60`}
        title="stored alerts"
        aria-label="open alerts"
      >
        🔔 {n ?? "…"}
      </button>
      {open && <Drawer onClose={() => setOpen(false)} onChanged={pull} />}
    </>
  );
}
