"""Signal census: where is forward information about single-stock moves?  (zero tokens)

Panel: data/cache/signal_panel/panel.pkl (scripts/diagnostics/signal_panel_build.py),
~183k stock-weeks, 244 liquid US names, 2010-2026, features causal at the as-of close.

Sections written to reports/signal_census/census.{md,json}:
  A  the desk metric's zone structure: what any signal must do to beat always-HOLD
  B  every candidate signal against the next 1w / 1m / 3m return
       cross-sectional rank IC (which stock?) and within-stock rank IC (when?)
  C  does a signal's past IC predict its later IC?
  D  named setups as base rates ("the last N times this happened"), 2010-19 vs 2020-26
  E  earnings and analyst-rating events
  F  short-term reversal through time (context for the Kronos lead)

Inference: dates are the sampling unit. Cross-sectional ICs are averaged over
dates (t uses n_dates / overlap); pooled statistics use a moving-block bootstrap
over dates. Nothing here is tuned; the feature list was fixed before any number
was looked at. With ~60 signals x 3 horizons, Benjamini-Hochberg flags are given.

Run:  python scripts/diagnostics/signal_census.py [A B C D E F]
"""
from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from argos.learn import base_rates  # noqa: E402
PANEL = REPO / "data" / "cache" / "signal_panel"
OUT = REPO / "reports" / "signal_census"
H = {"1w": {"step": 1, "b": 2.0, "c": 5.0}, "1m": {"step": 4, "b": 4.0, "c": 10.0}, "3m": {"step": 13, "b": None, "c": None}}
ERAS = {"2010-15": ("2010-01-01", "2015-12-31"), "2016-20": ("2016-01-01", "2020-12-31"), "2021-26": ("2021-01-01", "2026-12-31")}
DISC, HOLD = ("2010-01-01", "2019-12-31"), ("2020-01-01", "2026-12-31")
DESK11 = ["MSFT", "GOOGL", "AAPL", "META", "COST", "AVGO", "NFLX", "SMCI", "RKLB", "CRWD", "AMZN"]
PARTK = ["MSFT", "GOOGL", "AAPL", "META", "COST", "AVGO", "NFLX"]

PRICE = ["r1", "r5", "r10", "r21", "r63", "r126", "r252", "mom_12_1", "rsi14", "rsi2", "z20", "bb_pctb", "d_sma20",
         "d_sma50", "d_sma200", "gc", "macd_hist", "stoch_k", "adx", "di_diff", "d_52wh", "d_52wl", "rv20", "rv60",
         "vol_ratio", "rv_pct252", "atr_pct", "vol_z20", "dvol", "cmf20", "max21", "skew60", "on5", "id5", "on21",
         "id21", "beta60", "ivol60", "rel_r5", "rel_r21", "rel_r63"]
EVENT = ["last_ear", "sur_clip", "ear_recent", "sur_recent", "bars_since_earn", "bars_to_earn", "grade_net5",
         "grade_net21", "pt_rev5", "pt_rev21"]
TECH = ["tech_ind", "tech_ind_weekly_muted", "tech_net_raw", "tech_mtf", "tech_score"]
MARKET = ["spy_r5", "spy_r21", "spy_d_sma200", "vix", "vix_chg5", "vix_pct252"]
LABEL = {
    "r1": "1-day return", "r5": "1-week return", "r10": "2-week return", "r21": "1-month return", "r63": "3-month return",
    "r126": "6-month return", "r252": "12-month return", "mom_12_1": "12-1 momentum", "rsi14": "RSI(14)", "rsi2": "RSI(2)",
    "z20": "z-score vs 20d mean", "bb_pctb": "Bollinger %B", "d_sma20": "distance from 20d avg", "d_sma50": "distance from 50d avg",
    "d_sma200": "distance from 200d avg", "gc": "50d/200d avg ratio (golden cross)", "macd_hist": "MACD histogram",
    "stoch_k": "Stochastic %K", "adx": "ADX (trend strength)", "di_diff": "+DI minus -DI", "d_52wh": "distance from 52w high",
    "d_52wl": "distance from 52w low", "rv20": "realised vol 20d", "rv60": "realised vol 60d", "vol_ratio": "vol 5d / 60d",
    "rv_pct252": "vol percentile (1y)", "atr_pct": "ATR %", "vol_z20": "volume z-score", "dvol": "dollar volume (log)",
    "cmf20": "Chaikin money flow", "max21": "max daily gain, 21d", "skew60": "return skew 60d", "on5": "overnight return 5d",
    "id5": "intraday return 5d", "on21": "overnight return 21d", "id21": "intraday return 21d", "beta60": "beta 60d",
    "ivol60": "idiosyncratic vol 60d", "rel_r5": "1w return minus SPY", "rel_r21": "1m return minus SPY",
    "rel_r63": "3m return minus SPY", "last_ear": "last earnings-day reaction", "sur_clip": "last EPS surprise %",
    "ear_recent": "earnings reaction (last 5 sessions only)", "sur_recent": "EPS surprise (last 5 sessions only)",
    "bars_since_earn": "sessions since earnings", "bars_to_earn": "sessions to next earnings",
    "grade_net5": "net analyst upgrades, 5 sessions", "grade_net21": "net analyst upgrades, 21 sessions",
    "pt_rev5": "avg price-target change, 5 sessions", "pt_rev21": "avg price-target change, 21 sessions",
    "tech_ind": "Argos indicator skew (clean)", "tech_ind_weekly_muted": "Argos indicator skew (as fed in weekly backtests)",
    "tech_net_raw": "Argos composite net (clean)", "tech_mtf": "Argos multi-timeframe confluence",
    "tech_score": "Argos rule-based technical score (no Kronos)", "spy_r5": "SPY 1-week return", "spy_r21": "SPY 1-month return",
    "spy_d_sma200": "SPY distance from 200d avg", "vix": "VIX level", "vix_chg5": "VIX 1-week change", "vix_pct252": "VIX percentile (1y)",
}


def load() -> pd.DataFrame:
    # local cache written by signal_panel_build.py on this machine; never a downloaded pickle
    P = pickle.load(open(PANEL / "panel.pkl", "rb"))
    P = base_rates.add_event_columns(P)
    tc = PANEL / "tech_composite.pkl"
    if tc.exists():
        T = pickle.load(open(tc, "rb"))
        keep = ["ticker", "date"] + [c for c in TECH if c in T.columns]
        P = P.merge(T[keep], on=["ticker", "date"], how="left")
    return P.sort_values(["date", "ticker"]).reset_index(drop=True)


# ── A. zone structure ─────────────────────────────────────────────────────

def zones(P: pd.DataFrame, res: dict, L: list) -> None:
    L += ["## A. What it takes to beat always-HOLD on the desk metric", "",
          "Soft scoring: HOLD is correct whenever the move stays inside the critical level; a BUY is correct only when "
          "the move is at least the HOLD band in its direction. Shares below are of all stock-weeks in the group.", ""]
    q = P.groupby("date")["rv60"].rank(pct=True)
    groups = {"all 244 stocks": P, "calm third (by 60d vol)": P[q <= 1 / 3], "volatile third (by 60d vol)": P[q > 2 / 3],
              "Part K megacaps (7)": P[P.ticker.isin(PARTK)], "desk tickers (11)": P[P.ticker.isin(DESK11)],
              "desk tickers, 2026-06 to 2026-11": P[P.ticker.isin(DESK11) & P.date.between("2026-06-01", "2026-11-23")]}
    for h in ("1w", "1m"):
        b, c = H[h]["b"], H[h]["c"]
        L += [f"**{h}: HOLD band {b:g}%, critical {c:g}%**", "",
              "| Group | n | always-HOLD right | always-BUY right | always-SELL right | perfect-direction, always trades | precision a trade needs |",
              "|---|---:|---:|---:|---:|---:|---:|"]
        res[f"zones_{h}"] = {}
        for name, g in groups.items():
            r = g[f"fwd_{h}"].dropna()
            hold, buy, sell = (r.abs() < c).mean(), (r >= b).mean(), (r <= -b).mean()
            oracle = (r.abs() >= b).mean()          # knows the sign every week, trades every week
            res[f"zones_{h}"][name] = {"n": int(len(r)), "hold": float(hold), "buy": float(buy), "sell": float(sell), "dir_oracle": float(oracle)}
            L.append(f"| {name} | {len(r):,} | {100 * hold:.0f}% | {100 * buy:.0f}% | {100 * sell:.0f}% | {100 * oracle:.0f}% | > {100 * hold:.0f}% |")
        L.append("")
    L += ["- *Perfect-direction, always trades* is a forecaster who knows the SIGN of every move and trades all of them. "
          "It still scores below always-HOLD, because most moves are too small to count for a trade and small enough to count for HOLD.",
          "- *Precision a trade needs*: on the weeks it trades, the share of moves that reach the band in its direction must exceed "
          "the share that stay inside the critical level. The metric therefore rewards knowing the SIZE of the move at least as much as its sign.", ""]


# ── B. census ─────────────────────────────────────────────────────────────

def cs_ic(P: pd.DataFrame, feats: list[str], tgt: str, min_n: int = 30) -> pd.DataFrame:
    cols = feats + [tgt]
    R = P.groupby("date")[cols].rank(pct=True)
    R["date"] = P["date"].to_numpy()

    def one(g: pd.DataFrame) -> pd.Series:
        ok = g[tgt].notna()
        if ok.sum() < min_n:
            return pd.Series(np.nan, index=feats)
        out = g.loc[ok, feats].corrwith(g.loc[ok, tgt])
        out[g.loc[ok, feats].notna().sum() < min_n] = np.nan
        return out
    return R.groupby("date")[cols].apply(one)


def block_counts(D: int, step: int, B: int = 400, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(D / step))
    starts = rng.integers(0, D - step + 1, size=(B, nb))
    counts = np.zeros((B, D))
    rows = np.repeat(np.arange(B), nb)
    for j in range(step):
        np.add.at(counts, (rows, (starts + j).ravel()), 1)
    return counts


def ts_ic(P: pd.DataFrame, feats: list[str], tgt: str, step: int) -> dict:
    """Pooled correlation of within-stock ranks: does a high reading FOR THIS STOCK
    go with a high forward return FOR THIS STOCK? Moving-block bootstrap over dates."""
    X = P.groupby("ticker")[feats].rank(pct=True) - 0.5
    y = P.groupby("ticker")[tgt].rank(pct=True) - 0.5
    dcode, dates = pd.factorize(P["date"], sort=True)
    D = len(dates)
    counts = block_counts(D, step)
    era_mask = {e: np.asarray((dates >= pd.Timestamp(a)) & (dates <= pd.Timestamp(b))) for e, (a, b) in ERAS.items()}
    out = {}
    for f in feats:
        m = (X[f].notna() & y.notna()).to_numpy()
        if m.sum() < 2000:
            continue
        x_, y_, dc = X[f].to_numpy()[m], y.to_numpy()[m], dcode[m]
        x_, y_ = x_ - x_.mean(), y_ - y_.mean()
        sxy, sxx, syy = np.bincount(dc, x_ * y_, D), np.bincount(dc, x_ * x_, D), np.bincount(dc, y_ * y_, D)
        with np.errstate(divide="ignore", invalid="ignore"):
            rb = (counts @ sxy) / np.sqrt((counts @ sxx) * (counts @ syy))
            eras = {e: float(sxy[k].sum() / np.sqrt(sxx[k].sum() * syy[k].sum())) if sxx[k].sum() > 0 else np.nan for e, k in era_mask.items()}
        out[f] = {"rho": float(sxy.sum() / np.sqrt(sxx.sum() * syy.sum())), "ci": [float(np.nanpercentile(rb, 2.5)), float(np.nanpercentile(rb, 97.5))],
                  "n": int(m.sum()), "eras": eras}
    return out


def bh(pvals: dict, alpha: float = 0.05) -> set:
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m, thr = len(items), 0
    for i, (_, p) in enumerate(items, 1):
        if p <= alpha * i / m:
            thr = i
    return {k for k, _ in items[:thr]}


def census(P: pd.DataFrame, res: dict, L: list) -> None:
    feats = [f for f in PRICE + EVENT + TECH if f in P.columns]
    L += ["## B. Every candidate signal against the forward return", "",
          "Two different questions, both in rank-correlation units (IC):",
          "- **when?** within-stock IC = for one stock through time, does a higher reading than usual precede a higher return than usual? Target: raw return. This is the desk's actual problem.",
          "- **which stock?** cross-sectional IC = within one week, do stocks with a higher reading do better than the others? Target: return minus SPY.",
          "", "Sign convention: a NEGATIVE IC means the signal works as a contrarian (reversal) indicator. `*` = survives Benjamini-Hochberg at 5% across all signals and horizons of that question.", ""]
    all_cs, all_ts, pv_cs, pv_ts = {}, {}, {}, {}
    for h, cfg in H.items():
        ic = cs_ic(P, feats, f"fwdx_{h}")
        cs = {}
        for f in feats:
            s = ic[f].dropna()
            if len(s) < 40:
                continue
            n_eff = len(s) / cfg["step"]
            t = float(s.mean() / (s.std(ddof=1) / np.sqrt(n_eff)))
            cs[f] = {"mean": float(s.mean()), "t": t, "pos": float((s > 0).mean()), "n_dates": int(len(s)),
                     "eras": {e: float(s[a:b].mean()) if len(s[a:b]) >= 20 else np.nan for e, (a, b) in ERAS.items()}}
            pv_cs[(h, f)] = float(2 * stats.t.sf(abs(t), max(n_eff - 1, 1)))
        ts = ts_ic(P, feats + MARKET, f"fwd_{h}", cfg["step"])
        for f, v in ts.items():
            se = (v["ci"][1] - v["ci"][0]) / 3.92
            pv_ts[(h, f)] = float(2 * stats.norm.sf(abs(v["rho"]) / se)) if se > 0 else 1.0
        all_cs[h], all_ts[h] = cs, ts
        print(f"  census {h} done", flush=True)
    sig_cs, sig_ts = bh(pv_cs), bh(pv_ts)
    res["census"] = {"cs": all_cs, "ts": all_ts, "bh_cs": sorted(f"{h}:{f}" for h, f in sig_cs), "bh_ts": sorted(f"{h}:{f}" for h, f in sig_ts),
                     "n_tests_cs": len(pv_cs), "n_tests_ts": len(pv_ts)}
    for h in H:
        cs, ts = all_cs[h], all_ts[h]
        order = sorted(set(cs) | set(ts), key=lambda f: -abs(ts.get(f, {}).get("rho", 0)))
        L += [f"### Horizon {h}", "",
              "| Signal | when? within-stock IC [95% CI] | 2010-15 | 2016-20 | 2021-26 | which stock? cross-sec IC (t) | 2010-15 | 2016-20 | 2021-26 |",
              "|---|---|---:|---:|---:|---|---:|---:|---:|"]
        for f in order:
            a, b = ts.get(f), cs.get(f)
            fa = (f"{a['rho']:+.3f}{'*' if (h, f) in sig_ts else ''} [{a['ci'][0]:+.3f}, {a['ci'][1]:+.3f}] | "
                  + " | ".join(f"{a['eras'][e]:+.3f}" if np.isfinite(a['eras'][e]) else "-" for e in ERAS)) if a else "- | - | - | -"
            fb = (f"{b['mean']:+.3f}{'*' if (h, f) in sig_cs else ''} ({b['t']:+.1f}) | "
                  + " | ".join(f"{b['eras'][e]:+.3f}" if np.isfinite(b['eras'][e]) else "-" for e in ERAS)) if b else "- | - | - | -"
            L.append(f"| {LABEL.get(f, f)} | {fa} | {fb} |")
        L.append("")


# ── C. stability ──────────────────────────────────────────────────────────

def stability(P: pd.DataFrame, res: dict, L: list) -> None:
    feats = [f for f in PRICE if f in P.columns]
    L += ["## C. Does a signal's past IC predict its later IC?", "",
          "For each price signal: IC measured on 2010-2019 against IC measured on 2020-2026 (within-stock, raw return). "
          "If past performance carried over, the two would line up.", "",
          "| Horizon | correlation across signals | signals with the same sign in both halves | mean abs IC 2010-19 | mean abs IC 2020-26 |", "|---|---:|---:|---:|---:|"]
    res["stability"] = {}
    for h, cfg in H.items():
        a = ts_ic(P[P.date <= DISC[1]], feats, f"fwd_{h}", cfg["step"])
        b = ts_ic(P[P.date >= HOLD[0]], feats, f"fwd_{h}", cfg["step"])
        common = [f for f in feats if f in a and f in b]
        x, y = np.array([a[f]["rho"] for f in common]), np.array([b[f]["rho"] for f in common])
        r = float(np.corrcoef(x, y)[0, 1])
        same = float((np.sign(x) == np.sign(y)).mean())
        res["stability"][h] = {"corr": r, "same_sign": same, "abs_disc": float(np.abs(x).mean()), "abs_hold": float(np.abs(y).mean()),
                               "pairs": {f: [float(a[f]["rho"]), float(b[f]["rho"])] for f in common}}
        L.append(f"| {h} | {r:+.2f} | {100 * same:.0f}% of {len(common)} | {np.abs(x).mean():.3f} | {np.abs(y).mean():.3f} |")
    L.append("")


# ── D. setups ─────────────────────────────────────────────────────────────

def setups(P: pd.DataFrame) -> dict:
    """The desk's own setup definitions (argos/learn/base_rates.py), split into stock and market-wide."""
    S = base_rates.setups(P)
    return {"stock": {k: v for k, v in S.items() if k not in base_rates.MARKET_SETUPS},
            "market": {k: S[k] for k in base_rates.MARKET_SETUPS}}


def setup_table(P: pd.DataFrame, res: dict, L: list) -> None:
    S = setups(P)
    L += ["## D. Named setups as base rates: \"the last N times this happened\"", "",
          "For each setup: how often the stock was up over the next week / month against the base rate of all stock-weeks in the same period, "
          "and the mean return minus the other stocks that same week (edge). **t** tests the edge with dates as the unit "
          "(market-wide setups compare weeks instead of stocks). Discovery = 2010-2019, holdout = 2020-2026. "
          "A setup counts as evidence only if its edge has the same sign and |t| >= 2 in BOTH halves.", ""]
    res["setups"] = {}
    dates = P["date"].to_numpy()
    for h in ("1w", "1m"):
        cfg = H[h]
        y, yx = P[f"fwd_{h}"].to_numpy(), P[f"fwdx_{h}"].to_numpy()
        L += [f"### Next {h}", "",
              "| Setup | n (2010-26) | up-rate vs base, 2010-19 | edge % (t), 2010-19 | up-rate vs base, 2020-26 | edge % (t), 2020-26 | move beyond critical vs base, 2020-26 | holds up? |",
              "|---|---:|---|---|---|---|---:|---|"]
        rows = []
        for kind in ("stock", "market"):
            for name, m in S[kind].items():
                rec = {"n": int((m & np.isfinite(y)).sum())}
                for tag, (a, b) in (("disc", DISC), ("hold", HOLD)):
                    per = (dates >= np.datetime64(a)) & (dates <= np.datetime64(b)) & np.isfinite(y)
                    sel = per & m
                    if sel.sum() < 30:
                        rec[tag] = None
                        continue
                    df = pd.DataFrame({"d": dates[per], "m": m[per], "y": y[per], "yx": yx[per]})
                    if kind == "stock":
                        g = df.groupby(["d", "m"])["yx"].agg(["mean", "count"]).unstack("m")
                        ok = (g[("count", True)] >= 2) & (g[("count", False)] >= 10)
                        diff = (g[("mean", True)] - g[("mean", False)])[ok].dropna()
                        n_eff = len(diff) / cfg["step"]
                        edge = float(diff.mean()) if len(diff) else np.nan
                        t = float(diff.mean() / (diff.std(ddof=1) / np.sqrt(n_eff))) if len(diff) > 5 else np.nan
                    else:           # market-wide condition: compare weeks, not stocks
                        dm = df.groupby("d").agg(m=("m", "first"), y=("y", "mean"))
                        a_, b_ = dm.y[dm.m], dm.y[~dm.m]
                        edge = float(a_.mean() - b_.mean())
                        se = np.sqrt(a_.var(ddof=1) / max(len(a_) / cfg["step"], 1) + b_.var(ddof=1) / max(len(b_) / cfg["step"], 1))
                        t = float(edge / se) if se > 0 else np.nan
                    rec[tag] = {"n": int(sel.sum()), "up": float((y[sel] > 0).mean()), "base_up": float((y[per] > 0).mean()),
                                "edge": edge, "t": t, "mean": float(y[sel].mean()),
                                "big": float((np.abs(y[sel]) >= cfg["c"]).mean()), "base_big": float((np.abs(y[per]) >= cfg["c"]).mean())}
                rows.append((name, rec))
        res["setups"][h] = {k: v for k, v in rows}

        def cell(r):
            return f"{100 * r['up']:.0f}% vs {100 * r['base_up']:.0f}% | {r['edge']:+.2f} ({r['t']:+.1f})" if r else "- | -"
        for name, rec in rows:
            d, o = rec.get("disc"), rec.get("hold")
            holds = "-"
            if d and o and np.isfinite(d["t"]) and np.isfinite(o["t"]):
                same = np.sign(d["edge"]) == np.sign(o["edge"])
                holds = "**yes**" if same and abs(d["t"]) >= 2 and abs(o["t"]) >= 2 else ("same sign, weak" if same else "no (sign flips)")
            big = f"{100 * o['big']:.0f}% vs {100 * o['base_big']:.0f}%" if o else "-"
            L.append(f"| {name} | {rec['n']:,} | {cell(d)} | {cell(o)} | {big} | {holds} |")
        L.append("")


# ── E. events ─────────────────────────────────────────────────────────────

def boot_dates(df: pd.DataFrame, fn, step: int, B: int = 400) -> list[float]:
    dates = np.sort(df["date"].unique())
    idx = {d: g for d, g in df.groupby("date")}
    rng = np.random.default_rng(0)
    nb = int(np.ceil(len(dates) / step))
    vals = []
    for _ in range(B):
        st = rng.integers(0, max(len(dates) - step + 1, 1), nb)
        pick = np.concatenate([dates[s:s + step] for s in st])
        vals.append(fn(pd.concat([idx[d] for d in pick], ignore_index=True)))
    return [float(np.nanpercentile(vals, 2.5)), float(np.nanpercentile(vals, 97.5))]


def events(P: pd.DataFrame, res: dict, L: list) -> None:
    L += ["## E. Earnings and analyst events", ""]
    soon = P.bars_to_earn <= 5
    r = P["fwd_1w"]
    L += ["### E1. Earnings weeks are where HOLD stops being safe", "",
          "| Week type | n | share of moves beyond 5% | share beyond 2% | mean abs move % | mean return % |", "|---|---:|---:|---:|---:|---:|"]
    res["earn_week"] = {}
    for name, m in (("earnings due within 5 sessions", soon), ("no earnings due", ~soon)):
        x = r[m].dropna()
        res["earn_week"][name] = {"n": int(len(x)), "big": float((x.abs() >= 5).mean()), "mid": float((x.abs() >= 2).mean()),
                                  "mabs": float(x.abs().mean()), "mean": float(x.mean())}
        L.append(f"| {name} | {len(x):,} | {100 * (x.abs() >= 5).mean():.0f}% | {100 * (x.abs() >= 2).mean():.0f}% | {x.abs().mean():.2f} | {x.mean():+.2f} |")
    pe = P[P.bars_since_earn.between(1, 5) & P.last_ear.notna()].copy()
    L += ["", "### E2. Post-earnings drift: does the stock keep going the way it reacted?", "",
          f"Stock-weeks whose earnings reaction landed in the previous 1-5 sessions (n = {len(pe):,}). Reaction = the close-to-close move on the first session after the report. "
          "Returns are minus SPY and measured from the as-of close, so the reaction day itself is NOT included.", "",
          "| Period | reaction quintile | n | mean reaction % | next 1w | next 1m | next 3m |", "|---|---|---:|---:|---:|---:|---:|"]
    res["pead"] = {}
    for tag, (a, b) in (("2010-19", DISC), ("2020-26", HOLD)):
        g = pe[pe.date.between(a, b)].copy()
        g["q"] = pd.qcut(g.last_ear, 5, labels=["Q1 worst", "Q2", "Q3", "Q4", "Q5 best"])
        for q, s in g.groupby("q", observed=True):
            L.append(f"| {tag} | {q} | {len(s):,} | {s.last_ear.mean():+.1f} | {s.fwdx_1w.mean():+.2f} | {s.fwdx_1m.mean():+.2f} | {s.fwdx_3m.mean():+.2f} |")
        out = {}
        for h, cfg in H.items():
            col = f"fwdx_{h}"

            def sp(d, col=col):
                return d[d.last_ear >= d.last_ear.quantile(0.8)][col].mean() - d[d.last_ear <= d.last_ear.quantile(0.2)][col].mean()
            sub = g.dropna(subset=[col])
            out[h] = {"spread": float(sp(sub)), "ci": boot_dates(sub, sp, cfg["step"]),
                      "rho": float(stats.spearmanr(sub.last_ear, sub[col])[0])}
        res["pead"][tag] = out
        L.append(f"| {tag} | **Q5 minus Q1** | | | **{out['1w']['spread']:+.2f}** [{out['1w']['ci'][0]:+.2f}, {out['1w']['ci'][1]:+.2f}] | "
                 f"**{out['1m']['spread']:+.2f}** [{out['1m']['ci'][0]:+.2f}, {out['1m']['ci'][1]:+.2f}] | **{out['3m']['spread']:+.2f}** [{out['3m']['ci'][0]:+.2f}, {out['3m']['ci'][1]:+.2f}] |")
    g = P[P.grade_net5.notna()]
    L += ["", "### E3. Analyst rating changes and price-target revisions (Yahoo history, mostly 2020 onward)", "",
          "| Event in the last 5 sessions | n | next 1w minus SPY | next 1m minus SPY | up-rate next 1w |", "|---|---:|---:|---:|---:|"]
    res["ratings"] = {}
    for name, m in (("net upgrade", g.grade_net5 > 0), ("net downgrade", g.grade_net5 < 0), ("price targets raised 5%+ (avg)", g.pt_rev5 >= 5),
                    ("price targets cut 5%+ (avg)", g.pt_rev5 <= -5), ("no rating or target event", (g.grade_net5 == 0) & (g.pt_rev5 == 0))):
        s = g[m]
        res["ratings"][name] = {"n": int(len(s)), "x1w": float(s.fwdx_1w.mean()), "x1m": float(s.fwdx_1m.mean()), "up": float((s.fwd_1w > 0).mean())}
        L.append(f"| {name} | {len(s):,} | {s.fwdx_1w.mean():+.2f} | {s.fwdx_1m.mean():+.2f} | {100 * (s.fwd_1w > 0).mean():.0f}% |")
    sub = g.dropna(subset=["fwdx_1w"])

    def up_dn(d):
        return d[d.grade_net5 > 0].fwdx_1w.mean() - d[d.grade_net5 < 0].fwdx_1w.mean()

    def pt_sp(d):
        return d[d.pt_rev5 >= 5].fwdx_1w.mean() - d[d.pt_rev5 <= -5].fwdx_1w.mean()
    for name, fn in (("upgrade minus downgrade", up_dn), ("targets raised minus cut", pt_sp)):
        ci = boot_dates(sub, fn, 1, B=300)
        res["ratings"][name] = {"spread_1w": float(fn(sub)), "ci": ci}
        L.append(f"| **{name}, next 1w** | | **{fn(sub):+.2f}** [{ci[0]:+.2f}, {ci[1]:+.2f}] | | |")
    L.append("")


# ── F. reversal through time ──────────────────────────────────────────────

def reversal(P: pd.DataFrame, res: dict, L: list) -> None:
    feats = ["rsi14", "z20", "r5", "r21"]
    L += ["## F. Short-term reversal through time (context for the Kronos lead)", "",
          "Kronos forecasts correlate about -0.5 with RSI(14) and the 20-day z-score: it is largely a mean-reversion forecaster. "
          "So how did the plain reversal signals behave in the two Kronos test windows compared with their own history? "
          "Cross-sectional IC of the NEGATED signal with the next-week return minus SPY (positive = reversal worked).", "",
          "| Signal (negated) | universe | 2010-2026 mean (t) | 26-week windows: 10th / 50th / 90th pct | W2: 2025-09 to 2026-05 | W1: 2026-06 to 2026-11 | W1 percentile |",
          "|---|---|---|---|---:|---:|---:|"]
    res["reversal"] = {}
    for uni, g in (("all 244", P), ("desk 11", P[P.ticker.isin(DESK11)])):
        ic = -cs_ic(g, feats, "fwdx_1w", min_n=30 if uni == "all 244" else 8)
        for f in feats:
            s = ic[f].dropna()
            roll = s.rolling(26).mean().dropna()
            w1, w2 = s["2026-06-01":"2026-11-23"].mean(), s["2025-09-01":"2026-05-25"].mean()
            t = s.mean() / (s.std(ddof=1) / np.sqrt(len(s)))
            pct = float((roll < w1).mean())
            res["reversal"][f"{uni}:{f}"] = {"mean": float(s.mean()), "t": float(t), "w1": float(w1), "w2": float(w2), "w1_pct": pct,
                                             "roll_q": [float(roll.quantile(q)) for q in (0.1, 0.5, 0.9)]}
            L.append(f"| {LABEL[f]} | {uni} | {s.mean():+.3f} ({t:+.1f}) | {roll.quantile(0.1):+.3f} / {roll.quantile(0.5):+.3f} / {roll.quantile(0.9):+.3f} | {w2:+.3f} | {w1:+.3f} | {100 * pct:.0f}th |")
    L += ["", "Pooled rank correlation of the negated signal with the next-week raw return (the form in which Kronos showed +0.24):", "",
          "| Signal (negated) | tickers | 2010-2026 | W2: 2025-09 to 2026-05 | W1: 2026-06 to 2026-11 |", "|---|---|---:|---:|---:|"]
    for uni, g in (("all 244", P), ("desk 11", P[P.ticker.isin(DESK11)])):
        for f in feats:
            x = g[[f, "fwd_1w", "date"]].dropna()
            full = -stats.spearmanr(x[f], x.fwd_1w)[0]
            a = x[x.date.between("2025-09-01", "2026-05-25")]
            b = x[x.date.between("2026-06-01", "2026-11-23")]
            ra, rb = -stats.spearmanr(a[f], a.fwd_1w)[0], -stats.spearmanr(b[f], b.fwd_1w)[0]
            res["reversal"][f"pooled:{uni}:{f}"] = {"full": float(full), "w2": float(ra), "w1": float(rb), "n_w1": int(len(b)), "n_w2": int(len(a))}
            L.append(f"| {LABEL[f]} | {uni} | {full:+.3f} | {ra:+.3f} (n={len(a):,}) | {rb:+.3f} (n={len(b):,}) |")
    L.append("")


def main() -> None:
    only = set(sys.argv[1:])
    P = load()
    res, L = {}, ["# Signal census (zero tokens)", "",
                  f"Panel: {len(P):,} stock-weeks, {P.ticker.nunique()} liquid US stocks (today's S&P 100 plus large Nasdaq and volatile names: survivors), "
                  f"{P.date.nunique()} weekly as-of dates {P.date.min().date()} to {P.date.max().date()}. Source: Yahoo daily bars, earnings history and rating changes. "
                  "Every feature uses only data available at the as-of close.", ""]
    for key, fn in (("A", zones), ("B", census), ("C", stability), ("D", setup_table), ("E", events), ("F", reversal)):
        if only and key not in only:
            continue
        fn(P, res, L)
        print(f"section {key} done", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    suffix = "" if not only else "_" + "".join(sorted(only))
    (OUT / f"census{suffix}.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (OUT / f"census{suffix}.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")


if __name__ == "__main__":
    main()
