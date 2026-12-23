"""Part L: score the pre-registered Kronos rank-information test (zero tokens).

Pre-registration: docs/plan/2026-12-08_decision_autopsy_plan.md, Part L (locked
2026-12-11 before any Part L forecast). Forecast journals: logs/kronos_rank/.

Primary (W2 = weekly 2025-09-01..2026-05-25, 24 tickers): pooled Spearman rank
correlation between Kronos `swing_horizon_pct` and the realised 5-bar return,
95% CI from 2,000 resamples of whole dates (seed 0). Success = lower bound > 0.

Run:  python scripts/diagnostics/kronos_rank_report.py            # Part L
      python scripts/diagnostics/kronos_rank_report.py --selftest # same code on the 286 exploratory forecasts
Output: reports/kronos_rank/summary.{md,json}
"""
from __future__ import annotations

import glob
import json
import pickle
import sys
from math import comb
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from signal_panel_build import features  # noqa: E402

OUT = REPO / "reports" / "kronos_rank"
OLD = ["MSFT", "GOOGL", "AAPL", "META", "COST", "AVGO", "NFLX", "SMCI", "RKLB", "CRWD", "AMZN"]
NEW = ["ABBV", "ABT", "ACN", "ADBE", "AMAT", "AMD", "AMGN", "AMT", "ANET", "AXP", "BA", "BAC", "BKNG"]
W2 = ("2025-09-01", "2026-05-25")
W1 = ("2026-06-01", "2026-11-23")
SIMPLE = {"rsi14": "RSI(14)", "z20": "z-score vs 20-day mean", "d_ma64": "distance from 64-bar mean", "r5": "5-day return"}
N_BOOT = 2000


def load_rows(px: dict, selftest: bool) -> pd.DataFrame:
    rows = []
    if selftest:
        k = pd.read_csv(REPO / "reports" / "signal_census" / "kronos_all_forecasts.csv")
        k["sigma"] = np.nan
        src = [(r.ticker, r.date, r.kronos_pct, np.nan, None) for r in k.itertuples()]
    else:
        src = []
        for p in sorted(glob.glob(str(REPO / "logs" / "kronos_rank" / "*" / "*.json"))):
            r = json.loads(Path(p).read_text(encoding="utf-8"))
            kt = r.get("tier") or {}
            src.append((r["ticker"], r["date"], r["kronos_forecast"]["swing_horizon_pct"], kt.get("z", np.nan), r["kronos_forecast"]))
    feats = {}
    for t, d, pct, z, fc in src:
        if t not in feats:
            c = px[t]["Adj Close"]
            f = features(px[t], px["SPY"])
            f["d_ma64"] = (c / c.rolling(64).mean() - 1) * 100
            feats[t] = (c, f)
        c, f = feats[t]
        pos = c.index.searchsorted(pd.Timestamp(d), side="right") - 1
        fr = f.iloc[pos]
        row = {"ticker": t, "date": pd.Timestamp(d), "kronos": float(pct),
               "fwd5": (c.iloc[pos + 5] / c.iloc[pos] - 1) * 100 if pos + 5 < len(c) else np.nan,
               "fwd21": (c.iloc[pos + 21] / c.iloc[pos] - 1) * 100 if pos + 21 < len(c) else np.nan,
               "z": float(z) if z is not None and np.isfinite(z) else float(pct) / fr["sigma5"]}
        if fc is not None:                     # alternative horizons from the journalled mean path (exploratory only)
            mp, last = np.array(fc["mean_forecast"]), fc["last_input_close"]
            row.update({"k_bar5": (mp[4] / last - 1) * 100, "k_bar10": (mp[-1] / last - 1) * 100, "k_short": fc.get("short_horizon_pct"),
                        "k_unc": fc.get("avg_uncertainty_normalized"), "n_samples": fc.get("n_samples")})
        for s in SIMPLE:
            row[s] = fr[s]
        rows.append(row)
    return pd.DataFrame(rows)


def rho(df: pd.DataFrame, a: str, b: str) -> float:
    x = df[[a, b]].dropna()
    return float(stats.spearmanr(x[a], x[b])[0]) if len(x) > 5 and x[a].nunique() > 1 else float("nan")


def boot(df: pd.DataFrame, fn, seed: int = 0) -> list[float]:
    """Percentile CI with whole dates resampled (same-week stocks stay together)."""
    rng = np.random.default_rng(seed)
    dates = df["date"].unique()
    groups = {d: g for d, g in df.groupby("date")}
    vals = [fn(pd.concat([groups[d] for d in rng.choice(dates, len(dates), replace=True)], ignore_index=True)) for _ in range(N_BOOT)]
    return [float(np.nanpercentile(vals, 2.5)), float(np.nanpercentile(vals, 97.5))]


def binom_two_sided(k: int, n: int) -> float:
    if n == 0:
        return 1.0
    pk = comb(n, k)
    return min(1.0, sum(comb(n, i) for i in range(n + 1) if comb(n, i) <= pk) / 2 ** n)


def partial(df: pd.DataFrame, a: str, b: str, ctrl: list[str]) -> tuple[float, float]:
    x = df[[a, b] + ctrl].dropna().rank()
    A = np.c_[np.ones(len(x)), x[ctrl].to_numpy()]
    res = lambda y: y - A @ np.linalg.lstsq(A, y, rcond=None)[0]
    r, p = stats.pearsonr(res(x[a].to_numpy()), res(x[b].to_numpy()))
    return float(r), float(p)


def block(df: pd.DataFrame, title: str, L: list, primary: bool = False) -> dict:
    df = df.dropna(subset=["kronos", "fwd5"]).copy()
    out = {"n": int(len(df)), "tickers": int(df.ticker.nunique()), "dates": int(df.date.nunique())}
    L += [f"## {title}", "", f"n = {len(df)} forecasts, {df.ticker.nunique()} tickers, {df.date.nunique()} weekly dates "
          f"({df.date.min().date()} to {df.date.max().date()}). Mean realised next-week return {df.fwd5.mean():+.2f}%, share of weeks up {100 * (df.fwd5 > 0).mean():.0f}%, "
          f"share of forecasts negative {100 * (df.kronos < 0).mean():.0f}%.", ""]
    r, ci = rho(df, "kronos", "fwd5"), boot(df, lambda g: rho(g, "kronos", "fwd5"))
    out["pooled"] = {"rho": r, "ci95": ci, "p_naive": float(stats.spearmanr(df.kronos, df.fwd5)[1])}
    if primary:
        out["success"] = bool(ci[0] > 0)
        L += [f"**PRIMARY. Pooled rank correlation, forecast vs realised next-week return: {r:+.3f}, 95% CI [{ci[0]:+.3f}, {ci[1]:+.3f}] (dates resampled).** "
              f"Pre-registered success (lower bound above 0): **{'YES' if ci[0] > 0 else 'NO'}**.", ""]
    else:
        L += [f"Pooled rank correlation, forecast vs realised next-week return: **{r:+.3f}**, 95% CI [{ci[0]:+.3f}, {ci[1]:+.3f}] (dates resampled).", ""]
    # 1-2: decomposition
    ic = df.groupby("date").apply(lambda g: rho(g, "kronos", "fwd5") if len(g) >= 8 else np.nan).dropna()
    t_ic = float(ic.mean() / (ic.std(ddof=1) / np.sqrt(len(ic)))) if len(ic) > 2 else float("nan")
    dd = df.copy()
    for c in ("kronos", "fwd5"):
        dd[c + "_dd"] = dd[c] - dd.groupby("ticker")[c].transform("mean") - dd.groupby("date")[c].transform("mean") + dd[c].mean()
    r_dd, ci_dd = rho(dd, "kronos_dd", "fwd5_dd"), boot(dd, lambda g: rho(g, "kronos_dd", "fwd5_dd"))
    dm = df.groupby("date")[["kronos", "fwd5"]].mean()
    r_ts, p_ts = stats.spearmanr(dm.kronos, dm.fwd5)
    out["decomp"] = {"cs_ic": float(ic.mean()), "cs_t": t_ic, "cs_pos": float((ic > 0).mean()), "dd_rho": r_dd, "dd_ci": ci_dd, "ts_rho": float(r_ts), "ts_p": float(p_ts)}
    L += [f"- Ranking stocks within a week: mean per-date rank IC {ic.mean():+.3f}, t = {t_ic:.2f} over {len(ic)} dates, positive on {100 * (ic > 0).mean():.0f}% of dates.",
          f"- After removing ticker and date means: {r_dd:+.3f} [{ci_dd[0]:+.3f}, {ci_dd[1]:+.3f}].",
          f"- Timing the group (date-average forecast vs date-average return): {r_ts:+.3f} (p = {p_ts:.3f}, n = {len(dm)} dates).",
          f"- Against the 21-bar return: {rho(df, 'kronos', 'fwd21'):+.3f} " + (lambda c: f"[{c[0]:+.3f}, {c[1]:+.3f}]")(boot(df.dropna(subset=['fwd21']), lambda g: rho(g, 'kronos', 'fwd21'))) + ".", ""]
    # 3: quintiles
    df["q"] = pd.qcut(df["z"], 5, labels=["Q1 most bearish", "Q2", "Q3", "Q4", "Q5 most bullish"])
    L += ["| Forecast quintile (by z) | n | mean z | mean next-1w % | share up | share >= +2% | share <= -2% |", "|---|---:|---:|---:|---:|---:|---:|"]
    out["quintiles"] = {}
    for q, g in df.groupby("q", observed=True):
        out["quintiles"][str(q)] = {"n": int(len(g)), "z": float(g.z.mean()), "mean": float(g.fwd5.mean()), "up": float((g.fwd5 > 0).mean())}
        L.append(f"| {q} | {len(g)} | {g.z.mean():+.2f} | {g.fwd5.mean():+.2f} | {100 * (g.fwd5 > 0).mean():.0f}% | {100 * (g.fwd5 >= 2).mean():.0f}% | {100 * (g.fwd5 <= -2).mean():.0f}% |")
    spread = lambda g: g[g.z >= g.z.quantile(0.8)].fwd5.mean() - g[g.z <= g.z.quantile(0.2)].fwd5.mean()
    sp, sp_ci = float(spread(df)), boot(df, spread)
    out["q5_q1"] = {"spread": sp, "ci95": sp_ci}
    L += ["", f"Top minus bottom quintile: {sp:+.2f} pts, 95% CI [{sp_ci[0]:+.2f}, {sp_ci[1]:+.2f}].", ""]
    # 4: fixed rule z >= +0.5 long, z <= -0.5 short
    tr = df[df.z.abs() >= 0.5].copy()
    sgn = np.sign(tr.z)
    k, n = int((sgn == np.sign(tr.fwd5)).sum()), int(len(tr))
    hit_ci = boot(tr, lambda g: float((np.sign(g.z) == np.sign(g.fwd5)).mean())) if n > 20 else [np.nan, np.nan]
    ret_ci = boot(tr, lambda g: float((np.sign(g.z) * g.fwd5).mean())) if n > 20 else [np.nan, np.nan]
    longs, shorts = tr[tr.z > 0], tr[tr.z < 0]
    out["rule05"] = {"n": n, "hit": k / n if n else np.nan, "hit_ci": hit_ci, "p_binom": binom_two_sided(k, n), "mean_signed_ret": float((sgn * tr.fwd5).mean()),
                     "ret_ci": ret_ci, "n_long": int(len(longs)), "n_short": int(len(shorts)),
                     "long_hit": float((longs.fwd5 > 0).mean()) if len(longs) else np.nan, "short_hit": float((shorts.fwd5 < 0).mean()) if len(shorts) else np.nan,
                     "long_ret": float(longs.fwd5.mean()) if len(longs) else np.nan, "short_ret": float(-shorts.fwd5.mean()) if len(shorts) else np.nan}
    L += [f"Fixed rule (long if z >= +0.5, short if z <= -0.5): {n} trades of {len(df)} ({100 * n / len(df):.0f}%). Direction right {k}/{n} = {100 * k / max(n, 1):.1f}% "
          f"[{100 * hit_ci[0]:.1f}, {100 * hit_ci[1]:.1f}] (binomial p = {binom_two_sided(k, n):.3f}); mean signed return {out['rule05']['mean_signed_ret']:+.2f}% per trade "
          f"[{ret_ci[0]:+.2f}, {ret_ci[1]:+.2f}], gross.",
          f"- Longs: {len(longs)}, right {100 * out['rule05']['long_hit']:.0f}%, mean {out['rule05']['long_ret']:+.2f}%. Shorts: {len(shorts)}, right {100 * out['rule05']['short_hit']:.0f}%, mean {out['rule05']['short_ret']:+.2f}%.", ""]
    # 5: weekly books
    def book(g: pd.DataFrame) -> pd.Series:
        rk = g.kronos.rank()
        n3 = max(len(g) // 3, 1)
        top, bot = g[rk > len(g) - n3], g[rk <= n3]
        return pd.Series({"ls": top.fwd5.mean() - bot.fwd5.mean(), "sign": (np.sign(g.kronos) * g.fwd5).mean(), "long_all": g.fwd5.mean()})
    wk = df.groupby("date").apply(book)
    out["books"] = {}
    L += ["| Weekly book (gross, no costs) | mean weekly % | t | weeks > 0 |", "|---|---:|---:|---:|"]
    for col, name in (("ls", "long top third / short bottom third by forecast"), ("sign", "long if forecast up, short if down"), ("long_all", "hold every stock long (benchmark)")):
        s = wk[col].dropna()
        t = float(s.mean() / (s.std(ddof=1) / np.sqrt(len(s))))
        out["books"][col] = {"mean": float(s.mean()), "t": t, "pos": float((s > 0).mean()), "n_weeks": int(len(s))}
        L.append(f"| {name} | {s.mean():+.2f} | {t:.2f} | {100 * (s > 0).mean():.0f}% |")
    # 6: against simple reversal features
    L += ["", "| Compared with (negated, so positive = reversal works) | its rank corr. with next 1w | its rank corr. with Kronos | Kronos given it (partial) | it given Kronos (partial) |", "|---|---:|---:|---:|---:|"]
    out["simple"] = {}
    for s, name in SIMPLE.items():
        df["neg_" + s] = -df[s]
        a, b = rho(df, "neg_" + s, "fwd5"), rho(df, "neg_" + s, "kronos")
        pk, _ = partial(df, "kronos", "fwd5", ["neg_" + s])
        ps, _ = partial(df, "neg_" + s, "fwd5", ["kronos"])
        out["simple"][s] = {"rho_fwd": a, "rho_kronos": b, "kronos_given": pk, "it_given_kronos": ps}
        L.append(f"| {name} | {a:+.3f} | {b:+.3f} | {pk:+.3f} | {ps:+.3f} |")
    pk_all, pp_all = partial(df, "kronos", "fwd5", ["neg_" + s for s in SIMPLE])
    out["simple"]["kronos_given_all4"] = {"rho": pk_all, "p_naive": pp_all}
    L += ["", f"Kronos after removing all four simple features: partial rank correlation {pk_all:+.3f} (naive p = {pp_all:.4f}).", ""]
    # 9: desk metric for continuity
    act = np.where(df.z >= 0.5, "buy", np.where(df.z <= -0.5, "sell", "hold"))
    ok = np.where(act == "buy", df.fwd5 >= 2, np.where(act == "sell", df.fwd5 <= -2, df.fwd5.abs() < 5))
    hold_ok = (df.fwd5.abs() < 5).to_numpy()
    out["desk"] = {"rule_acc": float(ok.mean()), "hold_acc": float(hold_ok.mean()), "dir_oracle_always_trades": float((df.fwd5.abs() >= 2).mean())}
    L += [f"Desk soft accuracy of the fixed rule: {100 * ok.mean():.0f}% against {100 * hold_ok.mean():.0f}% for always-HOLD "
          f"(a forecaster who knew every sign and always traded would score {100 * (df.fwd5.abs() >= 2).mean():.0f}%).", ""]
    return out


def gate_block(df: pd.DataFrame, ml: pd.DataFrame, title: str, L: list, q: float = 0.55) -> dict:
    """Addendum G (plan file): trade Kronos's sign only where a trade's expected score beats HOLD's."""
    ns = lambda x: x.assign(date=x["date"].astype("datetime64[ns]")).sort_values("date")     # merge_asof needs one datetime unit
    d = ns(df.dropna(subset=["kronos", "fwd5"]))
    m = pd.merge_asof(d, ns(ml[["ticker", "date", "p_up", "p_dn", "p_big", "r"]]), on="date", by="ticker",
                      direction="backward", tolerance=pd.Timedelta(days=6)).dropna(subset=["p_big"]).reset_index(drop=True)
    assert (m.r - m.fwd5).abs().median() < 0.05, "move-size model row does not match the forecast row"
    r = m.fwd5.to_numpy()
    gate = (q * (m.p_up + m.p_dn) > 1 - m.p_big).to_numpy()
    k = np.sign(m.kronos.to_numpy())
    acts = {"G: Kronos sign inside the gate": np.where(gate, k, 0), "G+: also |z| >= 0.5": np.where(gate & (m.z.abs() >= 0.5).to_numpy(), k, 0),
            "control: always BUY inside the gate": np.where(gate, 1, 0), "control: always SELL inside the gate": np.where(gate, -1, 0),
            "control: model's own direction inside the gate": np.where(gate, np.where(m.p_up > m.p_dn, 1, -1), 0)}
    soft = lambda a: np.where(a > 0, r >= 2, np.where(a < 0, r <= -2, np.abs(r) < 5)).astype(float)
    hold = (np.abs(r) < 5).astype(float)
    out = {"n": int(len(m)), "n_unmatched": int(len(d) - len(m)), "gate_share": float(gate.mean()), "hold_acc": float(hold.mean()), "hold_acc_in_gate": float(hold[gate].mean()) if gate.any() else None}
    L += [f"## {title}", "", f"n = {len(m)} forecasts with a move-size probability ({len(d) - len(m)} unmatched). The gate opens on {100 * gate.mean():.0f}% of rows; "
          f"always-HOLD scores {100 * hold.mean():.1f}% on all rows and " + (f"{100 * hold[gate].mean():.1f}%" if gate.any() else "n/a") + " inside the gate.", "",
          "| Policy | desk soft accuracy | minus always-HOLD, pts [95% CI] | trades | direction right | scored correct on trades | mean signed return % |", "|---|---:|---|---:|---:|---:|---:|"]
    sc = {}
    for name, a in acts.items():
        m["_d"] = sc[name] = soft(a) - hold
        ci = boot(m, lambda g: float(g["_d"].mean()))
        tr = a != 0
        o = {"acc": float(soft(a).mean()), "diff": float(m["_d"].mean()), "ci95": ci, "trades": int(tr.sum()),
             "dir_right": float((np.sign(r[tr]) == a[tr]).mean()) if tr.any() else None, "trade_correct": float(soft(a)[tr].mean()) if tr.any() else None,
             "mean_signed": float((a[tr] * r[tr]).mean()) if tr.any() else None}
        out[name] = o
        L.append(f"| {name} | {100 * o['acc']:.1f}% | {100 * o['diff']:+.1f} [{100 * ci[0]:+.1f}, {100 * ci[1]:+.1f}] | {o['trades']} | " +
                 (f"{100 * o['dir_right']:.0f}% | {100 * o['trade_correct']:.0f}% | {o['mean_signed']:+.2f} |" if tr.any() else "- | - | - |"))
    L.append("")
    g = "G: Kronos sign inside the gate"
    for c in [n for n in acts if n.startswith("control")]:
        m["_d"] = sc[g] - sc[c]
        ci = boot(m, lambda x: float(x["_d"].mean()))
        out[f"G minus {c}"] = {"diff": float(m["_d"].mean()), "ci95": ci}
        L.append(f"- G minus '{c[9:]}': {100 * m['_d'].mean():+.1f} pts [{100 * ci[0]:+.1f}, {100 * ci[1]:+.1f}].")
    L.append("")
    return out


def main() -> None:
    selftest = "--selftest" in sys.argv
    px = pickle.load(open(REPO / "data" / "cache" / "signal_panel" / "prices.pkl", "rb"))   # local cache built by signal_panel_build.py
    df = load_rows(px, selftest)
    ml = pickle.load(open(REPO / "data" / "cache" / "signal_panel" / "ml_oos.pkl", "rb"))["1w"]   # local cache written by signal_ml.py
    res, L = {}, []
    if selftest:
        L += ["# SELF-TEST on the 286 exploratory forecasts (not Part L)", ""]
        res["selftest"] = block(df, "Exploratory set (already seen)", L, primary=True)
        res["selftest_gate"] = gate_block(df, ml, "Addendum G on the exploratory set (already seen)", L)
        name = "selftest"
    else:
        w2 = df[df.date.between(*W2)]
        w1 = df[df.date.between(*W1)]
        exp = 39 * 24
        if len(w2) < exp and "--partial" not in sys.argv:
            sys.exit(f"W2 has {len(w2)} of {exp} forecasts: not scoring a partial primary set (pass --partial to override)")
        if len(w1) < 26 * 13:
            print(f"W1-new has {len(w1)} of {26 * 13} forecasts: left out until complete")
            w1 = w1.iloc[:0]
        L += ["# Part L: Kronos rank information, confirmatory test (pre-registered 2026-12-11)", "",
              f"Forecast journals: `logs/kronos_rank/` ({len(df)} forecasts). Kronos-base, the desk's own call (64-bar context, 5 samples, pred_len 10). "
              "The forecast used is `swing_horizon_pct`: the mean forecast close over bars 5-10, as a % of the last close. Zero LLM tokens. "
              f"W2 has {len(w2)} of the {exp} planned forecasts" + ("." if len(w2) == exp else " (INCOMPLETE: see note)."), ""]
        if "n_samples" in df:
            L += [f"Samples per forecast: {df.n_samples.value_counts().sort_index().to_dict()} (5 requested)." , ""]
        res["W2_all"] = block(w2, "W2 primary: 2025-09-01 to 2026-05-25, all 24 tickers (new dates, rising market)", L, primary=True)
        res["W2_old11"] = block(w2[w2.ticker.isin(OLD)], "W2, the 11 tickers of the exploratory set (new dates only)", L)
        res["W2_new13"] = block(w2[w2.ticker.isin(NEW)], "W2, the 13 new tickers (new dates and new stocks)", L)
        if len(w1) > 50:
            res["W1_new13"] = block(w1[w1.ticker.isin(NEW)], "W1-new: 2026-06-01 to 2026-11-23, the 13 new tickers (same window as the lead, unseen stocks)", L)
        L += ["# Addendum G: move-size gate with Kronos direction (exploratory; written into the plan before unblinding)", ""]
        res["gate_W2"] = gate_block(w2, ml, "Addendum G on W2 (24 tickers, new dates)", L)
        if len(w1) > 50:
            res["gate_W1_new13"] = gate_block(w1[w1.ticker.isin(NEW)], ml, "Addendum G on W1-new (13 unseen tickers)", L)
        # exploratory extras, labelled as such
        if "k_bar5" in df:
            L += ["## Exploratory extras (NOT pre-registered)", "",
                  "| Alternative reading of the same journalled forecast path (W2, 24 tickers) | rank corr. with next 1w | with next 1m |", "|---|---:|---:|"]
            res["extras"] = {}
            for c, name_ in (("kronos", "swing_horizon_pct (pre-registered)"), ("k_bar5", "forecast close at bar 5"), ("k_bar10", "forecast close at bar 10"), ("k_short", "short_horizon_pct (bars 1-3)")):
                res["extras"][c] = {"fwd5": rho(w2, c, "fwd5"), "fwd21": rho(w2, c, "fwd21")}
                L.append(f"| {name_} | {rho(w2, c, 'fwd5'):+.3f} | {rho(w2, c, 'fwd21'):+.3f} |")
            L.append("")
        if "n_samples" in df and (w2.n_samples < 5).any():
            full = w2[w2.n_samples == 5]
            r5, c5 = rho(full, "kronos", "fwd5"), boot(full, lambda g: rho(g, "kronos", "fwd5"))
            res["five_samples_only"] = {"n": int(len(full)), "rho": r5, "ci95": c5}
            L += [f"Sensitivity (not pre-registered): {len(w2) - len(full)} W2 forecasts were built from fewer than 5 samples because the tunnel dropped calls. "
                  f"Without them the pooled rank correlation is {r5:+.3f} [{c5[0]:+.3f}, {c5[1]:+.3f}] (n = {len(full)}).", ""]
        name = "summary"
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (OUT / f"{name}.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
