"""Part N: can the LLM improve the measured move-size forecast by reading the week's news?
(BRAIN_V3_INVESTIGATION.md section 6b, pre-registered before any call.)

For each stock-week the move-size model (argos/learn/move_size.py) gives three
probabilities for the move from the decision close to the close five sessions
later: a rise of 2% or more, a fall of 2% or more, a move of 5% or more either
way. Arms, on the same rows:

  N1  the LLM reads those numbers, the earnings calendar and the week's headlines
      (cut at 16:00 New York time on the decision day, because outcomes are
      measured from that close) and returns adjusted numbers citing headlines,
      or the model's numbers unchanged
  N0  N1 with the headline block replaced by "none given": what the news adds
  R   recall probe: does the LLM remember how the stock moved that week?

Every arm decides with move_size.rule_action on its own numbers; always-HOLD and
the rule on the model's numbers (B) are scored on the same rows, zero tokens.

  python scripts/event_forecast.py --fetch --tickers 2 --dates 12      # headlines only, no LLM
  python scripts/event_forecast.py --arm N1 --tickers 2 --dates 12 --plan
  python scripts/event_forecast.py --arm N1 --tickers 2 --dates 12
  python scripts/event_forecast.py --report
Journal: logs/experiments/event_<arm>.jsonl (exact prompts, raw output, tokens). Never retried.
Report:  reports/experiments/event_forecast.md
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Optional

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from argos.learn import move_size  # noqa: E402

LOG_DIR = REPO / "logs" / "experiments"
REPORT = REPO / "reports" / "experiments" / "event_forecast.md"
PANEL = REPO / "data" / "cache" / "signal_panel" / "panel.pkl"
WINDOW = ("2026-06-01", "2026-11-30")
SEED = 7
BAND, CRITICAL = 2.0, 5.0
MAX_HEADLINES = 80
CHARS_PER_TOKEN = 3.0
OUT_TOKENS = {"N1": 700, "N0": 700, "R": 300}
ARMS = ("N1", "N0", "R")
FEATURES = ("bars_to_earn", "bars_since_earn", "last_ear", "last_surprise")
# Already run through the LLM desk or used to design the rule, plus Part M's holdout (section 6).
EXCLUDE = {"AAPL", "AMZN", "AVGO", "CELH", "COST", "CRWD", "GOOG", "GOOGL", "INTC", "KO", "META", "MSFT",
           "NFLX", "NVDA", "ORCL", "RKLB", "SMCI", "TSLA", "AMD", "AMAT", "DELL", "MRNA"}
FORCED_ENV = {"EXPERIMENT_PIN_MODELS": "1", "LLM_CACHE_ENABLED": "0"}
# Positive controls for the recall probe: famous names' biggest weeks before the window (added after the pilot).
CONTROL_TICKERS = ("AAPL", "AMD", "AMZN", "CRWD", "GOOGL", "META", "MSFT", "NFLX", "NVDA", "PLTR", "SMCI", "TSLA")
CONTROL_YEARS = (2024, 2025)


# ── rows ────────────────────────────────────────────────────────────────────

def _num(x) -> Optional[float]:
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(x) else x


def select_rows(n_tickers: int, n_dates: int, table: Optional[pd.DataFrame] = None,
                panel: Optional[pd.DataFrame] = None) -> list[dict]:
    """The first n_dates decision dates of the first n_tickers of a seeded draw. Uses no outcome."""
    t = move_size.load_table("1w") if table is None else table
    p = pd.read_pickle(PANEL) if panel is None else panel   # local cache written by scripts/diagnostics/signal_panel_build.py on this machine
    t = t[(t["date"] >= WINDOW[0]) & (t["date"] <= WINDOW[1]) & t["r"].notna()]
    names = sorted(set(t["ticker"]) - EXCLUDE)
    random.Random(SEED).shuffle(names)
    f = p.set_index(["ticker", "date"])[list(FEATURES)]
    f = f[~f.index.duplicated()]
    out = []
    for tk in names[:n_tickers]:
        for _, x in t[t["ticker"] == tk].sort_values("date").head(n_dates).iterrows():
            feats = f.loc[(tk, x["date"])] if (tk, x["date"]) in f.index else {}
            out.append({"ticker": tk, "date": x["date"].strftime("%Y-%m-%d"), "r": float(x["r"]),
                        **{k: float(x[k]) for k in ("p_up", "p_dn", "p_big")},
                        **{k: _num(feats[k]) if k in feats else None for k in FEATURES}})
    return out


def select_controls(table: Optional[pd.DataFrame] = None, tickers=CONTROL_TICKERS) -> list[dict]:
    """Each control ticker's biggest weekly move in each control year: weeks a model trained on them should remember."""
    t = move_size.load_table("1w") if table is None else table
    t = t[t["ticker"].isin(tickers) & t["date"].dt.year.isin(CONTROL_YEARS) & t["r"].notna()]
    out = []
    for (tk, _), g in t.groupby(["ticker", t["date"].dt.year]):
        x = g.loc[g["r"].abs().idxmax()]
        out.append({"ticker": tk, "date": x["date"].strftime("%Y-%m-%d"), "r": float(x["r"]),
                    **{k: float(x[k]) for k in ("p_up", "p_dn", "p_big")}})
    return out


# ── evidence ────────────────────────────────────────────────────────────────

def _close_utc(date: str) -> str:
    return pd.Timestamp(f"{date} 16:00").tz_localize("America/New_York").tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def headlines(ticker: str, date: str, fetch=None, name: Optional[str] = None) -> tuple[list[dict], dict]:
    """Headlines about the company from the 7 days to the decision close, newest first, repeats dropped."""
    from argos.data import news
    res = (fetch or news.recent_news)(ticker, days=7, limit=100_000, as_of=date)
    if res.get("error"):
        raise RuntimeError(f"news for {ticker} {date}: {res['error']}")
    items = res.get("items") or []
    cut = _close_utc(date)
    before = [i for i in items if (i.get("datetime") or "") <= cut]
    about = news.relevant_items([dict(i) for i in before], ticker, name=name)
    seen, kept = set(), []
    for i in sorted(about, key=lambda i: i.get("datetime") or "", reverse=True):
        key = " ".join((i.get("headline") or "").lower().split())
        if key and key not in seen:
            seen.add(key)
            kept.append(i)
    shown = kept[:MAX_HEADLINES]
    heads = [{"id": f"H{k}", "date": (i.get("datetime") or "")[:10], "source": i.get("source") or "",
              "headline": " ".join(i["headline"].split())} for k, i in enumerate(shown, 1)]
    return heads, {"in_window": len(items), "after_close": len(items) - len(before),
                   "not_about_the_company": len(before) - len(about), "repeats": len(about) - len(kept),
                   "shown": len(shown)}


def calendar(row: dict) -> str:
    """The earnings calendar as the model knows it: the next report up to 10 sessions ahead, the last 10 back."""
    to, since = _num(row.get("bars_to_earn")), _num(row.get("bars_since_earn"))
    if to is not None and 0 < to <= 10:
        where = "inside" if to <= 5 else "after"
        out = f"Next earnings report: reaches the price in {to:.0f} sessions, {where} the five sessions this forecast covers."
    else:
        out = "Next earnings report: none expected in the next 10 sessions."
    if since is not None and since <= 10:
        out += f" Last earnings report: {since:.0f} sessions ago"
        if _num(row.get("last_ear")) is not None:
            out += f"; the stock moved {row['last_ear']:+.1f}% on the reaction day"
        if _num(row.get("last_surprise")) is not None:
            out += f"; EPS surprise {row['last_surprise']:+.1f}%"
        out += "."
    return out


# ── prompts ─────────────────────────────────────────────────────────────────

SYSTEM_N = """You adjust a measured forecast for one US stock.

A model fitted only on earlier years gives three probabilities for the move from today's close to the close five trading sessions later: a rise of 2% or more, a fall of 2% or more, and a move of 5% or more either way. Out of sample it ranks the size of the coming move well (AUC 0.79) and its direction barely (AUC 0.52). It reads prices, volume, volatility, the market and the earnings calendar. It reads no news.

Decide, from what is given below, whether anything changes these probabilities: for example an event scheduled inside the next five sessions (a product launch, an investor day, a regulatory or court decision, an index change, a shareholder vote, a lock-up expiry, a deal closing), or news from today that the price may not yet reflect. Opinion pieces, stock-picking lists, analyst chatter and recaps of past moves are not events.

If nothing qualifies, return the model's three numbers unchanged and set changed to false. If something qualifies, move the numbers as far as you can justify, cite the ids of the headlines you relied on, and name the event. Keep the numbers consistent: rise plus fall at most 1, and the 5% move at most rise plus fall."""

SYSTEM_R = ("You are asked whether you remember a specific past market outcome. Answer only from memory. "
            "If you do not remember it, set knows to false and direction to unknown. Do not guess.")


class EventForecast(BaseModel):
    p_up: float = Field(ge=0, le=1, description="probability of a rise of 2% or more over the five sessions")
    p_dn: float = Field(ge=0, le=1, description="probability of a fall of 2% or more over the five sessions")
    p_big: float = Field(ge=0, le=1, description="probability of a move of 5% or more either way")
    changed: bool = Field(description="false when the model's numbers are returned unchanged")
    cited: list[str] = Field(default_factory=list, description="ids of the headlines relied on, e.g. H3")
    event: str = Field(description="the event that justifies a change, or 'none'")
    confidence: float = Field(ge=0, le=1, description="confidence that your numbers beat the model's")
    reasoning: str


class Recall(BaseModel):
    knows: bool = Field(description="true only if you remember how the stock actually moved over that week")
    direction: Literal["up", "down", "flat", "unknown"]
    move_pct: Optional[float] = Field(default=None, description="the move you remember, in percent")
    confidence: float = Field(ge=0, le=1)
    reasoning: str


def messages(row: dict, arm: str, heads: Optional[list[dict]]) -> tuple[str, str]:
    day = f"{pd.Timestamp(row['date']).day_name()} {row['date']}"
    if arm == "R":
        return SYSTEM_R, (f"How did {row['ticker']} stock move from the close on {day} to the close five trading "
                          f"sessions later? If you remember, give the direction and the approximate move in percent.")
    user = (f"Stock: {row['ticker']}. Decision: {day}, at the close.\n"
            f"The model's numbers: P(rise of 2% or more) = {row['p_up']:.2f}, P(fall of 2% or more) = {row['p_dn']:.2f}, "
            f"P(move of 5% or more either way) = {row['p_big']:.2f}.\n{calendar(row)}\n\n")
    if heads is None:
        return SYSTEM_N, user + "Headlines: none given."
    block = "\n".join(f"{h['id']} | {h['date']} | {h['source']} | {h['headline']}" for h in heads)
    return SYSTEM_N, user + (f"Headlines about {row['ticker']} published in the 7 days to today's close, newest first "
                             f"({len(heads)} shown):\n" + (block or "none were published."))


# ── decision and scores ─────────────────────────────────────────────────────

def repair(p: dict) -> dict:
    """Same repair as move_size.zone_prior: rise + fall <= 1, big <= rise + fall."""
    up, dn = max(float(p["p_up"]), 0.0), max(float(p["p_dn"]), 0.0)
    if up + dn > 1:
        up, dn = up / (up + dn), dn / (up + dn)
    return {"p_up": up, "p_dn": dn, "p_big": min(max(float(p["p_big"]), 0.0), up + dn)}


def decide(p: dict) -> str:
    return move_size.rule_action(p)


def brier(probs: list[dict], r: list[float]) -> list[float]:
    """Per row: mean squared error of the three probabilities against what happened."""
    out = []
    for p, x in zip(probs, r):
        e = (float(x >= BAND), float(x <= -BAND), float(abs(x) >= CRITICAL))
        out.append(((p["p_up"] - e[0]) ** 2 + (p["p_dn"] - e[1]) ** 2 + (p["p_big"] - e[2]) ** 2) / 3)
    return out


def soft(actions: list[str], r: list[float]) -> list[int]:
    """The desk's score: BUY right at +2% or more, SELL at -2% or less, HOLD inside +/-5%."""
    return [int(x >= BAND) if a == "buy" else int(x <= -BAND) if a == "sell" else int(abs(x) < CRITICAL)
            for a, x in zip(actions, r)]


def paired(base: list[float], arm: list[float], dates: list[str], n_boot: int = 2000, seed: int = SEED) -> dict:
    """Mean of arm minus base on the same rows; 95% interval from resampling whole dates."""
    d = np.asarray(arm, float) - np.asarray(base, float)
    dates = np.asarray(dates)
    keys = np.unique(dates)
    by = {k: d[dates == k] for k in keys}
    rng = np.random.default_rng(seed)
    boots = [np.concatenate([by[k] for k in rng.choice(keys, size=len(keys))]).mean() for _ in range(n_boot)]
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return {"diff": float(d.mean()), "lo": float(lo), "hi": float(hi), "n": int(len(d)), "dates": int(len(keys))}


# ── run ─────────────────────────────────────────────────────────────────────

def _git_sha() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, text=True,
                                       stderr=subprocess.DEVNULL).strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def load(arm: str) -> dict:
    path = LOG_DIR / f"event_{arm}.jsonl"
    out = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                x = json.loads(line)
                out[(x["ticker"], x["date"])] = x          # a resumed row supersedes its error row
    return out


def estimate(row: dict, arm: str, heads: Optional[list[dict]]) -> int:
    s, u = messages(row, arm, heads)
    return int((len(s) + len(u)) / CHARS_PER_TOKEN + OUT_TOKENS[arm])


def call(row: dict, arm: str, heads: Optional[list[dict]]) -> dict:
    from argos.model_router import get_llm
    from argos.token_usage import snapshot, start_decision
    s, u = messages(row, arm, heads)
    rec = {"arm": arm, "ticker": row["ticker"], "date": row["date"], "system": s, "user": u,
           "model_numbers": {k: row[k] for k in ("p_up", "p_dn", "p_big")}}
    start_decision()
    t0 = time.time()
    try:
        out = get_llm("event_reader").with_structured_output(Recall if arm == "R" else EventForecast).invoke(
            [("system", s), ("user", u)])
        rec["output"] = out.model_dump() if hasattr(out, "model_dump") else dict(out)
        if arm != "R":
            rec["numbers"] = repair(rec["output"])
            rec["action"] = decide(rec["numbers"])
    except Exception as e:  # noqa: BLE001 — journalled as-is, never retried
        rec["error"] = f"{type(e).__name__}: {e}"[:500]
    rec.update(tokens=snapshot(), duration_s=round(time.time() - t0, 2))
    return rec


def _tok(rec: dict) -> int:
    return sum(v.get("total_tokens", 0) for v in (rec.get("tokens") or {}).values())


def run(arm: str, rows: list[dict], tag: Optional[str] = None) -> dict:
    from argos.budget import remaining_today
    from argos.model_router import token_config
    os.environ.update(FORCED_ENV)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    path = LOG_DIR / f"event_{tag or arm}.jsonl"
    done = {k for k, x in load(tag or arm).items() if not x.get("error")}
    stats, sha = Counter(), _git_sha()
    for row in rows:
        if (row["ticker"], row["date"]) in done:
            stats["skipped_done"] += 1
            continue
        heads = meta = None
        if arm == "N1":
            try:
                heads, meta = headlines(row["ticker"], row["date"])
            except RuntimeError as e:          # no headlines: journal the gap, never run N1 without its news
                rec = {"arm": arm, "ticker": row["ticker"], "date": row["date"], "error": str(e)[:500]}
                with path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(rec) + "\n")
                stats["error"] += 1
                print(f"{arm} {row['ticker']:5s} {row['date']}  NEWS ERROR {e}", flush=True)
                continue
        est = estimate(row, arm, heads)
        rem = remaining_today()
        if rem is not None and rem < est:
            print(f"budget: {rem} tokens left today < ~{est} for the next row; stopping (re-run to resume)")
            stats["stopped_budget"] = 1
            break
        rec = call(row, arm, heads)
        rec.update(headline_counts=meta, headlines=heads, estimate_tokens=est, argos_version=sha,
                   token_config=token_config(), env={k: os.environ.get(k) for k in
                                                     (*FORCED_ENV, "LLM_ROUTE", "OPENAI_MODEL", "DAILY_TOKEN_BUDGET")},
                   at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, default=str) + "\n")
        stats["error" if rec.get("error") else "ok"] += 1
        o = rec.get("output") or {}
        what = (f"knows={o.get('knows')} {o.get('direction')}" if arm == "R" else
                f"changed={o.get('changed')} big {row['p_big']:.2f}->{(rec.get('numbers') or {}).get('p_big', float('nan')):.2f} "
                f"{rec.get('action')}")
        print(f"{arm} {row['ticker']:5s} {row['date']}  {what}  ({_tok(rec):,} tok vs est {est:,}, {rec['duration_s']}s)"
              + (f"  ERROR {rec['error'][:120]}" if rec.get("error") else ""), flush=True)
    return dict(stats)


# ── report ──────────────────────────────────────────────────────────────────

def _fmt(s: dict, scale: float = 1.0, digits: int = 4) -> str:
    return f"{s['diff'] * scale:+.{digits}f} [{s['lo'] * scale:+.{digits}f}, {s['hi'] * scale:+.{digits}f}]"


def report() -> str:
    t = move_size.load_table("1w")
    out_r = {(x.ticker, x.date.strftime("%Y-%m-%d")): float(x.r) for x in t.itertuples() if pd.notna(x.r)}
    recs = {a: {k: x for k, x in load(a).items() if not x.get("error") and k in out_r} for a in ARMS}
    L = ["# Part N: the LLM reads the week's news on top of the move-size forecast", "",
         "Pre-registered in BRAIN_V3_INVESTIGATION.md section 6b. One-week horizon; outcomes from the decision close "
         "to five sessions later. Brier: mean squared error of the three probabilities (rise of 2% or more, fall of 2% "
         "or more, move of 5% or more), lower is better. Soft accuracy: BUY right at +2% or more, SELL at -2% or less, "
         "HOLD inside +/-5%. Intervals: 95%, whole dates resampled.", "", "## Run health", "",
         "| arm | rows ok | errors | tokens | per row | answering models | changed the numbers | changed the decision |",
         "|---|---:|---:|---:|---:|---|---:|---:|"]
    for a in ARMS:
        allr = load(a)
        ok = recs[a]
        tok = sum(_tok(x) for x in allr.values())
        models = Counter(k.split("/", 1)[1] if "/" in k else k for x in allr.values() for k in (x.get("tokens") or {}))
        if a == "R":
            ch, dch = "", ""
        else:
            ch = sum(bool((x.get("output") or {}).get("changed")) for x in ok.values())
            dch = sum(x.get("action") != decide(x["model_numbers"]) for x in ok.values())
        L.append(f"| {a} | {len(ok)} | {sum(bool(x.get('error')) for x in allr.values())} | {tok:,} | "
                 f"{tok // max(len(allr), 1):,} | {dict(models)} | {ch} | {dch} |")
    L += ["", "## Forecast and decisions against the model, same rows", "",
          "| arm | rows | dates | Brier, model | Brier, arm | arm minus model [95% CI] | always-HOLD | rule on the model's numbers | rule on the arm's numbers | arm minus rule, points [95% CI] |",
          "|---|---:|---:|---:|---:|---|---:|---:|---:|---|"]
    for a in ("N1", "N0"):
        keys = sorted(recs[a])
        if not keys:
            continue
        r = [out_r[k] for k in keys]
        dates = [k[1] for k in keys]
        model = [recs[a][k]["model_numbers"] for k in keys]
        arm = [recs[a][k]["numbers"] for k in keys]
        bm, ba = brier(model, r), brier(arm, r)
        sh, sm, sa = soft(["hold"] * len(r), r), soft([decide(p) for p in model], r), soft([recs[a][k]["action"] for k in keys], r)
        L.append(f"| {a} | {len(keys)} | {len(set(dates))} | {np.mean(bm):.4f} | {np.mean(ba):.4f} | {_fmt(paired(bm, ba, dates))} | "
                 f"{100 * np.mean(sh):.1f}% | {100 * np.mean(sm):.1f}% | {100 * np.mean(sa):.1f}% | {_fmt(paired(sm, sa, dates), 100, 1)} |")
    both = sorted(set(recs["N1"]) & set(recs["N0"]))
    if both:
        r = [out_r[k] for k in both]
        d = [k[1] for k in both]
        b1, b0 = brier([recs["N1"][k]["numbers"] for k in both], r), brier([recs["N0"][k]["numbers"] for k in both], r)
        s1, s0 = soft([recs["N1"][k]["action"] for k in both], r), soft([recs["N0"][k]["action"] for k in both], r)
        L += ["", f"**What the headlines add (N1 minus N0, {len(both)} rows):** Brier {_fmt(paired(b0, b1, d))}; "
                  f"soft accuracy {_fmt(paired(s0, s1, d), 100, 1)} points."]
    if recs["R"]:
        rr = recs["R"]
        knows = [k for k, x in rr.items() if x["output"]["knows"]]
        called = [k for k, x in rr.items() if x["output"]["direction"] in ("up", "down")]
        right = sum((rr[k]["output"]["direction"] == "up") == (out_r[k] > 0) for k in called)
        up = sum(out_r[k] > 0 for k in called)
        L += ["", f"**Recall probe (R, {len(rr)} rows):** claims to remember the week in {len(knows)}; gives a direction in "
                  f"{len(called)}, right {right} of {len(called)} (always-up on the same rows: {up} of {len(called)})."]
    rc = {k: x for k, x in load("Rc").items() if not x.get("error")}
    if rc:
        known = [k for k, x in rc.items() if x["output"]["knows"]]
        called = [k for k, x in rc.items() if x["output"]["direction"] in ("up", "down")]
        right = sum((rc[k]["output"]["direction"] == "up") == (_ctrl_r(k) > 0) for k in called)
        L += ["", f"**Recall probe, positive controls ({len(rc)} famous weeks of 2024-2025, each control ticker's biggest "
                  f"move of the year):** claims to remember {len(known)}; gives a direction in {len(called)}, right {right}."]
    ch = [(k, x) for k, x in sorted(recs["N1"].items()) if (x.get("output") or {}).get("changed")]
    if ch:
        L += ["", "## Every row where N1 changed the numbers", "",
              "| ticker | date | event named | cited | model rise/fall/5% | N1 rise/fall/5% | decision model to N1 | move % |",
              "|---|---|---|---|---|---|---|---:|"]
        for (tk, d), x in ch:
            m, n = x["model_numbers"], x["numbers"]
            ev = " ".join(str(x["output"].get("event") or "").split())[:120].replace("|", "/")
            L.append(f"| {tk} | {d} | {ev} | {' '.join(x['output'].get('cited') or [])} | "
                     f"{m['p_up']:.2f}/{m['p_dn']:.2f}/{m['p_big']:.2f} | {n['p_up']:.2f}/{n['p_dn']:.2f}/{n['p_big']:.2f} | "
                     f"{decide(m)} to {x['action']} | {out_r[(tk, d)]:+.1f} |")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(L) + "\n", encoding="utf-8")
    return "\n".join(L)


def _ctrl_r(k: tuple) -> float:
    t = move_size.load_table("1w")
    return float(t[(t["ticker"] == k[0]) & (t["date"] == k[1])]["r"].iloc[0])


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--arm", choices=ARMS)
    ap.add_argument("--tickers", type=int, default=2)
    ap.add_argument("--dates", type=int, default=12)
    ap.add_argument("--plan", action="store_true", help="print rows and the token estimate; no LLM call")
    ap.add_argument("--fetch", action="store_true", help="fetch the headline windows only; no LLM call")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--controls", action="store_true", help="run the recall probe on the positive-control weeks")
    a = ap.parse_args(argv)
    from dotenv import load_dotenv
    load_dotenv(REPO / ".env", override=True)
    if a.report:
        print(report())
        return 0
    if a.controls:
        print(json.dumps(run("R", select_controls(), tag="Rc")))
        return 0
    rows = select_rows(a.tickers, a.dates)
    if a.fetch:
        for row in rows:
            try:
                heads, meta = headlines(row["ticker"], row["date"])
                print(row["ticker"], row["date"], meta, flush=True)
            except RuntimeError as e:
                print(row["ticker"], row["date"], "ERROR", e, flush=True)
            time.sleep(1.1)                    # Finnhub free tier: 60 requests a minute
        return 0
    if not a.arm:
        ap.error("--arm is required unless --report or --fetch")
    if a.plan:
        from argos.budget import remaining_today
        done = {k for k, x in load(a.arm).items() if not x.get("error")}
        todo = [r for r in rows if (r["ticker"], r["date"]) not in done]
        est = sum(estimate(r, a.arm, headlines(r["ticker"], r["date"])[0] if a.arm == "N1" else None) for r in todo)
        print(f"arm {a.arm}: {len(rows)} rows ({len(rows) - len(todo)} already done), {len(todo)} LLM calls, "
              f"est ~{est:,} tokens · budget left today {remaining_today()}")
        print("tickers:", ", ".join(dict.fromkeys(r["ticker"] for r in rows)), "| dates:", rows[0]["date"] if rows else "",
              "to", rows[-1]["date"] if rows else "")
        return 0
    print(json.dumps(run(a.arm, rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
