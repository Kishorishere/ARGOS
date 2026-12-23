"""Build the zero-LLM signal panel used by signal_census.py.

Question: where, if anywhere, is forward information about single-stock moves
at the desk's horizons (1w / 1m / 3m)?  The 65 + 39 + 182 journalled decisions
are far too few to see an edge of realistic size, so this builds a panel three
orders of magnitude larger from free daily prices, with every feature computed
only from data available at the as-of close.

Outputs (data/cache/signal_panel/):
  prices.pkl    {ticker: DataFrame[Open, High, Low, Close, Adj Close, Volume]}
  events.pkl    {"earnings": {ticker: DataFrame}, "grades": {ticker: DataFrame}}
  panel.pkl     one row per (ticker, weekly as-of): features + forward returns

Caveats written into the report: the universe is TODAY's large/liquid names
(survivorship), prices are Yahoo adjusted closes, and earnings / rating-change
history comes from Yahoo (not a point-in-time vendor).

Run:  python scripts/diagnostics/signal_panel_build.py [--prices] [--events] [--panel]
"""
from __future__ import annotations

import argparse
import json
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "data" / "cache" / "signal_panel"
START = "2009-01-01"
HORIZONS = {"1w": 5, "1m": 21, "3m": 63}

DESK = ["NVDA", "TSLA", "ORCL", "KO", "AMZN", "CRWD", "SMCI", "RKLB", "MSFT", "GOOGL",
        "AAPL", "META", "COST", "AVGO", "NFLX"]
EXTRA = """ADI ADP ADSK AEP ABNB ASML AZN BIIB BKR CDNS CDW CEG CHTR CPRT CSGP CSX CTAS CTSH DASH
DDOG DXCM EA EXC FANG FAST FTNT GEHC HON IDXX KDP KHC KLAC LULU MAR MCHP MELI MNST MRVL MSTR NXPI
ODFL ON ORLY PAYX PCAR PDD PYPL REGN ROP ROST SNPS TEAM TTD TTWO VRSK VRTX WBD WDAY XEL ZS ARM APP
AXON COIN HOOD SOFI AFRM RBLX U ROKU SNOW NET SHOP DKNG RIVN LCID MRNA ENPH FSLR PLUG CVNA UPST AI
IONQ SOUN ASTS LUNR ACHR JOBY OKLO VST CELH ELF DUOL HIMS CLSK MARA RIOT TSM BABA NIO SPGI PGR CB
ELV CI SYK BSX ZTS MMC PLD EQIX SHW ITW ETN PH TT WM NOC HCA MCK APH KKR BX ICE CME MCO AON TJX NKE
TGT CL CMG F OXY SLB EOG MPC PSX FCX NEM DAL UAL CCL""".split()
MACRO = ["SPY", "QQQ", "^VIX"]


def universe() -> list[str]:
    raw = json.loads((OUT / "universe_raw.json").read_text())
    oex = [t.replace(".", "-") for t in (raw.get("oex") or [])]
    seen, out = set(), []
    for t in oex + DESK + EXTRA:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out


# ── prices ────────────────────────────────────────────────────────────────

def fetch_prices() -> dict:
    import yfinance as yf
    tickers = universe() + MACRO
    px = {}
    for i in range(0, len(tickers), 40):
        chunk = tickers[i:i + 40]
        df = yf.download(chunk, start=START, auto_adjust=False, group_by="ticker",
                         threads=True, progress=False)
        for t in chunk:
            try:
                d = df[t].dropna(subset=["Close"])
            except KeyError:
                continue
            if len(d) >= 300:
                px[t] = d[["Open", "High", "Low", "Close", "Adj Close", "Volume"]].copy()
        print(f"prices {min(i + 40, len(tickers))}/{len(tickers)} ok={len(px)}", flush=True)
    with open(OUT / "prices.pkl", "wb") as f:
        pickle.dump(px, f)
    return px


# ── events (earnings, analyst rating changes) ─────────────────────────────

def fetch_events() -> dict:
    import yfinance as yf
    path = OUT / "events.pkl"
    ev = pickle.load(open(path, "rb")) if path.exists() else {"earnings": {}, "grades": {}}
    for i, t in enumerate(universe()):
        tk = None
        for key, getter in (("earnings", lambda k: k.get_earnings_dates(limit=100)),
                            ("grades", lambda k: k.upgrades_downgrades)):
            if t in ev[key]:
                continue
            tk = tk or yf.Ticker(t)
            for attempt in range(3):
                try:
                    df = getter(tk)
                    ev[key][t] = df if df is not None else pd.DataFrame()
                    break
                except Exception as e:  # rate limit / missing: wait, then record the miss
                    time.sleep(3 * (attempt + 1))
                    if attempt == 2:
                        ev[key][t] = pd.DataFrame()
                        print(f"  {t} {key} failed: {repr(e)[:80]}", flush=True)
            time.sleep(0.25)
        if i % 20 == 19:
            pickle.dump(ev, open(path, "wb"))
            print(f"events {i + 1}", flush=True)
    pickle.dump(ev, open(path, "wb"))
    return ev


# ── features ──────────────────────────────────────────────────────────────

def _wilder(x: pd.Series, n: int) -> pd.Series:
    return x.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()


def _rsi(c: pd.Series, n: int) -> pd.Series:
    d = c.diff()
    up, dn = _wilder(d.clip(lower=0), n), _wilder((-d).clip(lower=0), n)
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def features(d: pd.DataFrame, spy: pd.DataFrame) -> pd.DataFrame:
    adj = d["Adj Close"] / d["Close"]
    o, h, l, c, v = d["Open"] * adj, d["High"] * adj, d["Low"] * adj, d["Adj Close"], d["Volume"]
    lr = np.log(c).diff()
    f = pd.DataFrame(index=d.index)
    for k in (1, 5, 10, 21, 63, 126, 252):
        f[f"r{k}"] = (c / c.shift(k) - 1) * 100
    f["mom_12_1"] = (c.shift(21) / c.shift(252) - 1) * 100
    f["rsi14"], f["rsi2"] = _rsi(c, 14), _rsi(c, 2)
    sma20, sd20 = c.rolling(20).mean(), c.rolling(20).std()
    f["z20"] = (c - sma20) / sd20
    f["bb_pctb"] = (c - (sma20 - 2 * sd20)) / (4 * sd20)
    for n in (20, 50, 200):
        f[f"d_sma{n}"] = (c / c.rolling(n).mean() - 1) * 100
    f["gc"] = (c.rolling(50).mean() / c.rolling(200).mean() - 1) * 100
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    f["macd_hist"] = (macd - macd.ewm(span=9, adjust=False).mean()) / c * 100
    lo14, hi14 = l.rolling(14).min(), h.rolling(14).max()
    f["stoch_k"] = (c - lo14) / (hi14 - lo14) * 100
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    atr = _wilder(tr, 14)
    f["atr_pct"] = atr / c * 100
    upm, dnm = h.diff(), -l.diff()
    pdm = upm.where((upm > dnm) & (upm > 0), 0.0)
    mdm = dnm.where((dnm > upm) & (dnm > 0), 0.0)
    pdi, mdi = 100 * _wilder(pdm, 14) / atr, 100 * _wilder(mdm, 14) / atr
    f["adx"] = _wilder(100 * (pdi - mdi).abs() / (pdi + mdi), 14)
    f["di_diff"] = pdi - mdi
    f["d_52wh"] = (c / h.rolling(252).max() - 1) * 100
    f["d_52wl"] = (c / l.rolling(252).min() - 1) * 100
    f["hi20"] = (c >= c.rolling(20).max()).astype(float)
    f["lo20"] = (c <= c.rolling(20).min()).astype(float)
    f["rv5"] = lr.rolling(5).std() * np.sqrt(252) * 100
    f["rv20"] = lr.rolling(20).std() * np.sqrt(252) * 100
    f["rv60"] = lr.rolling(60).std() * np.sqrt(252) * 100
    f["vol_ratio"] = f["rv5"] / f["rv60"]
    f["rv_pct252"] = f["rv20"].rolling(252).rank(pct=True)
    f["sigma5"] = lr.rolling(60).std() * np.sqrt(5) * 100       # the desk's Kronos-tier scale
    lv = np.log(v.replace(0, np.nan))
    f["vol_z20"] = (lv - lv.rolling(20).mean()) / lv.rolling(20).std()
    f["dvol"] = np.log((c * v).rolling(20).mean())
    mfm = ((c - l) - (h - c)) / (h - l).replace(0, np.nan)
    f["cmf20"] = (mfm * v).rolling(20).sum() / v.rolling(20).sum()
    f["max21"] = (lr.rolling(21).max()) * 100
    f["skew60"] = lr.rolling(60).skew()
    on, intra = np.log(o / c.shift()), np.log(c / o)
    f["on5"], f["id5"] = on.rolling(5).sum() * 100, intra.rolling(5).sum() * 100
    f["on21"], f["id21"] = on.rolling(21).sum() * 100, intra.rolling(21).sum() * 100
    slr = np.log(spy["Adj Close"]).diff().reindex(d.index)
    cov = lr.rolling(60).cov(slr)
    f["beta60"] = cov / slr.rolling(60).var()
    f["ivol60"] = (lr - f["beta60"] * slr).rolling(60).std() * np.sqrt(252) * 100
    sc = spy["Adj Close"].reindex(d.index)
    for k in (5, 21, 63):
        f[f"rel_r{k}"] = f[f"r{k}"] - (sc / sc.shift(k) - 1) * 100
    for name, k in HORIZONS.items():
        f[f"fwd_{name}"] = (c.shift(-k) / c - 1) * 100
        f[f"fwdx_{name}"] = f[f"fwd_{name}"] - (sc.shift(-k) / sc - 1) * 100
    f["close"] = d["Close"]
    return f


def market_features(px: dict) -> pd.DataFrame:
    spy, vix = px["SPY"]["Adj Close"], px["^VIX"]["Close"]
    m = pd.DataFrame(index=spy.index)
    m["spy_r5"] = (spy / spy.shift(5) - 1) * 100
    m["spy_r21"] = (spy / spy.shift(21) - 1) * 100
    m["spy_d_sma200"] = (spy / spy.rolling(200).mean() - 1) * 100
    m["vix"] = vix.reindex(spy.index).ffill()
    m["vix_chg5"] = m["vix"] - m["vix"].shift(5)
    m["vix_pct252"] = m["vix"].rolling(252).rank(pct=True)
    return m


def event_features(t: str, idx: pd.DatetimeIndex, d: pd.DataFrame, ev: dict) -> pd.DataFrame:
    """Earnings and rating-change features, each using only events at or before
    the as-of close. The NEXT earnings date is treated as known up to 10 bars
    ahead (companies pre-announce it); nothing else looks forward."""
    f = pd.DataFrame(index=idx)
    c = d["Adj Close"]
    e = ev["earnings"].get(t)
    if e is not None and len(e):
        e = e[~e.index.duplicated(keep="first")].sort_index()
        ts = e.index.tz_convert("America/New_York") if e.index.tz is not None else e.index
        # reaction bar: the first session whose close reflects the announcement
        day = pd.DatetimeIndex(ts.tz_localize(None).normalize())
        after_close = np.asarray(ts.hour >= 16)
        pos = idx.searchsorted(day, side="left") + after_close.astype(int)
        # an announcement after the last bar: count business days so it is not booked at the end of the data
        beyond = np.asarray(day > idx[-1])
        if beyond.any():
            pos[beyond] = len(idx) - 1 + np.busday_count(idx[-1].date(), [x.date() for x in day[beyond]]) + after_close[beyond].astype(int)
        ok = (pos > 0) & (pos < len(idx))
        ear = pd.Series(np.nan, index=idx)
        sur = pd.Series(np.nan, index=idx)
        cv = c.to_numpy()
        for p, s, good, rep in zip(pos, e["Surprise(%)"].to_numpy(), ok, e["Reported EPS"].to_numpy()):
            if good and np.isfinite(cv[p]) and np.isfinite(cv[p - 1]) and pd.notna(rep):
                ear.iloc[p] = (cv[p] / cv[p - 1] - 1) * 100
                sur.iloc[p] = s
        is_react = ear.notna()
        bars = pd.Series(np.arange(len(idx)), index=idx)
        last_pos = bars.where(is_react).ffill()
        f["bars_since_earn"] = bars - last_pos
        f["last_ear"] = ear.ffill()
        f["last_surprise"] = sur.ffill()
        # next announcement (known ahead): bars until the reaction bar
        allpos = np.sort(pos[(pos >= 0)])
        nxt = np.searchsorted(allpos, np.arange(len(idx)), side="right")
        to = np.where(nxt < len(allpos), allpos[np.minimum(nxt, len(allpos) - 1)] - np.arange(len(idx)), np.nan)
        f["bars_to_earn"] = to
    g = ev["grades"].get(t)
    if g is not None and len(g) and "Action" in g.columns:
        g = g.sort_index()
        gd = pd.DatetimeIndex(g.index).tz_localize(None) if getattr(g.index, "tz", None) is not None else pd.DatetimeIndex(g.index)
        # an event stamped after 16:00 ET is only usable at the next close
        eff = gd.normalize() + pd.to_timedelta((gd.hour >= 16).astype(int), unit="D")
        p = np.clip(idx.searchsorted(eff, side="left"), 0, len(idx) - 1)
        act = g["Action"].astype(str).str.lower().to_numpy()
        up = pd.Series((act == "up").astype(float)).groupby(p).sum().reindex(range(len(idx)), fill_value=0.0)
        dn = pd.Series((act == "down").astype(float)).groupby(p).sum().reindex(range(len(idx)), fill_value=0.0)
        cur, pri = g["currentPriceTarget"].to_numpy(dtype=float), g["priorPriceTarget"].to_numpy(dtype=float)
        with np.errstate(divide="ignore", invalid="ignore"):
            rev = np.where((pri > 0) & (cur > 0), (cur / pri - 1) * 100, np.nan)
        rev = np.clip(rev, -60, 60)
        rs = pd.Series(rev).groupby(p).agg(["sum", "count"]).reindex(range(len(idx)), fill_value=0.0)
        first = int(p.min())
        for k in (5, 21):
            net = (up - dn).rolling(k, min_periods=1).sum().to_numpy(copy=True)
            s, n = rs["sum"].rolling(k, min_periods=1).sum().to_numpy(), rs["count"].rolling(k, min_periods=1).sum().to_numpy()
            net[:first] = np.nan
            pt = np.where(n > 0, s / np.maximum(n, 1), 0.0)
            pt[:first] = np.nan
            f[f"grade_net{k}"], f[f"pt_rev{k}"] = net, pt
    return f


def build_panel(px: dict, ev: dict) -> pd.DataFrame:
    spy = px["SPY"]
    mkt = market_features(px)
    weeks = pd.Series(spy.index, index=spy.index)
    # weekly as-of: last session on or before each Monday (as the backtest runner does)
    mondays = pd.date_range(spy.index[260], spy.index[-1], freq="W-MON")
    asof = pd.DatetimeIndex(sorted(set(weeks.asof(m) for m in mondays if pd.notna(weeks.asof(m)))))
    rows = []
    for t in universe():
        if t not in px:
            continue
        d = px[t]
        f = features(d, spy).join(event_features(t, d.index, d, ev))
        f = f.join(mkt, how="left")
        f = f.loc[f.index.intersection(asof)]
        f = f[f["r252"].notna()]
        f.insert(0, "ticker", t)
        rows.append(f)
    panel = pd.concat(rows).rename_axis("date").reset_index()
    with open(OUT / "panel.pkl", "wb") as fh:
        pickle.dump(panel, fh)
    return panel


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--prices", action="store_true")
    ap.add_argument("--events", action="store_true")
    ap.add_argument("--panel", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if a.prices:
        fetch_prices()
    if a.events:
        fetch_events()
    if a.panel:
        px = pickle.load(open(OUT / "prices.pkl", "rb"))
        ev = pickle.load(open(OUT / "events.pkl", "rb")) if (OUT / "events.pkl").exists() else {"earnings": {}, "grades": {}}
        p = build_panel(px, ev)
        print("panel", p.shape, p["date"].min().date(), p["date"].max().date(), p["ticker"].nunique(), "tickers")
        sys.exit(0)
