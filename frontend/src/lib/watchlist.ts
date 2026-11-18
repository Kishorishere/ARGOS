/* The watchlist drives the Dashboard grid. In Phase 0 it is hardcoded to
   match the paper's reference universe; Phase B will persist per-user
   watchlists server-side. Keep this list in sync with
   data/universe/nasdaq_focus.json. */

export const DEFAULT_WATCHLIST = ["NVDA", "TSLA", "ORCL", "KO"] as const;

export type WatchlistTicker = (typeof DEFAULT_WATCHLIST)[number];
