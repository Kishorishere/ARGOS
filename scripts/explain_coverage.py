"""How often does an unusual stock-specific move have a dated catalyst?

A descriptive measurement for the "why is it moving" explainer, not a claim
of skill. For each ticker:

  1. Walk-forward two-factor model (same as argos.explain.attribute):
     r_stock = α + β_m·r_SPY + β_s·(r_sectorETF − r_SPY) + ε, refit every
     REFIT sessions on the prior FIT_N sessions only (causal). The own move
     on day d is ε_d, and z_d = ε_d / σ_fit.
  2. Event days: |z| ≥ 2 ("unusual" in the UI). Control days: a seeded
     random sample of |z| < 1 days of the same size, from the same period.
  3. Catalyst on day d (NY session):
       earnings  an EDGAR 8-K Item 2.02 filed on d or the session before
                 (after-close releases move the next session)
       headline  a Finnhub headline that names the company (ticker or short
                 name), bucketed to session d (after 16:00 ET → next session)
  4. Report the share of event vs control days with each catalyst, with n.

Caveats printed with the table: Finnhub's free tier only reaches back ~1
year, so headline coverage is measured on the last HEADLINE_SESSIONS
sessions only; a same-session headline can be a report OF the move rather
than its cause; company-name matching misses headlines about suppliers or
customers.

Zero LLM tokens. Network: yfinance (cached), EDGAR, Finnhub (cached by
argos.data.news; rate-limited here to stay under 60 calls/min).

  python scripts/explain_coverage.py                  # nasdaq_focus universe
  python scripts/explain_coverage.py --tickers KO,ORCL --as-of 2026-12-04
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(REPO / ".env", override=True)
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

FIT_N = 252
REFIT = 63
Z_EVENT = 2.0
Z_CONTROL = 1.0
HEADLINE_SESSIONS = 230
OUT_DIR = REPO / "reports" / "explain_coverage"


def walk_forward_z(stock: pd.Series, spy: pd.Series, etf: pd.Series | None) -> pd.DataFrame:
    cols = {"s": stock, "m": spy}
    if etf is not None:
        cols["e"] = etf
    r = np.log(pd.concat(cols, axis=1).dropna()).diff().dropna()
    rows = []
    for start in range(FIT_N, len(r), REFIT):
        fit = r.iloc[start - FIT_N:start]
        X = [np.ones(len(fit)), fit["m"].values]
        if "e" in r:
            X.append((fit["e"] - fit["m"]).values)
        X = np.column_stack(X)
        coef, *_ = np.linalg.lstsq(X, fit["s"].values, rcond=None)
        sigma = float(np.std(fit["s"].values - X @ coef, ddof=X.shape[1]))
        seg = r.iloc[start:start + REFIT]
        Xs = [np.ones(len(seg)), seg["m"].values]
        if "e" in r:
            Xs.append((seg["e"] - seg["m"]).values)
        # own = total − market − sector, α included, matching argos.explain.attribute
        own = seg["s"].values - np.column_stack(Xs) @ coef + coef[0]
        for d, o in zip(seg.index, own):
            rows.append({"date": d.strftime("%Y-%m-%d"), "own_pct": 100 * o, "z": o / sigma if sigma else np.nan})
    return pd.DataFrame(rows)


def _prev_session(d: str) -> str:
    from argos.market_calendar import is_session
    x = date.fromisoformat(d) - timedelta(days=1)
    while not is_session(x):
        x -= timedelta(days=1)
    return x.isoformat()


_last_call = [0.0]


def headline_on(ticker: str, d: str, name: str | None) -> tuple[bool | None, int]:
    """(any company-naming headline bucketed to session d, n such headlines);
    None when the news source returned an error for that window."""
    from argos.data.news import recent_news, relevant_items
    from argos.explain import _session_of
    wait = 1.05 - (time.time() - _last_call[0])
    if wait > 0:
        time.sleep(wait)
    resp = recent_news(ticker, days=4, limit=200, as_of=d)
    if not resp.get("cached"):
        _last_call[0] = time.time()
    if resp.get("error"):
        return None, 0
    items = [it for it in relevant_items(resp.get("items") or [], ticker, name, lookup_name=False)
             if it.get("relevant")]
    n = sum(1 for it in items if _session_of(it.get("datetime") or "") == d)
    return n > 0, n


def run(tickers: list[str], as_of: str, seed: int = 7) -> dict:
    from argos.data.ohlcv_loader import load_many
    from argos.explain import _frame
    from argos.positions.sectors import company_name, etf_for, sector_of
    from argos.triggers.scheduled import _historical_earnings_dates

    rng = random.Random(seed)
    per: dict[str, dict] = {}
    for t in tickers:
        etf = etf_for(sector_of(t))
        wins = load_many([t, "SPY"] + ([etf] if etf else []), as_of, lookback_days=1100)
        fr = {k: _frame(w) for k, w in wins.items() if w and not w.get("error")}
        if t not in fr or "SPY" not in fr:
            per[t] = {"error": "price history unavailable"}
            continue
        z = walk_forward_z(fr[t]["Close"], fr["SPY"]["Close"], fr[etf]["Close"] if etf in fr else None)
        earn = {d.strftime("%Y-%m-%d") for d in _historical_earnings_dates(t)}
        name = company_name(t)

        ev = z[z["z"].abs() >= Z_EVENT]
        quiet = z[z["z"].abs() < Z_CONTROL]
        ctrl = quiet.iloc[sorted(rng.sample(range(len(quiet)), min(len(ev), len(quiet))))]
        recent_cut = z["date"].iloc[-HEADLINE_SESSIONS] if len(z) >= HEADLINE_SESSIONS else z["date"].iloc[0]

        def score(frame: pd.DataFrame, label: str) -> list[dict]:
            rows = []
            for d, own, zz in frame[["date", "own_pct", "z"]].itertuples(index=False):
                e = d in earn or _prev_session(d) in earn
                h, nh = (headline_on(t, d, name) if d >= recent_cut else (None, 0))
                rows.append({"date": d, "set": label, "own_pct": round(own, 2), "z": round(zz, 2),
                             "earnings": e, "headline": h, "n_headlines": nh})
            return rows

        rows = score(ev, "event") + score(ctrl, "control")
        per[t] = {"sector_etf": etf, "name": name, "sessions": int(len(z)),
                  "period": [z["date"].iloc[0], z["date"].iloc[-1]], "headline_from": recent_cut,
                  "n_earnings_dates": len(earn), "days": rows}
        print(f"{t}: {len(ev)} unusual days of {len(z)} sessions", flush=True)
    return {"as_of": as_of, "tickers": tickers, "fit_n": FIT_N, "refit": REFIT, "z_event": Z_EVENT,
            "z_control": Z_CONTROL, "seed": seed,
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "per_ticker": per}


def _rate(rows: list[dict], key: str) -> tuple[int, int]:
    known = [r for r in rows if r[key] is not None]
    return sum(1 for r in known if r[key]), len(known)


def _wilson(k: int, n: int) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    zc = 1.96
    p = k / n
    den = 1 + zc ** 2 / n
    c = (p + zc ** 2 / (2 * n)) / den
    h = zc * ((p * (1 - p) / n + zc ** 2 / (4 * n * n)) ** 0.5) / den
    return (max(0.0, c - h), min(1.0, c + h))


def summarize(res: dict) -> dict:
    table = []
    pooled: dict[str, list[dict]] = {"event": [], "control": []}
    for t, p in res["per_ticker"].items():
        if p.get("error"):
            table.append({"ticker": t, "error": p["error"]})
            continue
        row = {"ticker": t}
        for s in ("event", "control"):
            rs = [r for r in p["days"] if r["set"] == s]
            pooled[s] += rs
            for key in ("earnings", "headline"):
                k, n = _rate(rs, key)
                row[f"{s}_{key}"] = [k, n]
            either = [r for r in rs if r["headline"] is not None]
            row[f"{s}_either"] = [sum(1 for r in either if r["earnings"] or r["headline"]), len(either)]
        table.append(row)
    pool = {}
    for s, rs in pooled.items():
        for key in ("earnings", "headline"):
            k, n = _rate(rs, key)
            pool[f"{s}_{key}"] = [k, n, *_wilson(k, n)]
        either = [r for r in rs if r["headline"] is not None]
        k = sum(1 for r in either if r["earnings"] or r["headline"])
        pool[f"{s}_either"] = [k, len(either), *_wilson(k, len(either))]
    return {"per_ticker": table, "pooled": pool}


def _f(kn: list) -> str:
    k, n = kn[0], kn[1]
    return f"{k}/{n} ({k / n:.0%})" if n else "—"


def render_md(res: dict, summ: dict) -> str:
    L = ["# Unusual stock-specific moves: how many have a dated catalyst?", "",
         f"Generated {res['generated_at']} · as of {res['as_of']} · tickers {', '.join(res['tickers'])} · "
         f"walk-forward β (fit {res['fit_n']} sessions, refit every {res['refit']}) · "
         f"event = |own z| ≥ {res['z_event']}, control = seeded sample of |own z| < {res['z_control']} days, same size.",
         "", "Zero LLM tokens. Produced by `scripts/explain_coverage.py`.", "",
         "| ticker | sessions | unusual days | earnings ± 1 session (event / control) | "
         "company headline same session (event / control) | either (event / control) |",
         "|---|---:|---:|---|---|---|"]
    for row in summ["per_ticker"]:
        t = row["ticker"]
        if row.get("error"):
            L.append(f"| {t} | — | — | {row['error']} | | |")
            continue
        p = res["per_ticker"][t]
        n_ev = sum(1 for r in p["days"] if r["set"] == "event")
        L.append(f"| {t} | {p['sessions']} | {n_ev} | {_f(row['event_earnings'])} / {_f(row['control_earnings'])} | "
                 f"{_f(row['event_headline'])} / {_f(row['control_headline'])} | "
                 f"{_f(row['event_either'])} / {_f(row['control_either'])} |")
    po = summ["pooled"]

    def ci(x: list) -> str:
        return f"{_f(x)}, 95% CI {x[2]:.0%}–{x[3]:.0%}" if x[1] else "—"
    L += ["", "**Pooled**", "",
          f"- earnings: events {ci(po['event_earnings'])} · controls {ci(po['control_earnings'])}",
          f"- company headline: events {ci(po['event_headline'])} · controls {ci(po['control_headline'])}",
          f"- either (headline window only): events {ci(po['event_either'])} · controls {ci(po['control_either'])}",
          "", "Caveats:",
          "- Headline coverage uses only the last ~230 sessions (Finnhub free-tier history); earnings use the full period.",
          "- A same-session headline can be a report *of* the move (\"shares fall 6%\") rather than its cause, so "
          "headline rates are an upper bound on explained moves.",
          "- Company-name matching misses news about customers, suppliers or peers that moved the stock.",
          "- Descriptive statistic, small n per ticker; read the pooled row and its interval, not single tickers.",
          ""]
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tickers", default=None)
    ap.add_argument("--as-of", default=None)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args(argv)
    from argos.market_calendar import last_completed_session
    tickers = ([t.strip().upper() for t in a.tickers.split(",") if t.strip()] if a.tickers
               else json.loads((REPO / "data/universe/nasdaq_focus.json").read_text())["tickers"])
    as_of = a.as_of or last_completed_session().isoformat()
    res = run(tickers, as_of, a.seed)
    summ = summarize(res)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "summary.json").write_text(json.dumps({**res, "summary": summ}, indent=2), encoding="utf-8")
    md = render_md(res, summ)
    (OUT_DIR / "summary.md").write_text(md, encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
