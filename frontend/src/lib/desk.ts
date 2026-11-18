/* Small formatting + style helpers shared by the trader-desk views. */

export const INPUT =
  "border border-hairline bg-panel-2 px-2 py-0.5 text-[12px] text-ink tabular-nums focus:border-data/60 focus:outline-none";
export const BTN =
  "border border-hairline bg-panel-2 px-2 py-0.5 text-[11px] tracking-widest text-dim uppercase hover:border-data/60 hover:text-ink disabled:opacity-50";
export const BTN_PRIMARY =
  "border border-data/60 bg-data/10 px-3 py-1 text-[11px] tracking-widest text-data uppercase hover:bg-data/20 disabled:opacity-50";

export function todayIso(): string {
  const d = new Date();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${d.getFullYear()}-${m}-${day}`;
}

const isNum = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);

export function usd(v: number | null | undefined, digits = 0): string {
  if (!isNum(v)) return "—";
  const s = Math.abs(v).toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
  return `${v < 0 ? "−" : ""}$${s}`;
}

export function usdSigned(v: number | null | undefined, digits = 0): string {
  if (!isNum(v)) return "—";
  return `${v > 0 ? "+" : ""}${usd(v, digits)}`;
}

export function price(v: number | null | undefined): string {
  if (!isNum(v)) return "—";
  return v.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function rFmt(v: number | null | undefined, digits = 2): string {
  if (!isNum(v)) return "—";
  return `${v > 0 ? "+" : ""}${v.toFixed(digits)}R`;
}

export function pctFrac(v: number | null | undefined, digits = 1): string {
  if (!isNum(v)) return "—";
  return `${(v * 100).toFixed(digits)}%`;
}

export function tone(v: number | null | undefined): string {
  if (!isNum(v) || v === 0) return "text-dim";
  return v > 0 ? "text-bull" : "text-bear";
}

/** Parse a numeric input; empty/invalid → undefined. */
export function parseNum(s: string): number | undefined {
  const t = s.trim().replace(/[$,]/g, "");
  if (!t) return undefined;
  const v = Number(t);
  return Number.isFinite(v) ? v : undefined;
}

export function daysBetween(a: string, b: string): number {
  const da = new Date(`${a}T00:00:00Z`).getTime();
  const db = new Date(`${b}T00:00:00Z`).getTime();
  return Math.round((db - da) / 86_400_000);
}

export function downloadJson(name: string, data: unknown): void {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
