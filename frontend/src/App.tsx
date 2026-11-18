import { useEffect, useState } from "react";
import { Navigate, NavLink, Route, Routes } from "react-router-dom";
import { api } from "./lib/api";
import type { SystemStatus } from "./types/api";
import Dashboard from "./views/Dashboard";
import Brief from "./views/Brief";
import Ticker from "./views/Ticker";
import Analytics from "./views/Analytics";
import Positions from "./views/Positions";
import Settings from "./views/Settings";
import Rules from "./views/Rules";
import Review from "./views/Review";
import CostChip from "./components/CostChip";
import AlertsInbox from "./components/AlertsInbox";
import RegimeStrip from "./components/RegimeStrip";

/* Trader desk: Brief (landing) · Watchlist · Positions · Rules · Review · Analytics · Settings,
   with the market regime strip, alerts inbox and cost meter in the header. */
const NAV = [
  { to: "/", label: "Brief", glyph: "☀", end: true },
  { to: "/watchlist", label: "Watchlist", glyph: "▦", end: true },
  { to: "/positions", label: "Positions", glyph: "▤", end: true },
  { to: "/rules", label: "Rules", glyph: "≡", end: true },
  { to: "/review", label: "Review", glyph: "↺", end: true },
  { to: "/analytics", label: "Analytics", glyph: "◫", end: true },
  { to: "/settings", label: "Settings", glyph: "⚙", end: true },
] as const;

function Footer({ sys }: { sys: SystemStatus | null }) {
  if (!sys) {
    return (
      <footer className="border-t border-hairline px-4 py-1.5 text-[10px] tracking-widest text-faint uppercase">
        connecting…
      </footer>
    );
  }
  const cache = sys.llm_cache;
  return (
    <footer className="flex flex-wrap items-center gap-x-5 gap-y-1 border-t border-hairline px-4 py-1.5 text-[10px] tracking-widest text-dim uppercase">
      <span className="text-bull">● online</span>
      <span>
        market <span className="text-data">{sys.market}</span>
      </span>
      <span>
        cache{" "}
        <span className="text-data">
          {cache.enabled ? `${cache.total_rows ?? 0} rows` : "off"}
        </span>
      </span>
      <span>
        kronos{" "}
        <span className={sys.kronos.reachable ? "text-bull" : "text-amber"}>
          {sys.kronos.configured ? (sys.kronos.reachable ? "up" : "down") : "unset"}
        </span>
      </span>
      <span>
        debates <span className="text-data">{sys.max_debate_rounds}</span>
      </span>
      <span className="ml-auto text-faint">argos research desk · phase 0</span>
    </footer>
  );
}

export default function App() {
  const [sys, setSys] = useState<SystemStatus | null>(null);
  const [sysErr, setSysErr] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    api
      .system()
      .then((s) => alive && setSys(s))
      .catch((e: Error) => alive && setSysErr(e.message));
    return () => {
      alive = false;
    };
  }, []);

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-void">
      <header className="flex items-center gap-4 border-b border-hairline bg-panel px-4 py-2">
        <div className="flex shrink-0 items-baseline gap-2 whitespace-nowrap">
          <span className="text-[15px] font-bold tracking-[0.3em] text-ink">ARGOS</span>
          <span className="hidden text-[10px] tracking-[0.35em] text-faint uppercase 2xl:inline">research desk</span>
        </div>
        <nav className="flex shrink-0 gap-1">
          {NAV.map((n) => (
            <NavLink
              key={n.to}
              to={n.to}
              end={n.end}
              className={({ isActive }) =>
                `whitespace-nowrap border px-2 py-1 text-[11px] tracking-[0.12em] uppercase transition-colors ${
                  isActive
                    ? "border-bull/50 bg-bull/10 text-bull"
                    : "border-hairline text-dim hover:border-hairline-2 hover:text-ink"
                }`
              }
            >
              <span className="mr-1.5 opacity-60">{n.glyph}</span>
              {n.label}
            </NavLink>
          ))}
        </nav>
        {sysErr && <span className="text-[10px] tracking-widest text-bear uppercase">api: {sysErr}</span>}
        <RegimeStrip />
        <span className="ml-auto flex shrink-0 items-center gap-2 whitespace-nowrap">
          <AlertsInbox />
          <CostChip />
        </span>
      </header>

      <main className="min-h-0 flex-1 overflow-y-auto [scrollbar-gutter:stable]">
        <Routes>
          <Route path="/" element={<Brief />} />
          <Route path="/watchlist" element={<Dashboard />} />
          <Route path="/t/:ticker" element={<Ticker />} />
          <Route path="/analytics" element={<Analytics />} />
          <Route path="/positions" element={<Positions />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="/rules" element={<Rules />} />
          <Route path="/review" element={<Review />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>

      <Footer sys={sys} />
    </div>
  );
}
