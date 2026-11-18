/* Market regime strip for the app header: label + VIX + breadth + best/worst
   sector. Context, not a forecast. Fixed width so the header never shifts. */
import { useEffect, useRef, useState } from "react";
import { api } from "../lib/api";
import { pctFrac, price } from "../lib/desk";
import type { Regime, RegimeLabel } from "../types/brief";
import { Chip } from "./ui";

const POLL_MS = 30 * 60 * 1000;

export function regimeTone(l?: RegimeLabel | null): "bull" | "amber" | "bear" | "neutral" {
  return l === "risk-on" ? "bull" : l === "risk-off" ? "bear" : l === "neutral" ? "amber" : "neutral";
}

const signed = (v: number | null | undefined) =>
  typeof v === "number" && Number.isFinite(v) ? `${v > 0 ? "+" : ""}${(v * 100).toFixed(1)}%` : "—";

export function RegimeDetail({ r }: { r: Regime }) {
  if (!r.ok) return <div className="text-[11px] text-bear">regime unavailable: {r.error}</div>;
  return (
    <div className="space-y-3 text-[12px]">
      <div className="flex items-center gap-2">
        <Chip tone={regimeTone(r.label)}>{r.label}</Chip>
        <span className="text-dim">
          since {r.since ?? "—"} · bar {r.bar_date}
        </span>
      </div>
      <ul className="list-disc space-y-0.5 pl-4 text-dim">
        {(r.reasons ?? []).map((x) => (
          <li key={x}>{x}</li>
        ))}
      </ul>
      <table className="w-full text-[11px] tabular-nums">
        <thead>
          <tr className="label-micro text-faint">
            <th className="py-1 text-left font-normal">index</th>
            <th className="text-right font-normal">close</th>
            <th className="text-right font-normal">sma50</th>
            <th className="text-right font-normal">sma200</th>
            <th className="text-right font-normal">20d</th>
          </tr>
        </thead>
        <tbody>
          {(["spy", "qqq"] as const).map((k) => {
            const t = r[k];
            if (!t) return null;
            return (
              <tr key={k} className="border-t border-hairline/60">
                <td className="py-1 uppercase text-dim">{k}</td>
                <td className="text-right text-ink">{price(t.close)}</td>
                <td className={`text-right ${t.close >= t.sma50 ? "text-bull" : "text-bear"}`}>{price(t.sma50)}</td>
                <td className={`text-right ${t.close >= t.sma200 ? "text-bull" : "text-bear"}`}>{price(t.sma200)}</td>
                <td className="text-right">{signed(t.ret_20d)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <table className="w-full text-[11px] tabular-nums">
        <thead>
          <tr className="label-micro text-faint">
            <th className="py-1 text-left font-normal">#</th>
            <th className="text-left font-normal">sector etf</th>
            <th className="text-right font-normal">rs 20d</th>
            <th className="text-right font-normal">rs 60d</th>
            <th className="text-right font-normal">20d</th>
            <th className="text-right font-normal">&gt; sma50</th>
          </tr>
        </thead>
        <tbody>
          {(r.sectors ?? []).map((s) => (
            <tr key={s.etf} className="border-t border-hairline/60">
              <td className="py-0.5 text-faint">{s.rank}</td>
              <td className="text-ink">{s.etf}</td>
              <td className={`text-right ${s.rs_20d >= 0 ? "text-bull" : "text-bear"}`}>{signed(s.rs_20d)}</td>
              <td className={`text-right ${s.rs_60d >= 0 ? "text-bull" : "text-bear"}`}>{signed(s.rs_60d)}</td>
              <td className="text-right text-dim">{signed(s.ret_20d)}</td>
              <td className="text-right">{s.above_sma50 ? "yes" : <span className="text-faint">no</span>}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="text-[10px] text-faint">{r.note}</div>
    </div>
  );
}

export default function RegimeStrip() {
  const [r, setR] = useState<Regime | null>(null);
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let alive = true;
    const pull = () => api.regime().then((x) => alive && setR(x)).catch(() => {});
    pull();
    const h = window.setInterval(pull, POLL_MS);
    return () => {
      alive = false;
      window.clearInterval(h);
    };
  }, []);

  useEffect(() => {
    if (!open) return;
    const onDoc = (e: MouseEvent) => {
      if (box.current && !box.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", onDoc);
    window.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDoc);
      window.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const top = r?.sectors?.[0];
  const bottom = r?.sectors?.[r.sectors.length - 1];

  return (
    <div ref={box} className="relative">
      <button
        type="button"
        onClick={() => r && setOpen((v) => !v)}
        className="flex min-w-[360px] items-center gap-2 border border-hairline bg-panel-2 px-2 py-0.5 text-[10px] tracking-widest text-dim uppercase tabular-nums hover:border-data/60"
        title="market regime — context, not a forecast"
      >
        {!r ? (
          <span className="text-faint">market regime …</span>
        ) : !r.ok ? (
          <span className="text-faint">regime unavailable</span>
        ) : (
          <>
            <Chip tone={regimeTone(r.label)}>{r.label}</Chip>
            <span>
              vix {r.vix?.level != null ? r.vix.level.toFixed(1) : "—"} ({pctFrac(r.vix?.pct_1y, 0)})
            </span>
            <span>
              breadth {r.breadth?.above_sma50}/{r.breadth?.of}
            </span>
            {top && <span className="text-bull">↑{top.etf}</span>}
            {bottom && <span className="text-bear">↓{bottom.etf}</span>}
          </>
        )}
      </button>
      {open && r && (
        <div className="absolute top-full left-0 z-50 mt-1 w-[520px] border border-hairline bg-panel p-3 shadow-xl">
          <div className="label-micro mb-2 text-faint">market regime · context, not a forecast</div>
          <RegimeDetail r={r} />
        </div>
      )}
    </div>
  );
}
