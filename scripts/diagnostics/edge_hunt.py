"""Edge hunt E1-E5 (zero tokens), pre-registered in docs/plan/edge_hunt.md.

Each test yields one net return per period; the pass line is fixed in the plan:
mean > 0 with the 95% block-bootstrap interval excluding 0, and positive in every era.

    python scripts/diagnostics/edge_hunt.py            # all tests -> reports/edge_hunt/summary.{md,json}
    python scripts/diagnostics/edge_hunt.py --selfcheck
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
warnings.filterwarnings("ignore")
REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "reports" / "edge_hunt"
START, END = "2016-01-01", "2026-12-31"
ERAS = {"2016-19": ("2016-01-01", "2019-12-31"), "2020-23": ("2020-01-01", "2023-12-31"), "2024-26": ("2024-01-01", "2026-12-31")}
STEP = {"1w": 1, "1m": 4}
COST, COST_LS = 0.10, 0.20
BLOCK, NBOOT = 8, 2000
GAP_DAYS = {"1w": 14, "1m": 45}   # last training label must end before the test year starts


def block_boot(x: np.ndarray, stat, n: int = NBOOT, block: int = BLOCK, seed: int = 0) -> np.ndarray:
    """Circular moving-block bootstrap of stat over rows of x (rows in time order)."""
    rng = np.random.default_rng(seed)
    T = len(x)
    k = int(np.ceil(T / block))
    out = np.empty(n)
    for i in range(n):
        starts = rng.integers(0, T, k)
        idx = ((starts[:, None] + np.arange(block)[None, :]) % T).ravel()[:T]
        out[i] = stat(x[idx])
    return out


def summarize(dates: pd.Series, x: np.ndarray, stat=np.mean) -> dict:
    """x: rows in date order (1-D series, or 2-D for E1). Returns mean, CI, p, per-era point estimates."""
    est = float(stat(x))
    b = block_boot(x, stat)
    p = float(min(1.0, 2 * min((b <= 0).mean(), (b >= 0).mean())))
    eras = {}
    d = pd.to_datetime(pd.Series(dates).reset_index(drop=True))
    for e, (a, z) in ERAS.items():
        m = ((d >= a) & (d <= z)).to_numpy()
        eras[e] = float(stat(x[m])) if m.sum() else None
    ok = est > 0 and np.percentile(b, 2.5) > 0 and all(v is not None and v > 0 for v in eras.values())
    return {"n_periods": int(len(x)), "mean": est, "ci95": [float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))],
            "p": p, "eras": eras, "pass": bool(ok)}


def periods(P: pd.DataFrame, h: str) -> pd.DataFrame:
    dates = np.sort(P.date.unique())
    keep = set(dates[::STEP[h]])
    return P[P.date.isin(keep) & (P.date >= START) & (P.date <= END)]


def past_pct(s: pd.Series, min_n: int = 104) -> pd.Series:
    """Percentile of each value among strictly earlier values (expanding)."""
    v = s.to_numpy(dtype=float)
    out = np.full(len(v), np.nan)
    for i in range(min_n, len(v)):
        prev = v[:i][np.isfinite(v[:i])]
        if np.isfinite(v[i]) and len(prev) >= min_n:
            out[i] = (prev < v[i]).mean()
    return pd.Series(out, index=s.index)


def e1(P: pd.DataFrame, h: str) -> dict:
    """Long SPY in periods whose fear score is in its past-only top fifth."""
    W = P.groupby("date").agg(vix=("vix", "first"), d200=("spy_d_sma200", "first"), r21=("spy_r21", "first"),
                              spy=(f"fwd_{h}", lambda s: np.nan)).reset_index()
    spy_fwd = (P[f"fwd_{h}"] - P[f"fwdx_{h}"]).groupby(P.date).median()
    W["spy"] = W.date.map(spy_fwd)
    W["fear"] = (past_pct(W.vix) + past_pct(-W.d200) + past_pct(-W.r21)) / 3
    W["thr"] = W.fear.expanding(min_periods=104).quantile(0.8).shift(1)
    W["sig"] = (W.fear >= W.thr).astype(float)
    W = W.dropna(subset=["spy", "fear", "thr"])
    W = W[W.date.isin(periods(P, h).date.unique())].sort_values("date")
    X = W[["spy", "sig"]].to_numpy()

    def diff(x):
        s = x[:, 1] > 0
        return x[s, 0].mean() - COST - x[~s, 0].mean() if s.any() and (~s).any() else np.nan
    r = summarize(W.date, X, diff)
    s = W.sig > 0
    r.update(signal_share=float(s.mean()), spy_up_in_signal=float((W.spy[s] > 0).mean()),
             spy_up_other=float((W.spy[~s] > 0).mean()), mean_signal=float(W.spy[s].mean()), mean_other=float(W.spy[~s].mean()))
    return r


def per_period(rows: pd.DataFrame, val: str) -> tuple[pd.Series, np.ndarray]:
    g = rows.groupby("date")[val].mean().dropna().sort_index()
    return pd.Series(g.index), g.to_numpy()


def ls_spread(Q: pd.DataFrame, score: str, h: str, high_long: bool) -> tuple[pd.Series, np.ndarray]:
    out = []
    for d, g in Q.dropna(subset=[score, f"fwd_{h}"]).groupby("date"):
        if len(g) < 50:
            continue
        lo, hi = g[score].quantile(0.1), g[score].quantile(0.9)
        top, bot = g[g[score] >= hi][f"fwd_{h}"].mean(), g[g[score] <= lo][f"fwd_{h}"].mean()
        out.append((d, (top - bot if high_long else bot - top) - COST_LS))
    s = pd.DataFrame(out, columns=["date", "x"]).sort_values("date")
    return s.date, s.x.to_numpy()


def e2(P: pd.DataFrame) -> dict:
    Q = periods(P, "1w").copy()
    Q["resid"] = Q.r5 - Q.beta60 * Q.spy_r5
    return summarize(*ls_spread(Q, "resid", "1w", high_long=False))


def e3(P: pd.DataFrame, h: str) -> dict:
    Q = P[(P.date >= START) & (P.bars_since_earn <= 4) & (P.last_ear.abs() >= 2)].copy()
    Q["x"] = np.sign(Q.last_ear) * Q[f"fwdx_{h}"] - COST
    r = summarize(*per_period(Q, "x"))
    r["n_events"] = int(Q.x.notna().sum())
    r["hit"] = float((Q.x + COST > 0).mean())
    return r


def e4(P: pd.DataFrame, h: str) -> dict:
    Q = P[(P.date >= START) & (P.grade_net5.fillna(0) != 0)].copy()
    Q["x"] = np.sign(Q.grade_net5) * Q[f"fwdx_{h}"] - COST
    r = summarize(*per_period(Q, "x"))
    r["n_events"] = int(Q.x.notna().sum())
    r["hit"] = float((Q.x + COST > 0).mean())
    Q["rev"] = -np.sign(Q.grade_net5) * Q[f"fwdx_{h}"] - COST  # exploratory, not pre-registered
    r["exploratory_against_rating_mean"] = float(Q.rev.mean())
    return r


def e5(P: pd.DataFrame, h: str) -> dict:
    import lightgbm as lgb
    from signal_ml import FEATS
    P = P.copy()
    P["y"] = P.groupby("date")[f"fwdx_{h}"].rank(pct=True)
    preds = []
    for yr in range(2016, 2027):
        cut = pd.Timestamp(f"{yr}-01-01") - pd.Timedelta(days=GAP_DAYS[h])
        tr = (P.date < cut) & P.y.notna()
        te = (P.date >= f"{yr}-01-01") & (P.date <= f"{yr}-12-31")
        if te.sum() == 0:
            continue
        m = lgb.LGBMRegressor(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=300, subsample=0.7,
                              subsample_freq=1, colsample_bytree=0.7, reg_lambda=5.0, verbose=-1, n_jobs=3,
                              random_state=0).fit(P.loc[tr, FEATS], P.loc[tr, "y"])
        q = P.loc[te, ["date", "ticker", f"fwd_{h}", f"fwdx_{h}"]].copy()
        q["score"] = m.predict(P.loc[te, FEATS])
        preds.append(q)
        print(f"  E5 {h} {yr}: train {int(tr.sum()):,}", flush=True)
    Q = pd.concat(preds)
    Q = Q[Q.date.isin(periods(P, h).date.unique())]
    r = summarize(*ls_spread(Q, "score", h, high_long=True))
    ic = Q.groupby("date").apply(lambda g: g.score.corr(g[f"fwdx_{h}"], method="spearman")).dropna()
    r["rank_ic_mean"], r["rank_ic_t"] = float(ic.mean()), float(ic.mean() / ic.std() * np.sqrt(len(ic)))
    return r


def holm(ps: dict) -> dict:
    order = sorted(ps, key=ps.get)
    out, run = {}, 0.0
    for i, k in enumerate(order):
        run = max(run, min(1.0, (len(ps) - i) * ps[k]))
        out[k] = run
    return out


NAMES = {"E1": "market timing, buy fear (signal periods minus other periods, SPY)", "E2": "short-term reversal, beta-adjusted, long-short",
         "E3": "post-earnings drift vs SPY", "E4": "analyst rating drift vs SPY", "E5": "cross-sectional ML ranker, long-short"}


def report(res: dict) -> str:
    adj = holm({k: v["p"] for k, v in res.items()})
    L = ["# Edge hunt E1-E5 (zero tokens)", "",
         "Pre-registered in `docs/plan/edge_hunt.md`. Test period 2016-2026, 244 survivors (long-only figures flattered). "
         "Net of costs (0.10% per position, 0.20% per long-short spread). Intervals: moving-block bootstrap over periods. "
         "PASS = mean > 0, 95% interval above 0, positive in all three eras.", "",
         "| test | horizon | periods | mean net % per period [95% CI] | p (Holm) | 2016-19 | 2020-23 | 2024-26 | verdict |",
         "|---|---|---:|---|---|---:|---:|---:|---|"]
    for k, v in res.items():
        t, h = k.split("_")
        e = v["eras"]
        L.append(f"| {t} {NAMES[t]} | {h} | {v['n_periods']} | {v['mean']:+.3f} [{v['ci95'][0]:+.3f}, {v['ci95'][1]:+.3f}] | "
                 f"{v['p']:.3f} ({adj[k]:.3f}) | " + " | ".join(f"{e[x]:+.3f}" if e[x] is not None else "-" for x in ERAS)
                 + f" | {'PASS' if v['pass'] else 'fail'} |")
    L.append("")
    for k, v in res.items():
        extra = {x: y for x, y in v.items() if x not in ("n_periods", "mean", "ci95", "p", "eras", "pass")}
        if extra:
            L.append(f"- {k}: " + ", ".join(f"{x} {y:.3f}" if isinstance(y, float) else f"{x} {y}" for x, y in extra.items()))
    return "\n".join(L) + "\n"


def selfcheck() -> None:
    rng = np.random.default_rng(1)
    d = pd.Series(pd.date_range("2016-01-04", periods=520, freq="W-MON"))
    assert summarize(d, rng.normal(0.5, 1, 520))["pass"]
    assert not summarize(d, rng.normal(0.0, 1, 520))["pass"]
    s = pd.Series([1, 2, 3, 4, 5, 0.5, 6.0])
    pp = past_pct(s, min_n=3)
    assert np.isnan(pp.iloc[2]) and pp.iloc[3] == 1.0 and pp.iloc[5] == 0.0  # only earlier values count
    assert holm({"a": 0.01, "b": 0.04, "c": 0.5}) == {"a": 0.03, "b": 0.08, "c": 0.5}
    print("selfcheck ok")


def main() -> None:
    if "--selfcheck" in sys.argv:
        selfcheck()
        return
    from signal_census import load
    P = load().sort_values(["date", "ticker"])
    res = {}
    for h in ("1w", "1m"):
        res[f"E1_{h}"] = e1(P, h)
        print("E1", h, "done", flush=True)
    res["E2_1w"] = e2(P)
    for h in ("1w", "1m"):
        res[f"E3_{h}"] = e3(P, h)
        res[f"E4_{h}"] = e4(P, h)
    for h in ("1w", "1m"):
        res[f"E5_{h}"] = e5(P, h)
    res = dict(sorted(res.items()))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    md = report(res)
    (OUT / "summary.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
