"""Is there rank information in the journalled Kronos forecasts?  (zero tokens)

EXPLORATORY. Parts I-K of the autopsy plan scored Kronos only through a
thresholded rule against always-HOLD accuracy. This script looks at the
continuous forecast instead: does a more positive 5-day forecast go with a
more positive realised 5-day return?  It was written AFTER those tests failed,
so nothing here is confirmatory - it defines what a confirmatory test should be.

Inputs : reports/signal_census/kronos_all_forecasts.csv (286 forecasts: Part K
         7 megacaps + legacy-arm journals of SMCI/RKLB/CRWD/AMZN, weekly
         2026-06-01..2026-11-23), data/cache/signal_panel/prices.pkl
Output : reports/signal_census/kronos_ic.{md,json}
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
sys.path.insert(0, str(Path(__file__).resolve().parent))
from signal_panel_build import features  # noqa: E402

OUT = REPO / "reports" / "signal_census"
RNG = np.random.default_rng(0)
SIMPLE = ["r1", "r5", "r10", "r21", "z20", "rsi2", "rsi14", "bb_pctb", "stoch_k", "d_sma20", "id5", "on5"]


def boot_by_date(df: pd.DataFrame, fn, n: int = 2000) -> list[float]:
    """Percentile CI resampling whole dates, so same-week stocks stay together."""
    dates = df["date"].unique()
    groups = {d: g for d, g in df.groupby("date")}
    vals = []
    for _ in range(n):
        pick = RNG.choice(dates, size=len(dates), replace=True)
        vals.append(fn(pd.concat([groups[d] for d in pick], ignore_index=True)))
    return [float(np.nanpercentile(vals, 2.5)), float(np.nanpercentile(vals, 97.5))]


def rho(df: pd.DataFrame, a: str, b: str) -> float:
    x = df[[a, b]].dropna()
    return float(stats.spearmanr(x[a], x[b])[0]) if len(x) > 5 else float("nan")


def main() -> None:
    px = pickle.load(open(REPO / "data" / "cache" / "signal_panel" / "prices.pkl", "rb"))
    k = pd.read_csv(OUT / "kronos_all_forecasts.csv", parse_dates=["date"])
    feats = []
    for t in k["ticker"].unique():
        f = features(px[t], px["SPY"])
        f.insert(0, "ticker", t)
        feats.append(f.rename_axis("date").reset_index())
    df = k.merge(pd.concat(feats), on=["ticker", "date"], how="left", suffixes=("", "_f"))
    df["z"] = df["kronos_pct"] / df["sigma5"]
    df["fwdx5"] = df["fwdx_1w"]
    res, L = {}, []
    L += ["# Kronos forecast: rank information (EXPLORATORY, zero tokens)", "",
          f"n = {len(df)} forecasts, {df.ticker.nunique()} tickers, {df.date.nunique()} weekly dates "
          f"({df.date.min().date()} to {df.date.max().date()}). Kronos-base, 5-day forecast, as journalled. "
          "Written after Parts I-K; nothing here is a confirmatory result.", ""]

    # 1. pooled rank correlation, date-block bootstrap
    L += ["## 1. Pooled rank correlation with the realised move", "",
          "| Target | Spearman rho | 95% CI (dates resampled) | naive p | n |", "|---|---:|---|---:|---:|"]
    for tgt, name in (("fwd5", "next 1w return"), ("fwdx5", "next 1w return minus SPY"), ("fwd21", "next 1m return"), ("past5", "PAST 1w return")):
        x = df[["date", "kronos_pct", tgt]].dropna()
        r, p = stats.spearmanr(x.kronos_pct, x[tgt])
        ci = boot_by_date(x, lambda g: rho(g, "kronos_pct", tgt))
        res[f"pooled_{tgt}"] = {"rho": float(r), "ci95": ci, "p_naive": float(p), "n": int(len(x))}
        L.append(f"| {name} | {r:+.3f} | [{ci[0]:+.3f}, {ci[1]:+.3f}] | {p:.4f} | {len(x)} |")

    # 2. split by source set and by ticker
    L += ["", "## 2. By sample and by ticker (next 1w)", "", "| Sample | n | rho | sign-hit |", "|---|---:|---:|---:|"]
    for name, s in [("Part K megacaps (pre-registered unseen tickers)", df[df.set == "K"]), ("Legacy journals (SMCI, RKLB, CRWD, AMZN)", df[df.set == "L"])] + \
                   [(t, s) for t, s in df.groupby("ticker")]:
        x = s[["kronos_pct", "fwd5"]].dropna()
        hit = float((np.sign(x.kronos_pct) == np.sign(x.fwd5)).mean())
        L.append(f"| {name} | {len(x)} | {rho(x, 'kronos_pct', 'fwd5'):+.3f} | {100 * hit:.1f}% |")
        res[f"by_{name}"] = {"n": int(len(x)), "rho": rho(x, "kronos_pct", "fwd5"), "sign_hit": hit}
    pos = sum(1 for t, s in df.groupby("ticker") if rho(s, "kronos_pct", "fwd5") > 0)
    L.append(f"\nPositive in {pos} of {df.ticker.nunique()} tickers.")

    # 3. cross-sectional vs time-series decomposition
    ic = df.groupby("date").apply(lambda g: rho(g, "kronos_pct", "fwd5") if len(g) >= 6 else np.nan).dropna()
    t_ic = float(ic.mean() / (ic.std(ddof=1) / np.sqrt(len(ic))))
    dm = df.groupby("date")[["kronos_pct", "fwd5"]].mean()
    r_ts, p_ts = stats.spearmanr(dm.kronos_pct, dm.fwd5)
    wt = df.copy()
    wt["k_d"] = wt.kronos_pct - wt.groupby("ticker").kronos_pct.transform("mean")
    wt["f_d"] = wt.fwd5 - wt.groupby("ticker").fwd5.transform("mean")
    r_w = rho(wt, "k_d", "f_d")
    ci_w = boot_by_date(wt, lambda g: rho(g, "k_d", "f_d"))
    res["decomp"] = {"cs_ic_mean": float(ic.mean()), "cs_ic_t": t_ic, "cs_ic_pos_share": float((ic > 0).mean()), "n_dates": int(len(ic)),
                     "ts_rho_date_means": float(r_ts), "ts_p": float(p_ts), "within_ticker_rho": r_w, "within_ticker_ci": ci_w}
    L += ["", "## 3. Which part carries it?", "",
          f"- **Cross-section (ranking stocks within a week):** mean per-date rank IC {ic.mean():+.3f}, t = {t_ic:.2f} over {len(ic)} dates, positive on {100 * (ic > 0).mean():.0f}% of dates.",
          f"- **Time series (timing the group):** date-average forecast vs date-average return, rho {r_ts:+.3f} (p = {p_ts:.3f}, n = {len(dm)} dates).",
          f"- **Within ticker (each stock against its own mean):** rho {r_w:+.3f}, 95% CI [{ci_w[0]:+.3f}, {ci_w[1]:+.3f}]."]

    # 4. buckets by z
    df["bucket"] = pd.qcut(df["z"], 5, labels=["Q1 most bearish", "Q2", "Q3", "Q4", "Q5 most bullish"])
    L += ["", "## 4. Forecast size (z = forecast / stock's normal 5-day move) vs outcome", "",
          "| Kronos z quintile | n | mean z | mean next-1w % | median | share up | share >= +2% | share <= -2% |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    bk = {}
    for b, g in df.groupby("bucket", observed=True):
        bk[str(b)] = {"n": int(len(g)), "mean_z": float(g.z.mean()), "mean_fwd5": float(g.fwd5.mean()), "up": float((g.fwd5 > 0).mean())}
        L.append(f"| {b} | {len(g)} | {g.z.mean():+.2f} | {g.fwd5.mean():+.2f} | {g.fwd5.median():+.2f} | {100 * (g.fwd5 > 0).mean():.0f}% | {100 * (g.fwd5 >= 2).mean():.0f}% | {100 * (g.fwd5 <= -2).mean():.0f}% |")
    res["quintiles"] = bk
    spread = lambda g: g[g.z >= g.z.quantile(0.8)].fwd5.mean() - g[g.z <= g.z.quantile(0.2)].fwd5.mean()
    sp, sp_ci = float(spread(df)), boot_by_date(df, spread)
    res["q5_minus_q1"] = {"spread_pct": sp, "ci95": sp_ci}
    L.append(f"\nQ5 minus Q1 mean next-week return: {sp:+.2f} pts, 95% CI [{sp_ci[0]:+.2f}, {sp_ci[1]:+.2f}] (dates resampled).")

    # 5. a weekly long-short book
    def book(g: pd.DataFrame) -> pd.Series:
        g = g.dropna(subset=["kronos_pct", "fwd5"])
        r = g.kronos_pct.rank()
        n3 = max(len(g) // 3, 1)
        top, bot = g[r > len(g) - n3], g[r <= n3]
        return pd.Series({"ls_tercile": top.fwd5.mean() - bot.fwd5.mean(), "long_top": top.fwd5.mean(), "short_bot": -bot.fwd5.mean(),
                          "sign_book": (np.sign(g.kronos_pct) * g.fwd5).mean(), "equal_weight_long": g.fwd5.mean()})
    wk = df.groupby("date").apply(book)
    L += ["", "## 5. If the forecast were traded as a weekly book (no costs, 26 weeks: PRELIMINARY)", "",
          "| Book | mean weekly % | t | weeks > 0 | annualised Sharpe |", "|---|---:|---:|---:|---:|"]
    bks = {}
    for col, name in (("ls_tercile", "long top third / short bottom third by forecast"), ("sign_book", "long if forecast up, short if down (equal weight)"),
                      ("long_top", "long top third only"), ("short_bot", "short bottom third only"), ("equal_weight_long", "hold all 11 long (benchmark)")):
        s = wk[col].dropna()
        t = float(s.mean() / (s.std(ddof=1) / np.sqrt(len(s))))
        bks[col] = {"mean": float(s.mean()), "t": t, "pos": float((s > 0).mean()), "sharpe": float(s.mean() / s.std(ddof=1) * np.sqrt(52))}
        L.append(f"| {name} | {s.mean():+.2f} | {t:.2f} | {100 * (s > 0).mean():.0f}% | {bks[col]['sharpe']:.1f} |")
    res["books"] = bks

    # 6. is it just reversal?
    L += ["", "## 6. Is Kronos just 'last week reverses'?", "",
          "| Simple feature (same 286 rows) | rho with next 1w | rho with Kronos forecast |", "|---|---:|---:|"]
    simp = {}
    for c in SIMPLE:
        a, b = rho(df, c, "fwd5"), rho(df, c, "kronos_pct")
        simp[c] = {"rho_fwd5": a, "rho_kronos": b}
        L.append(f"| {c} | {a:+.3f} | {b:+.3f} |")
    X = df[SIMPLE + ["kronos_pct", "fwd5"]].dropna().rank()
    A = np.c_[np.ones(len(X)), X[SIMPLE].to_numpy()]
    fit = lambda y: y - A @ np.linalg.lstsq(A, y, rcond=None)[0]
    r2 = 1 - fit(X.kronos_pct.to_numpy()).var() / X.kronos_pct.to_numpy().var()
    pr, pp = stats.pearsonr(fit(X.kronos_pct.to_numpy()), fit(X.fwd5.to_numpy()))
    r2f = 1 - fit(X.fwd5.to_numpy()).var() / X.fwd5.to_numpy().var()
    res["reversal"] = {"simple": simp, "kronos_r2_from_simple": float(r2), "partial_rho": float(pr), "partial_p": float(pp), "fwd_r2_from_simple_insample": float(r2f)}
    L += ["", f"- The 12 simple price features together explain {100 * r2:.0f}% of the variance of the Kronos forecast's rank (in-sample OLS on ranks).",
          f"- Partial rank correlation of Kronos with next-1w return after removing all 12: {pr:+.3f} (naive p = {pp:.4f}).",
          f"- For scale: the same 12 features fitted directly to the next-1w rank reach in-sample R2 = {100 * r2f:.1f}% (an over-fitted upper bound, 12 parameters on {len(X)} rows)."]

    # 7. desk-metric view
    L += ["", "## 7. Why the tier rule still lost to always-HOLD", ""]
    strong = df[df.z.abs() >= 0.75]
    act = np.where(df.z >= 0.75, "buy", np.where(df.z <= -0.75, "sell", "hold"))
    ok = np.where(act == "buy", df.fwd5 >= 2, np.where(act == "sell", df.fwd5 <= -2, df.fwd5.abs() < 5))
    hold_ok = df.fwd5.abs() < 5
    hit = float((np.sign(strong.z) == np.sign(strong.fwd5)).mean())
    need = float(hold_ok[df.z.abs() >= 0.75].mean())
    got = float(ok[df.z.abs() >= 0.75].mean())
    res["desk_view"] = {"n_strong": int(len(strong)), "strong_sign_hit": hit, "strong_trade_soft_ok": got, "hold_soft_ok_same_rows": need,
                        "rule_acc": float(ok.mean()), "hold_acc": float(hold_ok.mean())}
    L += [f"- Strong tier (|z| >= 0.75): n = {len(strong)}, direction right {100 * hit:.0f}%.",
          f"- On those same rows a trade is scored correct only if the move reaches 2% the right way: {100 * got:.0f}%. HOLD on those rows is scored correct whenever the move stays inside 5%: {100 * need:.0f}%.",
          f"- All rows: tier rule {100 * ok.mean():.0f}% vs always-HOLD {100 * hold_ok.mean():.0f}% (soft accuracy)."]
    (OUT / "kronos_ic.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (OUT / "kronos_ic.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
