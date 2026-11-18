/* Settings — account size, risk rules, stop/target/trail defaults, alert
   channels. Percentages are edited as % and sent as decimals. Secrets
   (Telegram bot token, SMTP password) never pass through the UI: they live
   only in the server's .env. */
import { useEffect, useMemo, useState } from "react";
import { api, errorText } from "../lib/api";
import type { Settings as S, SettingsResponse } from "../types/positions";
import { Chip, Panel } from "../components/ui";
import { Field } from "../components/Modal";
import { BTN, BTN_PRIMARY, INPUT, parseNum } from "../lib/desk";
import DryRunPreview from "../components/DryRunPreview";

type Draft = Record<string, string>;

/* Sends ONE short test message through a channel configured in .env. */
function TestButton({ channel, configured }: { channel: "telegram" | "email"; configured: boolean }) {
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  async function send() {
    setBusy(true);
    setMsg(null);
    try {
      const r = await api.testChannel(channel);
      setMsg({ ok: r.status === "sent", text: r.status });
    } catch (e) {
      setMsg({ ok: false, text: errorText(e) });
    } finally {
      setBusy(false);
    }
  }
  return (
    <span className="flex items-center gap-2">
      <button
        type="button"
        className={`${BTN} min-w-[150px]`}
        onClick={send}
        disabled={!configured || busy}
        title={configured ? `send a test ${channel} message` : `${channel} is not configured in .env`}
      >
        {busy ? "sending…" : `send test ${channel}`}
      </button>
      {msg && <span className={`text-[11px] ${msg.ok ? "text-bull" : "text-bear"}`}>{msg.text}</span>}
    </span>
  );
}

const PCT_FIELDS = ["risk_pct", "max_open_risk_pct", "max_sector_pct"] as const;
const NUM_FIELDS = ["equity", "stop_atr_mult", "target_r", "trail_atr_mult", "time_stop_bars", "near_stop_r"] as const;

function toDraft(s: S): Draft {
  const d: Draft = {};
  for (const k of PCT_FIELDS) d[k] = String(+(s[k] * 100).toFixed(4));
  for (const k of NUM_FIELDS) d[k] = s[k] == null ? "" : String(s[k]);
  d.equity_asof = s.equity_asof ?? "";
  d.brief_times_et = s.brief_times_et.join(", ");
  return d;
}

/** "16:30" ET on today's date → the viewer's local wall-clock time. */
function etToLocal(hhmm: string): string | null {
  const m = /^(\d{1,2}):(\d{2})$/.exec(hhmm.trim());
  if (!m) return null;
  const now = new Date();
  // Find the UTC instant whose New York wall clock reads hh:mm today.
  const ymd = new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York", year: "numeric", month: "2-digit", day: "2-digit" }).format(now);
  const guess = new Date(`${ymd}T${m[1].padStart(2, "0")}:${m[2]}:00Z`);
  const nyParts = new Intl.DateTimeFormat("en-US", {
    timeZone: "America/New_York", hour12: false, hour: "2-digit", minute: "2-digit",
  }).formatToParts(guess);
  const nyH = Number(nyParts.find((p) => p.type === "hour")?.value ?? 0) % 24;
  const nyM = Number(nyParts.find((p) => p.type === "minute")?.value ?? 0);
  let diffMin = (Number(m[1]) * 60 + Number(m[2])) - (nyH * 60 + nyM);
  if (diffMin > 720) diffMin -= 1440;
  if (diffMin < -720) diffMin += 1440;
  const instant = new Date(guess.getTime() + diffMin * 60_000);
  return new Intl.DateTimeFormat(undefined, { weekday: "short", hour: "2-digit", minute: "2-digit", timeZoneName: "short" }).format(instant);
}

export default function Settings() {
  const [resp, setResp] = useState<SettingsResponse | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [channels, setChannels] = useState<S["alert_channels"] | null>(null);
  const [watchAlerts, setWatchAlerts] = useState(true);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    api
      .settings()
      .then((r) => {
        setResp(r);
        setDraft(toDraft(r.settings));
        setChannels(r.settings.alert_channels);
        setWatchAlerts(r.settings.watchlist_alerts);
      })
      .catch((e) => setErr(errorText(e)));
  }, []);

  const set = (k: string, v: string) => {
    setSaved(false);
    setDraft((d) => (d ? { ...d, [k]: v } : d));
  };

  const times = useMemo(
    () => (draft?.brief_times_et ?? "").split(",").map((t) => t.trim()).filter(Boolean),
    [draft?.brief_times_et],
  );

  async function save() {
    if (!resp || !draft || !channels) return;
    const n = (k: string) => parseNum(draft[k]);
    const body: S = {
      ...resp.settings,
      equity: n("equity") ?? NaN,
      equity_asof: draft.equity_asof || null,
      risk_pct: (n("risk_pct") ?? NaN) / 100,
      max_open_risk_pct: (n("max_open_risk_pct") ?? NaN) / 100,
      max_sector_pct: (n("max_sector_pct") ?? NaN) / 100,
      stop_atr_mult: n("stop_atr_mult") ?? NaN,
      target_r: n("target_r") ?? NaN,
      trail_atr_mult: draft.trail_atr_mult.trim() === "" ? null : n("trail_atr_mult") ?? NaN,
      time_stop_bars: Math.round(n("time_stop_bars") ?? NaN),
      near_stop_r: n("near_stop_r") ?? NaN,
      alert_channels: channels,
      brief_times_et: times,
      watchlist_alerts: watchAlerts,
    };
    const bad = Object.entries(body).find(([, v]) => typeof v === "number" && !Number.isFinite(v));
    if (bad) {
      setErr(`${bad[0]}: enter a number`);
      return;
    }
    setBusy(true);
    setErr(null);
    try {
      const r = await api.saveSettings(body);
      setResp(r);
      setDraft(toDraft(r.settings));
      setSaved(true);
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  if (!draft || !resp || !channels) {
    return (
      <div className="space-y-4 p-4">
        {err ? <div className="text-[12px] text-bear">{err}</div> : <div className="panel h-[420px] animate-pulse bg-panel-2/60" />}
      </div>
    );
  }

  const cfg = resp.channels_configured;
  const perTrade = (parseNum(draft.equity) ?? 0) * ((parseNum(draft.risk_pct) ?? 0) / 100);

  return (
    <div className="mx-auto max-w-4xl space-y-4 p-4">
      <Panel title="account & risk">
        <div className="grid grid-cols-2 gap-4 px-4 py-3 md:grid-cols-3">
          <Field label="account equity ($)" hint="sizing base; realized P&L since 'as of' is added">
            <input className={`${INPUT} w-full`} value={draft.equity} onChange={(e) => set("equity", e.target.value)} />
          </Field>
          <Field label="equity as of" hint="blank = count all realized P&L">
            <input className={`${INPUT} w-full`} type="date" value={draft.equity_asof} onChange={(e) => set("equity_asof", e.target.value)} />
          </Field>
          <Field label="risk per trade (%)" hint={`= $${perTrade.toFixed(0)} lost if a stop is hit`}>
            <input className={`${INPUT} w-full`} value={draft.risk_pct} onChange={(e) => set("risk_pct", e.target.value)} />
          </Field>
          <Field label="max open heat (%)" hint="sum of risk to stops across open trades">
            <input className={`${INPUT} w-full`} value={draft.max_open_risk_pct} onChange={(e) => set("max_open_risk_pct", e.target.value)} />
          </Field>
          <Field label="max per sector (%)" hint="notional per sector vs equity">
            <input className={`${INPUT} w-full`} value={draft.max_sector_pct} onChange={(e) => set("max_sector_pct", e.target.value)} />
          </Field>
        </div>
      </Panel>

      <Panel title="trade plan defaults">
        <div className="grid grid-cols-2 gap-4 px-4 py-3 md:grid-cols-3">
          <Field label="stop (× ATR14)">
            <input className={`${INPUT} w-full`} value={draft.stop_atr_mult} onChange={(e) => set("stop_atr_mult", e.target.value)} />
          </Field>
          <Field label="target (R multiple)">
            <input className={`${INPUT} w-full`} value={draft.target_r} onChange={(e) => set("target_r", e.target.value)} />
          </Field>
          <Field label="trailing stop (× ATR)" hint="blank = no trail; activates after +1 ATR">
            <input className={`${INPUT} w-full`} value={draft.trail_atr_mult} onChange={(e) => set("trail_atr_mult", e.target.value)} />
          </Field>
          <Field label="time stop (sessions)">
            <input className={`${INPUT} w-full`} value={draft.time_stop_bars} onChange={(e) => set("time_stop_bars", e.target.value)} />
          </Field>
          <Field label="'near stop' alert (R)" hint="flag when within this many R of the stop">
            <input className={`${INPUT} w-full`} value={draft.near_stop_r} onChange={(e) => set("near_stop_r", e.target.value)} />
          </Field>
        </div>
      </Panel>

      <Panel title="alerts & morning brief">
        <div className="space-y-3 px-4 py-3">
          <div className="flex flex-wrap gap-4">
            {(["dashboard", "telegram", "email"] as const).map((ch) => {
              const configured = ch === "dashboard" ? true : cfg[ch];
              return (
                <label key={ch} className="flex items-center gap-2 text-[12px] text-ink">
                  <input
                    type="checkbox"
                    checked={channels[ch]}
                    disabled={!configured && !channels[ch]}
                    onChange={(e) => {
                      setSaved(false);
                      setChannels({ ...channels, [ch]: e.target.checked });
                    }}
                  />
                  <span className="uppercase tracking-widest text-[11px]">{ch}</span>
                  {ch !== "dashboard" &&
                    (configured ? <Chip tone="bull">configured</Chip> : <Chip tone="amber">not configured in .env</Chip>)}
                </label>
              );
            })}
            <label className="flex items-center gap-2 text-[12px] text-ink">
              <input type="checkbox" checked={watchAlerts} onChange={(e) => { setSaved(false); setWatchAlerts(e.target.checked); }} />
              <span className="uppercase tracking-widest text-[11px]">watchlist alerts</span>
            </label>
          </div>
          <div className="border border-hairline bg-panel-2 px-2 py-1.5 text-[11px] text-dim">
            Credentials are read only from the server's <code>.env</code> and are never shown or stored here:
            <code className="ml-1">TELEGRAM_BOT_TOKEN</code>, <code>TELEGRAM_CHAT_ID</code> for Telegram;{" "}
            <code>SMTP_HOST</code>, <code>SMTP_PORT</code>, <code>SMTP_USER</code>, <code>SMTP_PASS</code>, <code>SMTP_TO</code> for email
            (e.g. a Gmail app password). Restart the server after editing <code>.env</code>.
          </div>
          <div className="flex flex-wrap items-center gap-3">
            {(["telegram", "email"] as const).map((ch) => (
              <TestButton key={ch} channel={ch} configured={cfg[ch]} />
            ))}
            <DryRunPreview label="preview brief (dry run)" />
          </div>
          <div className="border border-hairline bg-panel-2 px-2 py-1.5 text-[11px] text-dim">
            <div className="label-micro mb-1 text-faint">how to schedule</div>
            Run once in PowerShell from the repo folder:
            <code className="mt-1 block text-ink">powershell -ExecutionPolicy Bypass -File scripts\install_task_scheduler.ps1</code>
            <span className="mt-1 block">
              It runs every 30 minutes and decides in New York time what is due: the pre-open brief once between 08:30–09:29 ET and
              the post-close brief once after 16:15 ET, on NYSE sessions only (holidays and weekends are skipped). Add{" "}
              <code>-Remove</code> to uninstall.
            </span>
          </div>
          <Field label="brief times (America/New_York, comma-separated HH:MM)">
            <input className={`${INPUT} w-64`} value={draft.brief_times_et} onChange={(e) => set("brief_times_et", e.target.value)} />
          </Field>
          <ul className="text-[11px] text-dim tabular-nums">
            {times.map((t) => (
              <li key={t}>
                {t} ET → <span className="text-ink">{etToLocal(t) ?? "invalid time"}</span> your time (today; shifts with US daylight saving)
              </li>
            ))}
          </ul>
        </div>
      </Panel>

      <div className="flex items-center gap-3">
        <button type="button" className={BTN_PRIMARY} onClick={save} disabled={busy}>
          {busy ? "saving…" : "save settings"}
        </button>
        <button
          type="button"
          className={BTN}
          onClick={() => {
            setDraft(toDraft(resp.settings));
            setChannels(resp.settings.alert_channels);
            setWatchAlerts(resp.settings.watchlist_alerts);
            setErr(null);
            setSaved(false);
          }}
        >
          revert
        </button>
        {saved && <span className="text-[11px] text-bull">saved</span>}
        {err && <span className="text-[11px] text-bear">{err}</span>}
      </div>
    </div>
  );
}
