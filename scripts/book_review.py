"""C1: does an LLM review of the ranked book add value? (docs/plan/edge_hunt.md, pre-registered)

One call per pick of the 2026 mid-cap monthly books. The reviewer sees the side, the rank, the earnings
calendar, recent returns and 14 days of headlines to the 16:00 ET close, and answers KEEP or DROP.

    python scripts/book_review.py --plan        # books, picks, call count and token estimate; no calls
    python scripts/book_review.py --fetch       # warm the headline cache (Finnhub), count headlines; no LLM
    python scripts/book_review.py --run         # the calls (budget-guarded, resumable)
    python scripts/book_review.py --report      # reports/experiments/book_review.md
"""
from __future__ import annotations

import argparse
import json
import os
import pickle
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Optional

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
LOG = REPO / "logs" / "experiments" / "book_review.jsonl"
REPORT = REPO / "reports" / "experiments" / "book_review.md"
MID_PANEL = REPO / "data" / "cache" / "signal_panel_mid" / "panel.pkl"
WINDOW = ("2026-01-01", "2026-12-31")
FRAC = 0.10
NEWS_DAYS = 14
MAX_HEADLINES = 40
OUT_TOKENS = 350
CHARS_PER_TOKEN = 3.0
MIN_DROPS = 20
COST = 0.20
FORCED_ENV = {"EXPERIMENT_PIN_MODELS": "1", "LLM_CACHE_ENABLED": "0"}


# ── books and picks ─────────────────────────────────────────────────────────

def book_dates(t: pd.DataFrame, start: str, end: str, universe: str = "mid") -> list[str]:
    """Monthly book dates (28+ days apart) whose 1-month outcome is known for at least 90% of the universe."""
    t = t[(t.universe == universe) & (t.date >= start) & (t.date <= end)]
    known = t.groupby("date").r.apply(lambda s: s.notna().mean())
    out, last = [], None
    for d in sorted(t.date.unique()):
        if last is None or d - last >= pd.Timedelta(days=28):
            last = d
            if known[d] >= 0.9:
                out.append(pd.Timestamp(d).strftime("%Y-%m-%d"))
    return out


def picks(t: pd.DataFrame, date: str, frac: float = FRAC, universe: str = "mid") -> list[dict]:
    g = t[(t.universe == universe) & (t.date == pd.Timestamp(date))].dropna(subset=["score"])
    g = g.sort_values("score", ascending=False).reset_index(drop=True)
    n, k = len(g), max(1, int(round(len(g) * frac)))
    mean_r = float(g.r.mean())
    out = []
    for side, part in (("long", g.head(k)), ("short", g.tail(k).iloc[::-1])):
        for row in part.itertuples():
            sign = 1 if side == "long" else -1
            out.append({"ticker": row.ticker, "date": date, "side": side, "rank": int(row.Index) + 1, "n": n,
                        "r": float(row.r), "universe_mean_r": mean_r, "outcome": sign * (float(row.r) - mean_r)})
    return out


# ── prompt ──────────────────────────────────────────────────────────────────

SYSTEM = """You review one pick of a quantitative stock book before it is placed.

The book ranks about 180 US mid-cap stocks against each other each month with a model (no LLM). It buys the top
tenth and sells short the bottom tenth, and is judged on whether its longs beat its shorts over the next month.
Out of sample (2016-2026) that ranking earned about +1% a month net. It already uses: past returns over every
horizon, volatility, volume, distance from moving averages and highs, the earnings calendar and the last
earnings-day reaction and surprise, and analyst rating and price-target changes. Those are NOT reasons to drop.

DROP the pick only for specific information the model cannot see that makes this side likely wrong over the next
month, for example: an announced or pending acquisition (a target's price is pinned near the deal price), a
going-private deal, fraud or accounting problems, a guidance cut or pre-announcement, a regulatory or legal
decision, a bankruptcy or financing risk, a major contract won or lost, a spin-off or index event. Otherwise KEEP.
Cite the headline ids you relied on. Keep is the default; most picks should be kept."""


class BookReview(BaseModel):
    decision: Literal["keep", "drop"]
    confidence: float = Field(ge=0.0, le=1.0, description="Probability that your decision is right")
    event: str = Field(description="The specific event behind a DROP, or 'none'")
    cited: list[str] = Field(default_factory=list, description="Headline ids you relied on")
    reasoning: str


def _num(x) -> Optional[float]:
    try:
        v = float(x)
        return v if np.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def messages(pick: dict, row: dict, heads: list[dict]) -> tuple[str, str]:
    side = "LONG (we buy it, expecting it to beat the other stocks)" if pick["side"] == "long" else \
        "SHORT (we sell it short, expecting it to trail the other stocks)"
    facts = []
    for k, label in (("r21", "return over the last month"), ("r63", "return over the last 3 months")):
        if _num(row.get(k)) is not None:
            facts.append(f"{label}: {float(row[k]):+.1f}%")
    to, since = _num(row.get("bars_to_earn")), _num(row.get("bars_since_earn"))
    if to is not None and 0 < to <= 10:
        facts.append(f"next earnings report in {to:.0f} sessions")
    if since is not None and since <= 21:
        facts.append(f"last earnings report {since:.0f} sessions ago"
                     + (f", reaction {float(row['last_ear']):+.1f}%" if _num(row.get("last_ear")) is not None else ""))
    news = "\n".join(f"{h['id']} [{h['date']}, {h['source']}] {h['headline']}" for h in heads) or "(no headlines about the company)"
    user = (f"Stock: {pick['ticker']}\nDate: {pick['date']} (decision at the close)\n"
            f"Side in the book: {side}\nModel rank: {pick['rank']} of {pick['n']}\n"
            f"Known facts: {'; '.join(facts) or 'none'}\n\n"
            f"Headlines about the company, last {NEWS_DAYS} days to the close, newest first:\n{news}\n\n"
            "KEEP or DROP this pick?")
    return SYSTEM, user


def headlines(ticker: str, date: str) -> tuple[list[dict], dict]:
    from event_forecast import _close_utc
    from argos.data import news
    res = news.recent_news(ticker, days=NEWS_DAYS, limit=100_000, as_of=date)
    if res.get("error"):
        raise RuntimeError(f"news for {ticker} {date}: {res['error']}")
    items = res.get("items") or []
    cut = _close_utc(date)
    before = [i for i in items if (i.get("datetime") or "") <= cut]
    about = news.relevant_items([dict(i) for i in before], ticker)
    seen, kept = set(), []
    for i in sorted(about, key=lambda i: i.get("datetime") or "", reverse=True):
        key = " ".join((i.get("headline") or "").lower().split())
        if key and key not in seen:
            seen.add(key)
            kept.append(i)
    heads = [{"id": f"H{k}", "date": (i.get("datetime") or "")[:10], "source": i.get("source") or "",
              "headline": " ".join(i["headline"].split())} for k, i in enumerate(kept[:MAX_HEADLINES], 1)]
    return heads, {"in_window": len(items), "after_close": len(items) - len(before), "about": len(about), "shown": len(heads)}


# ── scoring ─────────────────────────────────────────────────────────────────

def kept_vs_dropped(rows: list[dict], n_perm: int = 10_000, seed: int = 7) -> dict:
    """Mean outcome of kept minus dropped picks; p from shuffling drop labels within each book."""
    df = pd.DataFrame(rows)
    drop = (df.decision == "drop").to_numpy()
    y = df.outcome.to_numpy(dtype=float)
    n_drop = int(drop.sum())
    if n_drop == 0 or n_drop == len(df):
        return {"diff": None, "p": None, "n_drop": n_drop, "n": len(df), "verdict": "inconclusive"}
    diff = float(y[~drop].mean() - y[drop].mean())
    rng = np.random.default_rng(seed)
    groups = [np.flatnonzero((df.date == d).to_numpy()) for d in df.date.unique()]
    hits = 0
    for _ in range(n_perm):
        m = np.zeros(len(df), dtype=bool)
        for g in groups:
            k = int(drop[g].sum())
            if k:
                m[rng.choice(g, k, replace=False)] = True
        hits += (y[~m].mean() - y[m].mean()) >= diff - 1e-12
    p = (hits + 1) / (n_perm + 1)
    verdict = "inconclusive" if n_drop < MIN_DROPS else ("pass" if diff > 0 and p < 0.05 else "fail")
    return {"diff": diff, "p": float(p), "n_drop": n_drop, "n": len(df), "verdict": verdict,
            "kept_mean": float(y[~drop].mean()), "dropped_mean": float(y[drop].mean())}


def book_effect(rows: list[dict]) -> list[dict]:
    """Per book: net spread of the full book vs the book with the dropped picks removed."""
    df = pd.DataFrame(rows)
    out = []
    for d, g in df.groupby("date"):
        def spread(x):
            lg, sh = x[x.side == "long"].r, x[x.side == "short"].r
            return float(lg.mean() - sh.mean() - COST) if len(lg) and len(sh) else float("nan")
        out.append({"date": d, "full": spread(g), "reviewed": spread(g[g.decision == "keep"]),
                    "dropped": int((g.decision == "drop").sum())})
    return out


# ── run ─────────────────────────────────────────────────────────────────────

def all_picks() -> list[dict]:
    from argos.learn import ranker
    t = ranker.load_table()
    return [p for d in book_dates(t, *WINDOW) for p in picks(t, d)]


def panel_rows() -> dict:
    P = pickle.load(open(MID_PANEL, "rb"))  # local cache written by edge_replicate.py --build on this machine
    P["d"] = P.date.dt.strftime("%Y-%m-%d")
    return {(r["ticker"], r["d"]): r for r in P.to_dict("records")}


def done() -> dict:
    out = {}
    if LOG.exists():
        for line in LOG.read_text(encoding="utf-8").splitlines():
            if line.strip():
                x = json.loads(line)
                out[(x["ticker"], x["date"])] = x
    return out


def run(fetch_only: bool = False, plan_only: bool = False) -> None:
    from argos.budget import remaining_today
    from argos.model_router import get_llm, token_config
    from argos.token_usage import snapshot, start_decision
    from event_forecast import _git_sha
    os.environ.update(FORCED_ENV)
    ps, rows, prev = all_picks(), panel_rows(), done()
    dates = sorted({p["date"] for p in ps})
    print(f"{len(dates)} books {dates[0]}..{dates[-1]}, {len(ps)} picks")
    if plan_only:
        est = sum(int(len("".join(messages(p, rows.get((p["ticker"], p["date"]), {}), [{"id": "H1", "date": "", "source": "", "headline": "x" * 90}] * 20))) / CHARS_PER_TOKEN) + OUT_TOKENS for p in ps)
        print(f"~{est:,} tokens for {len(ps)} calls (assuming ~20 headlines each); "
              f"remaining today: {remaining_today()}")
        return
    LOG.parent.mkdir(parents=True, exist_ok=True)
    sha, n_heads = _git_sha(), []
    for p in ps:
        key = (p["ticker"], p["date"])
        if not fetch_only and key in prev and not prev[key].get("error"):
            continue
        try:
            heads, meta = headlines(p["ticker"], p["date"])
        except RuntimeError as e:
            if not fetch_only:
                with LOG.open("a", encoding="utf-8") as f:
                    f.write(json.dumps({**p, "error": str(e)[:500]}) + "\n")
            print(f"NEWS ERROR {p['ticker']} {p['date']}: {e}", flush=True)
            continue
        if fetch_only:
            n_heads.append(meta["shown"])
            time.sleep(1.1)
            continue
        s, u = messages(p, rows.get(key, {}), heads)
        est = int((len(s) + len(u)) / CHARS_PER_TOKEN) + OUT_TOKENS
        rem = remaining_today()
        if rem is not None and rem < est:
            print(f"budget: {rem} tokens left today; stopping (re-run to resume)")
            return
        rec = {**{k: v for k, v in p.items() if k not in ("r", "outcome", "universe_mean_r")},
               "system": s, "user": u, "headlines": heads, "headline_counts": meta, "estimate_tokens": est}
        start_decision()
        t0 = time.time()
        try:
            out = get_llm("event_reader").with_structured_output(BookReview).invoke([("system", s), ("user", u)])
            rec["output"] = out.model_dump()
        except Exception as e:  # noqa: BLE001 — journalled as-is, never retried
            rec["error"] = f"{type(e).__name__}: {e}"[:500]
        rec.update(tokens=snapshot(), duration_s=round(time.time() - t0, 2), argos_version=sha, token_config=token_config(),
                   env={k: os.environ.get(k) for k in FORCED_ENV}, at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
        with LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, default=str) + "\n")
        tok = sum(v.get("total_tokens", 0) for v in (rec.get("tokens") or {}).values())
        o = rec.get("output") or {}
        print(f"{p['date']} {p['side']:5s} #{p['rank']:3d} {p['ticker']:5s} {o.get('decision', 'ERR'):4s} "
              f"{o.get('confidence', 0):.2f} {(o.get('event') or '')[:60]}  ({tok:,} tok)"
              + (f"  ERROR {rec['error'][:100]}" if rec.get("error") else ""), flush=True)
    if fetch_only and n_heads:
        print(f"headlines shown per pick: median {int(np.median(n_heads))}, zero for {sum(x == 0 for x in n_heads)} of {len(n_heads)}")


def report() -> None:
    truth = {(p["ticker"], p["date"]): p for p in all_picks()}
    recs = [x for x in done().values() if not x.get("error") and (x["ticker"], x["date"]) in truth]
    rows = [{**truth[(x["ticker"], x["date"])], "decision": x["output"]["decision"],
             "confidence": x["output"]["confidence"], "event": x["output"].get("event")} for x in recs]
    errors = sum(1 for x in done().values() if x.get("error"))
    tokens = sum(sum(v.get("total_tokens", 0) for v in (x.get("tokens") or {}).values()) for x in done().values())
    res = kept_vs_dropped(rows)
    eff = book_effect(rows)
    L = ["# C1: LLM review of the ranked book (pre-registered in docs/plan/edge_hunt.md)", "",
         f"{len(rows)} picks reviewed in {len(eff)} monthly 2026 mid-cap books; {errors} errors; {tokens:,} tokens. "
         "Outcome = side x (1-month return minus the 184-stock average). Preliminary (about 11 books).", "",
         f"- Dropped {res['n_drop']} of {res['n']} picks.",
         (f"- Kept picks {res['kept_mean']:+.2f}% vs dropped {res['dropped_mean']:+.2f}%: difference {res['diff']:+.2f} pts, "
          f"permutation p = {res['p']:.3f}. **Verdict: {res['verdict'].upper()}**" if res["diff"] is not None
          else f"- **Verdict: {res['verdict'].upper()}** (nothing to compare)"), "",
         "| book | picks dropped | full book net spread % | reviewed book net spread % |", "|---|---:|---:|---:|"]
    for e in eff:
        L.append(f"| {e['date']} | {e['dropped']} | {e['full']:+.2f} | {e['reviewed']:+.2f} |")
    if eff:
        L.append(f"| mean | | {np.nanmean([e['full'] for e in eff]):+.2f} | {np.nanmean([e['reviewed'] for e in eff]):+.2f} |")
    dropped = [r for r in rows if r["decision"] == "drop"]
    if dropped:
        L += ["", "Dropped picks:", "", "| book | side | stock | conf | outcome % | event |", "|---|---|---|---:|---:|---|"]
        for r in sorted(dropped, key=lambda r: (r["date"], r["side"])):
            L.append(f"| {r['date']} | {r['side']} | {r['ticker']} | {r['confidence']:.2f} | {r['outcome']:+.1f} | {(r['event'] or '')[:80]} |")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()
    from dotenv import load_dotenv
    load_dotenv(REPO / ".env", override=True)
    if a.plan:
        run(plan_only=True)
    if a.fetch:
        run(fetch_only=True)
    if a.run:
        run()
    if a.report:
        report()
