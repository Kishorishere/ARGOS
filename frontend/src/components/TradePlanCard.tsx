/* Trade plan card — entry zone, stop, target and size in shares for THIS
   account (zero LLM). Risk management, not a forecast: the card says so.
   When the ticker is already held, it shows the open position's levels
   instead and links to Positions. Levels are reported up to the Ticker page
   so the chart can draw them. */
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { api, errorText } from "../lib/api";
import type { ChartLevel, TradePlan } from "../types/plan";
import type { MarkedPosition } from "../types/positions";
import { Chip, Panel } from "./ui";
import PositionForm, { type PositionFormInitial } from "./PositionForm";
import { BTN, BTN_PRIMARY, INPUT, parseNum, pctFrac, price, rFmt, tone, usd, usdSigned } from "../lib/desk";

const SEV_CLASS = {
  high: "border-bear/50 bg-bear/10 text-bear",
  medium: "border-amber/50 bg-amber/10 text-amber",
  low: "border-hairline bg-panel-2 text-dim",
} as const;

export default function TradePlanCard({
  ticker,
  onLevels,
}: {
  ticker: string;
  onLevels?: (levels: ChartLevel[]) => void;
}) {
  const [plan, setPlan] = useState<TradePlan | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [held, setHeld] = useState<MarkedPosition[]>([]);
  const [entry, setEntry] = useState("");
  const [stop, setStop] = useState("");
  const [target, setTarget] = useState("");
  const [form, setForm] = useState<PositionFormInitial | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  const onLevelsRef = useRef(onLevels);
  onLevelsRef.current = onLevels;

  // Reset overrides on ticker change
  useEffect(() => {
    setEntry("");
    setStop("");
    setTarget("");
    setSaved(null);
    setPlan(null);
  }, [ticker]);

  // Held positions for this ticker
  useEffect(() => {
    let alive = true;
    api
      .positions()
      .then((r) => alive && setHeld(r.positions.filter((p) => p.ticker === ticker)))
      .catch(() => alive && setHeld([]));
    return () => {
      alive = false;
    };
  }, [ticker, reload]);

  // Plan (debounced on override edits)
  useEffect(() => {
    let alive = true;
    const e = parseNum(entry);
    const s = parseNum(stop);
    const t = parseNum(target);
    const timer = window.setTimeout(() => {
      setLoading(true);
      api
        .plan(ticker, { entry: e, stop: s, target: t })
        .then((p) => {
          if (!alive) return;
          setPlan(p);
          setErr(null);
        })
        .catch((x) => alive && setErr(errorText(x)))
        .finally(() => alive && setLoading(false));
    }, entry || stop || target ? 450 : 0);
    return () => {
      alive = false;
      window.clearTimeout(timer);
    };
  }, [ticker, entry, stop, target, reload]);

  // Report chart levels
  useEffect(() => {
    const cb = onLevelsRef.current;
    if (!cb) return;
    const levels: ChartLevel[] = [];
    const real = held.filter((h) => h.kind === "real");
    const show = real.length ? real : held;
    if (show.length) {
      for (const h of show) {
        levels.push({ entry: h.entry_price, stop: h.stop, target: h.target ?? undefined, label: `${h.kind} ${h.qty}` });
      }
    } else if (plan) {
      levels.push({ entry: plan.entry, stop: plan.stop, target: plan.target, zone: plan.entry_zone, label: "plan" });
    }
    cb(levels);
  }, [plan, held]);

  const realHeld = held.filter((h) => h.kind === "real");

  function openForm(kind: "paper" | "real") {
    if (!plan) return;
    setForm({
      ticker,
      kind,
      qty: plan.shares || undefined,
      entry_price: plan.entry,
      stop: plan.stop,
      target: plan.target,
      source: "plan",
      plan_id: plan.plan_id,
      notes: kind === "paper" ? "paper trade from plan" : "",
    });
  }

  const heatAfter = plan?.account.heat_after_pct ?? null;
  const heatCap = plan?.account.heat_cap_pct ?? 0.06;

  return (
    <Panel
      title={`${ticker} · trade plan`}
      right={
        <div className="flex items-center gap-2">
          <Chip tone="neutral">no LLM · 0 tokens</Chip>
          {plan && <Chip tone="data">bar {plan.bar_date}</Chip>}
        </div>
      }
    >
      <div className="min-h-[214px] px-3 py-3">
        {err && !plan && <div className="text-[11px] text-bear">{err}</div>}
        {!plan && !err && <div className="h-[190px] animate-pulse bg-panel-2/60" aria-label="loading plan" />}

        {realHeld.length > 0 && (
          <div className="mb-3 border border-data/40 bg-data/5 px-2 py-1.5 text-[12px] text-ink">
            <span className="label-micro mr-2 text-data">held</span>
            {realHeld.map((h) => (
              <span key={h.id} className="mr-4 tabular-nums">
                {h.qty} @ {price(h.entry_price)} · stop {price(h.stop)} · target {price(h.target)} ·{" "}
                <span className={tone(h.unrealized_r)}>{rFmt(h.unrealized_r)}</span>
              </span>
            ))}
            <Link to="/positions" className="ml-1 text-data hover:underline">
              manage in positions →
            </Link>
          </div>
        )}

        {plan && (
          <div className={`grid grid-cols-1 gap-4 lg:grid-cols-[1.1fr_1fr_1.2fr] ${loading ? "opacity-60" : ""}`}>
            {/* Levels */}
            <div className="space-y-1.5 text-[12px] tabular-nums">
              <Row k="entry zone" v={`${price(plan.entry_zone[0])} – ${price(plan.entry_zone[1])}`} />
              <Row k="entry" v={<><span className="text-data">{price(plan.entry)}</span> <span className="text-faint">last close</span></>} />
              <Row k="stop" v={<><span className="text-bear">{price(plan.stop)}</span> <span className="text-faint">{plan.stop_source} · −{pctFrac(plan.stop_pct)}</span></>} />
              <Row k="target" v={<><span className="text-bull">{price(plan.target)}</span> <span className="text-faint">{plan.target_source} · +{pctFrac(plan.target_pct)}</span></>} />
              <Row k="1R / share" v={price(plan.risk_per_share)} />
              <Row k="support / overhead" v={`${price(plan.support)} / ${price(plan.resistance)}${plan.r_to_resistance != null ? ` (${plan.r_to_resistance.toFixed(1)}R)` : ""}`} />
            </div>

            {/* Size */}
            <div className="space-y-1.5 text-[12px] tabular-nums">
              <div className="flex items-baseline gap-2">
                <span className="text-[22px] font-medium text-ink">{plan.shares}</span>
                <span className="label-micro text-faint">shares</span>
                {plan.sizing.binding !== "risk" && <Chip tone="amber">capped by {plan.sizing.binding.replace("_", " ")}</Chip>}
              </div>
              <Row k="$ risk at stop" v={`${usd(plan.risk_dollars)} of ${usd(plan.account.equity * plan.account.risk_pct)} allowed`} />
              <Row k="notional" v={`${usd(plan.notional)} · cash ${usd(plan.account.cash)}`} />
              <Row k="reward : risk" v={`${plan.r_multiple_target.toFixed(1)} : 1 → ${usdSigned(plan.shares * (plan.target - plan.entry))}`} />
              <div>
                <div className="flex justify-between text-[10px] text-faint">
                  <span className="label-micro">heat after entry</span>
                  <span className={heatAfter != null && heatAfter > heatCap ? "text-bear" : "text-dim"}>
                    {pctFrac(heatAfter)} / {pctFrac(heatCap, 0)}
                  </span>
                </div>
                <div className="mt-1 h-1.5 bg-panel-2">
                  <div
                    className={`h-full ${heatAfter != null && heatAfter > heatCap ? "bg-bear" : "bg-data"}`}
                    style={{ width: `${Math.min(1, (heatAfter ?? 0) / heatCap) * 100}%` }}
                  />
                </div>
              </div>
              <Row
                k="earnings"
                v={
                  plan.earnings ? (
                    <span className={plan.earnings.inside_hold ? "text-bear" : "text-dim"}>
                      {plan.earnings.date} · {plan.earnings.sessions_away} sessions
                      {plan.earnings.inside_hold ? " · inside hold" : ""}
                    </span>
                  ) : (
                    <span className="text-faint">none found before {plan.hold_end}</span>
                  )
                }
              />
            </div>

            {/* Warnings + overrides + actions */}
            <div className="space-y-2">
              {plan.warnings.length === 0 ? (
                <div className="border border-hairline bg-panel-2 px-2 py-1.5 text-[11px] text-dim">no warnings</div>
              ) : (
                <ul className="space-y-1">
                  {plan.warnings.map((w) => (
                    <li key={w.code} className={`border px-2 py-1 text-[11px] ${SEV_CLASS[w.severity]}`}>
                      {w.message}
                    </li>
                  ))}
                </ul>
              )}
              <div className="flex flex-wrap items-end gap-2">
                <OverrideInput label="entry" value={entry} onChange={setEntry} placeholder={price(plan.entry)} />
                <OverrideInput label="stop" value={stop} onChange={setStop} placeholder={price(plan.stop)} />
                <OverrideInput label="target" value={target} onChange={setTarget} placeholder={price(plan.target)} />
                {(entry || stop || target) && (
                  <button type="button" className={BTN} onClick={() => { setEntry(""); setStop(""); setTarget(""); }}>
                    reset
                  </button>
                )}
              </div>
              {err && <div className="text-[11px] text-bear">{err}</div>}
              <div className="flex flex-wrap items-center gap-2">
                <button type="button" className={BTN} onClick={() => openForm("paper")} disabled={!plan.shares}>
                  add as paper position
                </button>
                <button type="button" className={BTN_PRIMARY} onClick={() => openForm("real")} disabled={!plan.shares}>
                  i bought it
                </button>
                {saved && (
                  <Link to="/positions" className="text-[11px] text-bull hover:underline">
                    {saved} →
                  </Link>
                )}
              </div>
            </div>
          </div>
        )}
        {plan && <div className="mt-3 text-[10px] text-faint">{plan.edge_note}</div>}
      </div>

      {form && (
        <PositionForm
          initial={form}
          title={form.kind === "paper" ? `paper trade · ${ticker}` : `record purchase · ${ticker}`}
          onClose={() => setForm(null)}
          onSaved={(p) => {
            setForm(null);
            setSaved(`${p.kind} position added`);
            setReload((n) => n + 1);
          }}
        />
      )}
    </Panel>
  );
}

function Row({ k, v }: { k: string; v: ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-3 border-b border-hairline/60 pb-1 last:border-0">
      <span className="label-micro shrink-0">{k}</span>
      <span className="truncate text-right text-ink">{v}</span>
    </div>
  );
}

function OverrideInput({
  label,
  value,
  onChange,
  placeholder,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  placeholder: string;
}) {
  return (
    <label className="block">
      <span className="label-micro block text-faint">{label}</span>
      <input
        className={`${INPUT} w-[84px]`}
        inputMode="decimal"
        value={value}
        placeholder={placeholder}
        onChange={(e) => onChange(e.target.value)}
      />
    </label>
  );
}
