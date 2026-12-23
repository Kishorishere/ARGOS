"""T1 turn of month, TF1 cross-asset trend, M1 strategy stack (docs/plan/edge_hunt.md, pre-registered).

    python scripts/diagnostics/strategies.py   -> reports/edge_hunt/strategies.md
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO / "scripts"))
from edge_hunt import block_boot  # noqa: E402

ETFS = ["SPY", "EFA", "EEM", "IEF", "TLT", "GLD", "DBC", "UUP", "VNQ"]
CACHE = REPO / "data" / "cache" / "strategies" / "prices.pkl"
COST = 0.10                       # % per one-way trade
START, END = "2009-01-01", "2026-11-30"
NB, BL = 5000, 6


def prices() -> pd.DataFrame:
    if not CACHE.exists():
        import yfinance as yf
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        px = yf.download(ETFS + ["^IRX"], start="2007-01-01", end="2026-12-12", auto_adjust=True, progress=False)["Close"]
        pickle.dump(px, open(CACHE, "wb"))
    return pickle.load(open(CACHE, "rb"))  # local cache written above


def boot(x: np.ndarray, stat) -> tuple[float, float, float]:
    b = block_boot(x, stat, n=NB, block=BL)
    return float(stat(x)), float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def sharpe(m: np.ndarray) -> float:
    return float(np.mean(m) / np.std(m, ddof=1) * np.sqrt(12))


def window_flags(idx: pd.DatetimeIndex) -> pd.Series:
    """True on days T-3..T+3, T = last trading day of the month."""
    s = pd.Series(idx, index=idx)
    m = idx.to_period("M")
    from_end = s.groupby(m).rank(ascending=False) - 1          # 0 = last trading day
    from_start = s.groupby(m).rank()                            # 1 = first trading day
    return (from_end <= 3) | (from_start <= 3)


def turn_of_month(px: pd.DataFrame) -> tuple[list[str], pd.Series]:
    r = px.SPY.pct_change() * 100
    rf = px["^IRX"].ffill() / 252
    d = pd.DataFrame({"ex": r - rf, "rf": rf, "r": r}).dropna()
    d["win"] = window_flags(d.index)
    d = d[(d.index >= START) & (d.index <= END)]
    m = d.index.to_period("M")
    rows = d.groupby(m).apply(lambda g: [g.ex[g.win].sum(), g.win.sum(), g.ex[~g.win].sum(), (~g.win).sum()])
    X = np.array(rows.tolist(), dtype=float)
    diff = lambda x: x[:, 0].sum() / x[:, 1].sum() - x[:, 2].sum() / x[:, 3].sum()
    est, lo, hi = boot(X, diff)
    era = {}
    for a, b in (("2009", "2015"), ("2016", "2020"), ("2021", "2026")):
        k = (rows.index.year >= int(a)) & (rows.index.year <= int(b))
        era[f"{a}-{b[2:]}"] = diff(X[k])
    t1 = rows.index >= pd.Period("2024-06", "M")
    ok = lo > 0 and all(v > 0 for v in era.values())
    # timing strategy: SPY inside the window, T-bills outside; a switch costs COST on the day it happens
    sw = d.win.astype(int).diff().abs().fillna(0)
    strat_ex = np.where(d.win, d.ex, 0.0) - sw * COST
    sm = pd.Series(strat_ex, index=d.index).groupby(m).sum()
    bh = d.ex.groupby(m).sum()
    L = ["## T1 turn of month (SPY, 2009-01..2026-11)", "",
         f"Mean daily SPY excess return inside T-3..T+3 minus outside: **{est:+.3f}% a day** [{lo:+.3f}, {hi:+.3f}]; "
         + ", ".join(f"{k} {v:+.3f}" for k, v in era.items()) + f" -> **{'PASS' if ok else 'FAIL'}**", "",
         f"- Descriptive: before T+1 settlement {diff(X[~t1]):+.3f}, after (2024-06 on, {t1.sum()} months) {diff(X[t1]):+.3f}.",
         f"- Timing strategy net Sharpe {sharpe(sm.to_numpy()):.2f} (in the market {d.win.mean():.0%} of days, "
         f"{sw.sum() / len(sm) * COST * 12:.1f}% a year in switching costs) vs SPY buy-and-hold {sharpe(bh.to_numpy()):.2f}."]
    return L, sm.rename("turn_of_month")


def trend(px: pd.DataFrame) -> tuple[list[str], pd.Series]:
    daily = px[ETFS].pct_change()
    rf_d = px["^IRX"].ffill() / 100 / 252
    me = px[ETFS].resample("ME").last()
    r = me.pct_change()
    rf_m = rf_d.resample("ME").sum()
    ex = r.sub(rf_m, axis=0)
    cum12 = (1 + r).rolling(12).apply(np.prod, raw=True) - 1 - rf_m.rolling(12).sum().to_numpy()[:, None]
    vol = daily.rolling(63).std().resample("ME").last() * np.sqrt(252)
    size = (0.10 / vol).clip(upper=2) / len(ETFS)
    out = {}
    for name, w in (("trend", np.sign(cum12) * size), ("long-only control", size)):
        w = w.where(cum12.notna())
        cost = w.diff().abs().sum(axis=1) * COST / 100
        ret = (w.shift(1) * ex).sum(axis=1, min_count=1) - cost.shift(1)
        out[name] = (ret[(ret.index >= START) & (ret.index <= END)] * 100).dropna()
    t = out["trend"].to_numpy()
    est, lo, hi = boot(t, np.mean)
    L = ["## TF1 cross-asset trend (9 ETFs, 2009-01..2026-11)", "",
         f"Net mean monthly excess return **{est:+.3f}%** [{lo:+.3f}, {hi:+.3f}] -> **{'PASS' if lo > 0 else 'FAIL'}**; "
         f"Sharpe {sharpe(t):.2f}. Long-only control: {out['long-only control'].mean():+.3f}% a month, "
         f"Sharpe {sharpe(out['long-only control'].to_numpy()):.2f}. Correlation of trend with SPY: "
         f"{np.corrcoef(t, ex.SPY.reindex(out['trend'].index).to_numpy())[0, 1]:+.2f}."]
    s = out["trend"].copy()
    s.index = s.index.to_period("M")
    return L, s.rename("trend")


def book_stream(universe: str) -> pd.Series:
    from argos.learn import ranker
    from book_review import book_dates
    from sector_pairs import book
    t = ranker.load_table()
    t = t[t.universe == universe].dropna(subset=["score", "r"])
    vals = {}
    for d in book_dates(t, "2016-01-01", "2026-12-31", universe=universe):
        b = book(t[t.date == pd.Timestamp(d)], within_sector=False)
        vals[pd.Timestamp(d).to_period("M")] = float(b[b.side == 1].r.clip(-50, 50).mean() - b[b.side == -1].r.clip(-50, 50).mean() - 0.20)
    return pd.Series(vals, name=f"{universe} ranked book")


def stack(streams: list[pd.Series]) -> list[str]:
    S = pd.concat(streams, axis=1).sort_index()
    vol = S.rolling(36, min_periods=12).std().shift(1) * np.sqrt(12)
    scaled = (S * (10 / vol)).dropna()
    scaled["stack"] = scaled.mean(axis=1)
    srs = {c: sharpe(scaled[c].to_numpy()) for c in scaled}
    best = max((c for c in scaled if c != "stack"), key=srs.get)
    X = scaled[["stack", best]].to_numpy()
    est, lo, hi = boot(X, lambda x: sharpe(x[:, 0]) - sharpe(x[:, 1]))
    C = scaled.drop(columns="stack").corr()
    L = ["## M1 strategy stack", "",
         f"{len(scaled)} months ({scaled.index[0]}..{scaled.index[-1]}), each stream scaled to 10% vol on its own past "
         "36 months, stack = their average.", "", "| stream | Sharpe (same months) |", "|---|---:|"]
    L += [f"| {c} | {srs[c]:.2f} |" for c in scaled]
    L += ["", f"Stack minus best single stream ({best}): **{est:+.2f}** [{lo:+.2f}, {hi:+.2f}] -> "
          f"**{'PASS' if lo > 0 else 'FAIL'}**", "", "Correlations:", "",
          "| | " + " | ".join(C.columns) + " |", "|---|" + "---:|" * len(C.columns)]
    L += [f"| {i} | " + " | ".join(f"{v:+.2f}" for v in C.loc[i]) + " |" for i in C.index]
    return L


def selfcheck() -> None:
    idx = pd.bdate_range("2026-01-01", "2026-02-27")
    w = window_flags(idx)
    jan = w[idx.month == 1]
    assert list(jan[:4]) == [True, True, True, False] and list(jan[-5:]) == [False, True, True, True, True]
    assert w.sum() == 14
    print("selfcheck ok")


def main() -> None:
    selfcheck()
    px = prices()
    a, tom = turn_of_month(px)
    b, tf = trend(px)
    c = stack([book_stream("mid"), book_stream("main"), tom, tf])
    L = ["# T1 / TF1 / M1 (pre-registered in docs/plan/edge_hunt.md)", "",
         "Costs 0.10% per one-way trade; excess over 13-week T-bills; bootstrap 5,000 draws, 6-month blocks.", ""] + a + [""] + b + [""] + c
    out = REPO / "reports" / "edge_hunt" / "strategies.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    selfcheck() if "--selfcheck" in sys.argv else main()
