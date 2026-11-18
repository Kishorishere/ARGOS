import type { Action, Signal } from "../types/record";

export function pct(v: number | null | undefined, digits = 1): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  return `${(v * 100).toFixed(digits)}%`;
}

export function pctSigned(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  return `${v > 0 ? "+" : ""}${v.toFixed(digits)}%`;
}

export function num(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  return v.toFixed(digits);
}

export function money(v: number | null | undefined): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  return v.toLocaleString("en-US", { maximumFractionDigits: 0 });
}

export function signalTone(signal: Signal | string | undefined): string {
  switch (signal) {
    case "bullish":
    case "up":
    case "buy":
      return "text-bull border-bull/40 bg-bull/10";
    case "bearish":
    case "down":
    case "sell":
      return "text-bear border-bear/40 bg-bear/10";
    default:
      return "text-amber border-amber/40 bg-amber/10";
  }
}

export function actionTone(action: Action | string | undefined): string {
  return signalTone(action);
}

export function confidenceTone(c: number): string {
  if (c >= 0.66) return "bg-bull";
  if (c >= 0.4) return "bg-amber";
  return "bg-bear";
}

export function fmtTs(iso: string | undefined): string {
  if (!iso) return "—";
  return iso.replace("T", " ").replace("+00:00", "Z");
}

export function short(s: string | undefined | null, n = 90): string {
  if (!s) return "";
  return s.length > n ? `${s.slice(0, n)}…` : s;
}
