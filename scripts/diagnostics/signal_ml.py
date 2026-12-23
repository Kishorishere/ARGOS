"""Walk-forward combiner: what do all the zero-LLM signals add up to out-of-sample?

For each test year Y (2016..2026) a LightGBM model is fitted on every stock-week
before Y (minus a buffer the length of the horizon) and scored on year Y. Fixed
hyper-parameters, no tuning, no feature selection: the point is an honest
ceiling for "weights learned from data" on this evidence, not a product.

Targets per horizon (1w bands 2%/5%, 1m bands 4%/10% = the desk profile):
  dir   next return > 0                  (direction)
  up    next return >= +band             (a BUY would be scored correct)
  dn    next return <= -band             (a SELL would be scored correct)
  big   |next return| >= critical        (HOLD would be scored WRONG)

Policies scored out-of-sample on the desk metric (soft):
  max-prob  act = argmax{ BUY: p_up, SELL: p_dn, HOLD: 1 - p_big }   (no threshold)
  always-HOLD / always-BUY

Output: reports/signal_census/ml.{md,json}, data/cache/signal_panel/ml_oos.pkl
"""
from __future__ import annotations

import json
import pickle
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parent))
from signal_census import DESK11, EVENT, H, MARKET, PANEL, PRICE, OUT, block_counts, load  # noqa: E402

warnings.filterwarnings("ignore")
FEATS = PRICE + MARKET + ["last_ear", "sur_clip", "bars_since_earn", "bars_to_earn", "grade_net5", "grade_net21", "pt_rev5", "pt_rev21"]
YEARS = list(range(2016, 2027))
PARAMS = dict(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=300, subsample=0.7, subsample_freq=1,
              colsample_bytree=0.7, reg_lambda=5.0, verbose=-1, n_jobs=3, random_state=0)
BUF = {"1w": 7, "1m": 31}                    # calendar days between the last training label and the test year
PARTL = DESK11 + ["ABBV", "ABT", "ACN", "ADBE", "AMAT", "AMD", "AMGN", "AMT", "ANET", "AXP", "BA", "BAC", "BKNG"]


def fit_predict(P: pd.DataFrame, h: str) -> pd.DataFrame:
    import lightgbm as lgb
    b, c = H[h]["b"], H[h]["c"]
    r = P[f"fwd_{h}"]
    Y = pd.DataFrame({"dir": (r > 0), "up": (r >= b), "dn": (r <= -b), "big": (r.abs() >= c)}).astype(float)
    Y[r.isna().to_numpy()] = np.nan
    X = P[FEATS]
    out = []
    for yr in YEARS:
        cut = pd.Timestamp(f"{yr}-01-01") - pd.Timedelta(days=BUF[h] + 7 * H[h]["step"])
        tr = (P.date < cut).to_numpy() & r.notna().to_numpy()
        te = ((P.date >= f"{yr}-01-01") & (P.date <= f"{yr}-12-31")).to_numpy()
        if te.sum() == 0:
            continue
        pred = P.loc[te, ["ticker", "date", f"fwd_{h}", f"fwdx_{h}"]].copy()
        for tgt in Y.columns:
            m = lgb.LGBMClassifier(**PARAMS).fit(X[tr], Y.loc[tr, tgt])
            pred[f"p_{tgt}"] = m.predict_proba(X[te])[:, 1]
        out.append(pred)
        print(f"  {h} {yr}: train {int(tr.sum()):,} test {int(te.sum()):,}", flush=True)
    return pd.concat(out, ignore_index=True).rename(columns={f"fwd_{h}": "r", f"fwdx_{h}": "rx"})


def boot_ci(df: pd.DataFrame, num: np.ndarray, den: np.ndarray, step: int) -> list[float]:
    """CI for sum(num)/sum(den) with whole dates resampled in moving blocks."""
    dc, dates = pd.factorize(df["date"], sort=True)
    D = len(dates)
    counts = block_counts(D, min(step, max(D - 1, 1)), B=400)
    sn, sd = np.bincount(dc, num, D), np.bincount(dc, den, D)
    with np.errstate(divide="ignore", invalid="ignore"):
        v = (counts @ sn) / (counts @ sd)
    return [float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))]


def evaluate(O: pd.DataFrame, h: str, label: str, res: dict, L: list) -> None:
    b, c, step = H[h]["b"], H[h]["c"], H[h]["step"]
    O = O.dropna(subset=["r"]).copy()
    r = O["r"].to_numpy()
    one = np.ones(len(O))
    out = {"n": int(len(O)), "n_dates": int(O.date.nunique())}
    # 1. direction
    up = (r > 0).astype(float)
    pd_ = O["p_dir"].to_numpy()
    call_up = pd_ >= 0.5
    hit = (call_up == (r > 0)).astype(float)
    out["dir"] = {"auc": float(roc_auc_score(up, pd_)), "acc": float(hit.mean()), "acc_ci": boot_ci(O, hit, one, step),
                  "always_up": float(up.mean()), "share_called_up": float(call_up.mean())}
    conf = np.abs(pd_ - 0.5)
    sel = {}
    for cov in (0.05, 0.10, 0.20, 0.50):
        k = conf >= np.quantile(conf, 1 - cov)
        sel[str(cov)] = {"acc": float(hit[k].mean()), "ci": boot_ci(O[k], hit[k], one[k], step), "always_up_same_rows": float(up[k].mean()),
                         "share_up_calls": float(call_up[k].mean()), "mean_signed_ret": float((np.where(call_up[k], 1, -1) * r[k]).mean()),
                         "ret_ci": boot_ci(O[k], np.where(call_up[k], 1, -1) * r[k], one[k], step), "n": int(k.sum())}
    out["selective"] = sel
    # 2. magnitude
    big = (np.abs(r) >= c).astype(float)
    pb = O["p_big"].to_numpy()
    top = pb >= np.quantile(pb, 0.9)
    bot = pb <= np.quantile(pb, 0.1)
    out["big"] = {"auc": float(roc_auc_score(big, pb)), "base": float(big.mean()), "top_decile": float(big[top].mean()), "bottom_decile": float(big[bot].mean())}
    # 3. desk policy: pick the action most likely to be scored correct
    probs = np.c_[O["p_up"].to_numpy(), 1 - pb, O["p_dn"].to_numpy()]
    act = probs.argmax(1)                         # 0 buy, 1 hold, 2 sell
    ok = np.where(act == 0, r >= b, np.where(act == 2, r <= -b, np.abs(r) < c)).astype(float)
    hold_ok, buy_ok = (np.abs(r) < c).astype(float), (r >= b).astype(float)
    tr = act != 1
    sgn = np.where(act == 0, 1.0, -1.0)
    out["policy"] = {"acc": float(ok.mean()), "acc_ci": boot_ci(O, ok, one, step), "hold": float(hold_ok.mean()), "buy": float(buy_ok.mean()),
                     "diff_vs_hold": float(ok.mean() - hold_ok.mean()), "diff_ci": boot_ci(O, ok - hold_ok, one, step),
                     "coverage": float(tr.mean()), "n_buy": int((act == 0).sum()), "n_sell": int((act == 2).sum())}
    if tr.sum() > 30:
        d_hit = (np.sign(r[tr]) == sgn[tr]).astype(float)
        out["policy"].update({"trade_dir_hit": float(d_hit.mean()), "trade_dir_ci": boot_ci(O[tr], d_hit, one[tr], step),
                              "trade_soft_ok": float(ok[tr].mean()), "hold_ok_same_rows": float(hold_ok[tr].mean()),
                              "trade_mean_signed_ret": float((sgn[tr] * r[tr]).mean()), "trade_ret_ci": boot_ci(O[tr], sgn[tr] * r[tr], one[tr], step),
                              "always_buy_same_rows_ret": float(r[tr].mean())})
    # 4. cross-sectional book on the direction score
    q = O.groupby("date")["p_dir"].rank(pct=True)
    wk = pd.DataFrame({"date": O.date, "top": np.where(q >= 0.9, O.rx, np.nan), "bot": np.where(q <= 0.1, O.rx, np.nan)}).groupby("date").mean()
    ls = (wk.top - wk.bot).dropna()
    ls_n = ls.iloc[::step]
    out["book"] = {"ls_mean": float(ls.mean()), "t": float(ls_n.mean() / (ls_n.std(ddof=1) / np.sqrt(len(ls_n)))) if len(ls_n) > 5 else np.nan,
                   "top_mean_excess": float(wk.top.mean()), "bot_mean_excess": float(wk.bot.mean())}
    ic = O.groupby("date").apply(lambda g: g["p_dir"].rank().corr(g["rx"].rank()) if len(g) >= 20 else np.nan).dropna()
    if len(ic) > 5:
        ic_n = ic.iloc[::step]
        out["book"].update({"cs_ic": float(ic.mean()), "cs_ic_t": float(ic_n.mean() / (ic_n.std(ddof=1) / np.sqrt(len(ic_n))))})
    res[f"{h}:{label}"] = out
    d, s, p, k = out["dir"], out["selective"], out["policy"], out["big"]
    L.append(f"| {label} | {out['n']:,} | {d['auc']:.3f} | {100 * d['acc']:.1f}% [{100 * d['acc_ci'][0]:.1f}, {100 * d['acc_ci'][1]:.1f}] | {100 * d['always_up']:.1f}% | "
             f"{100 * s['0.1']['acc']:.1f}% [{100 * s['0.1']['ci'][0]:.0f}, {100 * s['0.1']['ci'][1]:.0f}] vs {100 * s['0.1']['always_up_same_rows']:.0f}% | "
             f"{k['auc']:.3f} | {100 * k['top_decile']:.0f}% / {100 * k['bottom_decile']:.0f}% (base {100 * k['base']:.0f}%) | "
             f"{100 * p['acc']:.1f}% vs {100 * p['hold']:.1f}% ({100 * p['diff_vs_hold']:+.1f} [{100 * p['diff_ci'][0]:+.1f}, {100 * p['diff_ci'][1]:+.1f}]) | {100 * p['coverage']:.1f}% |")


def main() -> None:
    P = load()
    res, L = {"features": FEATS, "params": {k: v for k, v in PARAMS.items()}}, [
        "# Walk-forward combiner (zero tokens)", "",
        f"LightGBM, fixed settings, {len(FEATS)} features (price, volume, volatility, market state, earnings calendar and reaction, analyst rating changes). "
        "Each test year is predicted by a model that saw only earlier years. Brackets are 95% intervals with whole dates resampled.", ""]
    cache = PANEL / "ml_oos.pkl"
    oos = pickle.load(open(cache, "rb")) if cache.exists() and "--refit" not in sys.argv else {}   # local cache written by this script
    for h in ("1w", "1m"):
        if h not in oos:
            oos[h] = fit_predict(P, h)
            pickle.dump(oos, open(cache, "wb"))
        O = oos[h]
        L += [f"## Horizon {h} (bands {H[h]['b']:g}% / {H[h]['c']:g}%)", "",
              "| Out-of-sample set | n | direction AUC | direction accuracy, all rows | always-up | most confident 10%: accuracy vs always-up on the same rows | big-move AUC | big moves in top / bottom decile of predicted size | desk soft accuracy: policy vs always-HOLD (difference) | policy trades |",
              "|---|---:|---:|---|---:|---|---:|---|---|---:|"]
        sets = [("2016-2026 all 244", O), ("2016-2019", O[O.date < "2020-01-01"]), ("2020-2023", O[(O.date >= "2020-01-01") & (O.date < "2024-01-01")]),
                ("2024-2026", O[O.date >= "2024-01-01"]), ("desk 11 tickers, 2016-2026", O[O.ticker.isin(DESK11)]),
                ("desk 11, 2024-2026", O[O.ticker.isin(DESK11) & (O.date >= "2024-01-01")]),
                ("Part L 24 tickers, 2025-09 to 2026-11", O[O.ticker.isin(PARTL) & (O.date >= "2025-09-01") & (O.date <= "2026-11-23")])]
        for label, g in sets:
            evaluate(g, h, label, res, L)
        a = res[f"{h}:2016-2026 all 244"]
        L += ["", f"Detail for 2016-2026, all 244 stocks ({h}):", "",
              "| Calls kept (most confident first) | n | direction accuracy | always-up on the same rows | share of calls that are 'up' | mean signed return per call % |", "|---|---:|---|---:|---:|---|"]
        for cov, v in a["selective"].items():
            L.append(f"| top {100 * float(cov):.0f}% | {v['n']:,} | {100 * v['acc']:.1f}% [{100 * v['ci'][0]:.1f}, {100 * v['ci'][1]:.1f}] | {100 * v['always_up_same_rows']:.1f}% | {100 * v['share_up_calls']:.0f}% | {v['mean_signed_ret']:+.2f} [{v['ret_ci'][0]:+.2f}, {v['ret_ci'][1]:+.2f}] |")
        p, bk = a["policy"], a["book"]
        L += ["", f"- Max-probability desk policy, all rows: {p['n_buy']:,} BUY / {p['n_sell']:,} SELL out of {a['n']:,} ({100 * p['coverage']:.1f}% traded)."]
        if "trade_dir_hit" in p:
            L += [f"- On its trades: direction right {100 * p['trade_dir_hit']:.1f}% [{100 * p['trade_dir_ci'][0]:.1f}, {100 * p['trade_dir_ci'][1]:.1f}]; scored correct {100 * p['trade_soft_ok']:.1f}% "
                  f"against {100 * p['hold_ok_same_rows']:.1f}% for HOLD on the same rows; mean signed return {p['trade_mean_signed_ret']:+.2f}% "
                  f"[{p['trade_ret_ci'][0]:+.2f}, {p['trade_ret_ci'][1]:+.2f}] per trade (always-BUY on the same rows: {p['always_buy_same_rows_ret']:+.2f}%)."]
        L += [f"- Stock-picking value of the direction score: weekly rank IC {bk.get('cs_ic', float('nan')):+.3f} (t = {bk.get('cs_ic_t', float('nan')):.1f}); "
              f"top-decile minus bottom-decile return over {h}: {bk['ls_mean']:+.2f}% (t = {bk['t']:.1f}), gross.", ""]
    (OUT / "ml.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (OUT / "ml.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
