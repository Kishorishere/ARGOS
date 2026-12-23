"""Score the Kronos forecast grid (scripts/kronos_grid.py) with the desk metric.

For every (context length, horizon, treatment) the 30 journalled sample paths
become zone probabilities against the trader profile's bands:
    P(UP) = share of paths with r_h >= +critical, P(DOWN) = r_h <= -critical,
    P(FLAT) = |r_h| < band.
Decision rule (one threshold tau, no LLM):
    BUY  if P(UP) >= tau and P(UP) > P(DOWN)
    SELL if P(DOWN) >= tau and P(DOWN) > P(UP)
    HOLD otherwise.
tau is chosen on the DEV period (max macro-F1) and reported once on TEST.

Treatments (what Kronos contributes):
  raw        paths as returned.
  recentred  every path shifted by (fitted - median_pred), where `fitted` comes
             from an expanding-window OLS of realized r_h on [median_pred,
             gap_vs_window_mean], fitted only on decisions whose outcome was
             already known at the as-of date (no look-ahead). Removes the
             measured pull toward the window mean (plan A2b).
  vol_only   paths re-centred at 0: Kronos contributes dispersion only, so it
             can say "a big move is likely" but not which way (direction-free).

Also reported per variant: sign accuracy of the median path, correlation with
the realized move, mean bias, and correlation with the window-mean gap.

Writes reports/kronos_grid/<TICKER>/summary.{md,json}
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from argos.eval.desk_metric import bands, baselines, label, load_profile, score  # noqa: E402

HORIZONS = {"1d": 1, "1w": 5, "1m": 21}
TAUS = [round(x, 2) for x in np.arange(0.10, 0.91, 0.05)]


def load_grid(ticker: str) -> pd.DataFrame:
    rows = []
    for f in glob.glob(str(REPO / "logs" / "kronos_grid" / ticker / "*.json")):
        r = json.loads(Path(f).read_text(encoding="utf-8"))
        closes = np.array([[b[2] for b in p] for p in r["paths"]])  # [n_paths][pred_len]
        rows.append({"as_of": pd.Timestamp(r["as_of"]), "ctx": r["context_bars"],
                     "last": r["last_close"], "gap": r["gap_vs_window_mean_pct"],
                     "closes": closes, "model": r.get("model")})
    return pd.DataFrame(rows).sort_values(["ctx", "as_of"]).reset_index(drop=True)


def prices_for(ticker: str) -> pd.DataFrame:
    files = sorted(glob.glob(str(REPO / "data" / "cache" / "kronos_grid_prices" / f"{ticker}_*.pkl")))
    if files:
        return pd.read_pickle(files[-1])
    import yfinance as yf  # same source and adjustment as scripts/kronos_grid.py
    df = yf.download(ticker, start="2023-01-01", auto_adjust=True, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [c[0] for c in df.columns]
    df = df[["Open", "High", "Low", "Close", "Volume"]].dropna()
    out = REPO / "data" / "cache" / "kronos_grid_prices"
    out.mkdir(parents=True, exist_ok=True)
    df.to_pickle(out / f"{ticker}_{pd.Timestamp.now():%Y-%m-%d}.pkl")
    return df


def decide(p_up: np.ndarray, p_dn: np.ndarray, tau: float) -> np.ndarray:
    a = np.full(len(p_up), "hold", dtype=object)
    a[(p_up >= tau) & (p_up > p_dn)] = "buy"
    a[(p_dn >= tau) & (p_dn > p_up)] = "sell"
    return a


def recentre_offsets(df: pd.DataFrame, known_at: np.ndarray) -> np.ndarray:
    """Expanding-window OLS: realized ~ 1 + median_pred + gap, fit on rows whose
    outcome date <= this row's as-of. Returns the shift to add to every path."""
    off = np.full(len(df), np.nan)
    X_all = np.c_[np.ones(len(df)), df["median_pred"].to_numpy(), df["gap"].to_numpy()]
    y_all = df["realized"].to_numpy()
    asof = df["as_of"].to_numpy()
    for i in range(len(df)):
        m = (known_at <= asof[i]) & np.isfinite(y_all)
        if m.sum() < 60:
            continue
        beta, *_ = np.linalg.lstsq(X_all[m], y_all[m], rcond=None)
        off[i] = X_all[i] @ beta - X_all[i, 1]
    return off


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows console
    ap = argparse.ArgumentParser()
    ap.add_argument("--ticker", default="RKLB")
    ap.add_argument("--profile", default="default_swing")
    ap.add_argument("--split", default="2025-12-01", help="DEV < split <= TEST")
    args = ap.parse_args()

    prof = load_profile(args.profile)
    bd = bands(prof)
    grid = load_grid(args.ticker)
    px = prices_for(args.ticker)
    split = pd.Timestamp(args.split)
    out, lines = [], []

    for hname, h in HORIZONS.items():
        band = bd[hname]
        for ctx, g in grid.groupby("ctx"):
            g = g.copy()
            labs = [label(px, d, band) for d in g["as_of"]]
            g["zone"] = [l["zone"] for l in labs]
            g["realized"] = [l["r_pct"] if l["r_pct"] is not None else np.nan for l in labs]
            g["r_paths"] = [(c[:, h - 1] / last - 1) * 100 for c, last in zip(g["closes"], g["last"])]
            g["median_pred"] = [float(np.median(r)) for r in g["r_paths"]]
            # rows without a realized outcome yet (the last h bars) are dropped;
            # they are the latest dates, so earlier rows' fits are unaffected
            g = g[g["zone"].notna()].reset_index(drop=True)
            # outcome of row j is known h bars after its as-of
            pos = px.index.searchsorted(g["as_of"].to_numpy(), side="right") - 1
            known = px.index[np.minimum(pos + h, len(px.index) - 1)].to_numpy()
            off = recentre_offsets(g, known)

            valid = np.isfinite(g["realized"].to_numpy())
            diag = {
                "sign_acc": float((np.sign(g["median_pred"]) == np.sign(g["realized"]))[valid].mean()),
                "corr_pred_realized": float(np.corrcoef(g["median_pred"][valid], g["realized"][valid])[0, 1]),
                "mean_pred": float(g["median_pred"].mean()), "mean_realized": float(g["realized"].mean()),
                "corr_pred_gap": float(np.corrcoef(g["median_pred"], g["gap"])[0, 1]),
            }
            treatments = {
                "raw": [r for r in g["r_paths"]],
                "recentred": [r + o if np.isfinite(o) else None for r, o in zip(g["r_paths"], off)],
                "vol_only": [r - np.median(r) for r in g["r_paths"]],
            }
            for tname, rlist in treatments.items():
                ok = np.array([r is not None for r in rlist])
                sub = g[ok].reset_index(drop=True)
                rr = [r for r in rlist if r is not None]
                p_up = np.array([(r >= band.critical_pct).mean() for r in rr])
                p_dn = np.array([(r <= -band.critical_pct).mean() for r in rr])
                dev, test = (sub["as_of"] < split).to_numpy(), (sub["as_of"] >= split).to_numpy()
                if dev.sum() < 30 or test.sum() < 30:
                    continue
                sweep = []
                for tau in TAUS:
                    s = score(decide(p_up[dev], p_dn[dev], tau), sub["zone"][dev], n_boot=0)
                    sweep.append((s["macro_f1"], s["accuracy"], tau))
                best_tau = max(sweep)[2]
                acts = decide(p_up[test], p_dn[test], best_tau)
                st = score(acts, sub["zone"][test], n_boot=1000)
                bl = baselines(list(sub["zone"][test]), st["mix"], n_random=300)
                rec = {"horizon": hname, "ctx": int(ctx), "treatment": tname, "tau_dev": best_tau,
                       "n_dev": int(dev.sum()), "n_test": int(test.sum()), "test": st,
                       "baselines_test": bl, "diag_all_dates": diag}
                out.append(rec)
                lines.append(
                    f"| {hname} | {ctx} | {tname} | {best_tau:.2f} | {st['n']} | "
                    f"{st['accuracy']*100:.1f} [{st['accuracy_ci95'][0]*100:.0f}–{st['accuracy_ci95'][1]*100:.0f}] | "
                    f"{bl['always_hold']['accuracy']*100:.1f} | {st['macro_f1']:.2f} | "
                    f"{bl['always_hold']['macro_f1']:.2f} | "
                    f"{(st['up_capture'] or 0)*100:.0f}% / {(st['down_capture'] or 0)*100:.0f}% | "
                    f"{st['wrong_way']} | {st['mix']['buy']}/{st['mix']['hold']}/{st['mix']['sell']} | "
                    f"{diag['sign_acc']*100:.0f}% | {diag['corr_pred_realized']:+.2f} | {diag['corr_pred_gap']:+.2f} |")

    rep = REPO / "reports" / "kronos_grid" / args.ticker
    rep.mkdir(parents=True, exist_ok=True)
    (rep / "summary.json").write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
    zone_note = ", ".join(f"{h} ±{bd[h].hold_band_pct}/±{bd[h].critical_pct}" for h in HORIZONS)
    md = [f"# Kronos alone as a desk signal: {args.ticker}",
          "",
          f"Grid: `logs/kronos_grid/{args.ticker}/` ({grid['model'].iloc[0]}, 30 seeded paths per forecast, "
          f"{grid['as_of'].min():%Y-%m-%d} to {grid['as_of'].max():%Y-%m-%d}). Profile `{args.profile}` ({zone_note}).",
          f"DEV < {args.split} picks τ (max macro-F1); TEST ≥ {args.split} is scored once. Gray zone: soft. 0 LLM tokens.",
          "",
          "| h | ctx | treatment | τ (dev) | n test | soft acc % [95% CI] | always-HOLD % | macro-F1 | HOLD F1 | UP / DOWN capture | wrong-way | B/H/S | sign acc (all) | corr(pred, real) | corr(pred, gap) |",
          "|---|---:|---|---:|---:|---|---:|---:|---:|---|---:|---|---:|---:|---:|"] + lines + [
          "",
          "*sign acc / corr columns use every date (dev + test) and the raw median path.*",
          "Caveat: Kronos's pre-training data may include part of 2025; TEST dates after its training cutoff are the cleanest."]
    (rep / "summary.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
