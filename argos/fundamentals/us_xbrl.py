"""Point-in-time US fundamentals from SEC EDGAR XBRL company facts.

Source: https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json
(free, no key; identification via EDGAR_USER_AGENT).

Point-in-time rule: a fact is visible at `as_of` only if the filing that
reported it was FILED on or before `as_of`. That makes the block safe for
backtests — a 2024-03-12 decision never sees the 10-K filed 2024-03-20.

We extract a small, trader-relevant set: quarterly + TTM revenue, net
income, diluted EPS, gross/operating margin, YoY growth, operating cash
flow minus capex (FCF), debt and equity, and a P/E from the as_of price.
Every number carries its period end + filed date so the agent can cite it.
"""
from __future__ import annotations

import json
import logging
import time
from datetime import date, datetime, timedelta as _td
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = REPO_ROOT / "data" / "cache" / "edgar" / "companyfacts"
# Company facts only grow; the point-in-time filter makes a stale cache
# safe for history. Refresh weekly so live mode picks up new filings.
COMPANYFACTS_TTL_S = 7 * 24 * 60 * 60
# A quarter older than this at as_of is treated as missing, not "latest".
MAX_STALENESS_DAYS = 400

# Ordered preference lists — filers use different tags for the same line.
CONCEPTS: dict[str, tuple[str, ...]] = {
    "revenue": (
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "SalesRevenueNet",
        "RevenueFromContractWithCustomerIncludingAssessedTax",
    ),
    "gross_profit": ("GrossProfit",),
    "operating_income": ("OperatingIncomeLoss",),
    "net_income": ("NetIncomeLoss", "ProfitLoss"),
    "eps_diluted": ("EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted"),
    "op_cash_flow": ("NetCashProvidedByUsedInOperatingActivities",),
    "capex": ("PaymentsToAcquirePropertyPlantAndEquipment",),
    "equity": ("StockholdersEquity",
               "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"),
    "long_term_debt": ("LongTermDebtNoncurrent", "LongTermDebt"),
    "cash": ("CashAndCashEquivalentsAtCarryingValue",),
}
FLOW_KEYS = ("revenue", "gross_profit", "operating_income", "net_income",
             "eps_diluted", "op_cash_flow", "capex")
STOCK_KEYS = ("equity", "long_term_debt", "cash")


def _d(s: str) -> date:
    return datetime.strptime(s[:10], "%Y-%m-%d").date()


def _companyfacts(cik: int) -> Optional[dict]:
    from argos.data.edgar import _cache_read_json, _cache_write_json, _get
    path = CACHE_DIR / f"CIK{cik:010d}.json"
    data = _cache_read_json(path, COMPANYFACTS_TTL_S)
    if data is not None:
        return data
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
    try:
        r = _get(url, host="data.sec.gov")
        data = r.json()
    except Exception as e:  # noqa: BLE001
        logger.warning("companyfacts fetch failed for CIK %s: %s", cik, e)
        return None
    _cache_write_json(path, data)
    return data


def _facts_for(cf: dict, key: str, as_of: date) -> list[dict]:
    """Visible USD (or USD/share) facts for the concept tag whose newest
    visible period is the most recent. Filers switch tags over time (NVDA
    moved off RevenueFromContract... in 2020), so "first tag with data"
    silently returns years-old numbers."""
    gaap = (cf.get("facts") or {}).get("us-gaap") or {}
    best: list[dict] = []
    best_end = ""
    for tag in CONCEPTS[key]:
        node = gaap.get(tag)
        if not node:
            continue
        units = node.get("units") or {}
        rows = _visible([dict(r, _tag=tag) for r in
                         (units.get("USD") or units.get("USD/shares") or [])], as_of)
        if not rows:
            continue
        newest = max(r["end"] for r in rows)
        if newest > best_end:
            best, best_end = rows, newest
    return best


def _visible(rows: list[dict], as_of: date) -> list[dict]:
    out = []
    for r in rows:
        try:
            if _d(r["filed"]) <= as_of and _d(r["end"]) <= as_of:
                out.append(r)
        except (KeyError, ValueError):
            continue
    return out


def _dedupe_latest_filed(rows: list[dict]) -> dict[tuple, dict]:
    """(start, end) → the most recently filed value visible at as_of."""
    best: dict[tuple, dict] = {}
    for r in rows:
        k = (r.get("start"), r["end"])
        if k not in best or r["filed"] > best[k]["filed"]:
            best[k] = r
    return best


def _duration_days(r: dict) -> Optional[int]:
    if not r.get("start"):
        return None
    return (_d(r["end"]) - _d(r["start"])).days


def _quarters(rows: dict[tuple, dict]) -> list[dict]:
    q = [r for r in rows.values() if (_duration_days(r) or 0) in range(80, 101)]
    return sorted(q, key=lambda r: r["end"])


def _annuals(rows: dict[tuple, dict]) -> list[dict]:
    a = [r for r in rows.values() if (_duration_days(r) or 0) in range(350, 381)]
    return sorted(a, key=lambda r: r["end"])


def _with_derived_q4(quarters: list[dict], annuals: list[dict]) -> list[dict]:
    """10-Ks report the fiscal year, not Q4 on its own. Derive Q4 = FY −
    (Q1+Q2+Q3) when the three earlier quarters of that year are present.
    The derived row inherits the 10-K's filed date (that's when it became
    knowable). EPS derived this way is approximate (share count drift)."""
    have_end = {r["end"] for r in quarters}
    out = list(quarters)
    for fy in annuals:
        if fy["end"] in have_end:
            continue
        fs, fe = _d(fy["start"]), _d(fy["end"])
        inside = [r for r in quarters if fs < _d(r["end"]) < fe and _d(r["start"]) >= fs - _td(5)]
        if len(inside) != 3:
            continue
        q3_end = max(_d(r["end"]) for r in inside)
        out.append({
            "start": (q3_end + _td(1)).isoformat(), "end": fy["end"],
            "val": fy["val"] - sum(r["val"] for r in inside),
            "filed": fy["filed"], "form": fy.get("form"), "_tag": fy.get("_tag"),
            "_derived": "fy_minus_9m",
        })
    return sorted(out, key=lambda r: r["end"])


def _ttm(quarters: list[dict], annuals: list[dict]) -> Optional[dict]:
    """Trailing-twelve-month value.

    Preferred: sum of the last 4 quarters if they're contiguous. Fallback:
    latest annual + quarters after it − same quarters a year earlier.
    Last resort: latest annual alone.
    """
    if len(quarters) >= 4:
        last4 = quarters[-4:]
        span = (_d(last4[-1]["end"]) - _d(last4[0]["start"])).days
        if 350 <= span <= 380:
            return {"val": sum(r["val"] for r in last4), "end": last4[-1]["end"],
                    "filed": max(r["filed"] for r in last4), "method": "sum_4q"}
    if annuals:
        fy = annuals[-1]
        after = [r for r in quarters if r["end"] > fy["end"]]
        val = fy["val"]
        end, filed = fy["end"], fy["filed"]
        if after:
            prior = []
            for r in after:
                tgt = _d(r["end"]).toordinal() - 364
                match = min(quarters, key=lambda x: abs(_d(x["end"]).toordinal() - tgt))
                if abs(_d(match["end"]).toordinal() - tgt) > 10:
                    return {"val": fy["val"], "end": fy["end"], "filed": fy["filed"],
                            "method": "annual"}
                prior.append(match)
            val = fy["val"] + sum(r["val"] for r in after) - sum(r["val"] for r in prior)
            end = after[-1]["end"]
            filed = max(r["filed"] for r in after)
            return {"val": val, "end": end, "filed": filed, "method": "fy_plus_ytd"}
        return {"val": val, "end": end, "filed": filed, "method": "annual"}
    return None


def _yoy_prev(quarters: list[dict]) -> Optional[dict]:
    """Same quarter one year earlier (±10 days), or None."""
    if len(quarters) < 2:
        return None
    last = quarters[-1]
    tgt = _d(last["end"]).toordinal() - 364
    prev = min(quarters[:-1], key=lambda x: abs(_d(x["end"]).toordinal() - tgt))
    if abs(_d(prev["end"]).toordinal() - tgt) > 10 or not prev["val"]:
        return None
    return prev


def _yoy(quarters: list[dict]) -> Optional[float]:
    prev = _yoy_prev(quarters)
    if prev is None:
        return None
    return (quarters[-1]["val"] - prev["val"]) / abs(prev["val"])


_SPLITS_CACHE: dict[str, Any] = {}


def split_factor_after(ticker: str, as_of: str) -> float:
    """Product of stock splits AFTER as_of. yfinance prices are split-
    adjusted to today; EDGAR EPS is as-reported at the time. Multiply an
    adjusted price by this factor to get the price actually traded on
    as_of (so P/E isn't off by the split ratio, e.g. NVDA 10:1 in 2024)."""
    t = ticker.upper()
    if t not in _SPLITS_CACHE:
        try:
            import yfinance as yf
            _SPLITS_CACHE[t] = yf.Ticker(t).splits
        except Exception as e:  # noqa: BLE001
            logger.debug("split lookup failed for %s: %s", t, e)
            _SPLITS_CACHE[t] = None
    sp = _SPLITS_CACHE[t]
    if sp is None or len(sp) == 0:
        return 1.0
    f = 1.0
    cutoff = _d(as_of)
    for ts, ratio in sp.items():
        try:
            if ts.date() > cutoff and ratio and ratio > 0:
                f *= float(ratio)
        except Exception:  # noqa: BLE001
            continue
    return f


def point_in_time_fundamentals(ticker: str, as_of: str,
                               price: Optional[float] = None) -> dict[str, Any]:
    """Return `{ok, ticker, as_of, metrics..., sources}` or `{ok: False, error}`."""
    from argos.data.edgar import ticker_to_cik

    t0 = time.time()
    try:
        cik = ticker_to_cik(ticker)
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"cik_lookup_failed: {e}"}
    if not cik:
        return {"ok": False, "error": f"no_cik_for_{ticker.upper()}"}
    cf = _companyfacts(cik)
    if not cf:
        return {"ok": False, "error": "companyfacts_unavailable"}
    asof = _d(as_of)

    out: dict[str, Any] = {"ok": True, "ticker": ticker.upper(), "as_of": as_of,
                           "cik": cik, "entity": cf.get("entityName")}
    latest_q: dict[str, dict] = {}
    ttm: dict[str, dict] = {}
    for key in FLOW_KEYS:
        rows = _dedupe_latest_filed(_facts_for(cf, key, asof))
        ans = _annuals(rows)
        qs = _with_derived_q4(_quarters(rows), ans)
        if qs:
            latest_q[key] = qs[-1]
        t = _ttm(qs, ans)
        if t:
            ttm[key] = t
        if key in ("revenue", "net_income", "eps_diluted") and qs:
            g = _yoy(qs)
            if g is not None:
                out[f"{key}_yoy_q"] = round(g, 4)
                out[f"{key}_prev_q"] = _yoy_prev(qs)["val"]
    stocks: dict[str, dict] = {}
    for key in STOCK_KEYS:
        rows = _facts_for(cf, key, asof)
        if rows:
            r = max(rows, key=lambda r: (r["end"], r["filed"]))
            if (asof - _d(r["end"])).days <= MAX_STALENESS_DAYS:
                stocks[key] = r

    # Anchor everything to the latest revenue quarter: a line item whose
    # latest quarter is a different period (stale tag, not reported this
    # quarter) is dropped rather than mixed into ratios.
    anchor = (latest_q.get("revenue") or {}).get("end")
    if not anchor or (asof - _d(anchor)).days > MAX_STALENESS_DAYS:
        return {"ok": False, "error": "no_recent_xbrl_revenue_at_as_of"}
    latest_q = {k: r for k, r in latest_q.items() if r["end"] == anchor}
    ttm = {k: r for k, r in ttm.items()
           if (asof - _d(r["end"])).days <= MAX_STALENESS_DAYS}
    for k in ("revenue", "net_income", "eps_diluted"):
        if k not in latest_q:
            out.pop(f"{k}_yoy_q", None)
            out.pop(f"{k}_prev_q", None)

    def v(d: dict, k: str) -> Optional[float]:
        r = d.get(k)
        return float(r["val"]) if r else None

    rev_q, rev_ttm = v(latest_q, "revenue"), v(ttm, "revenue")
    out["latest_quarter_end"] = latest_q["revenue"]["end"]
    out["latest_quarter_filed"] = latest_q["revenue"]["filed"]
    out["latest_quarter_derived"] = bool(latest_q["revenue"].get("_derived"))
    out["revenue_q"] = rev_q
    out["revenue_ttm"] = rev_ttm
    out["net_income_q"] = v(latest_q, "net_income")
    out["net_income_ttm"] = v(ttm, "net_income")
    eq_raw = v(latest_q, "eps_diluted")
    out["eps_diluted_q"] = round(eq_raw, 2) if eq_raw is not None else None
    eps_ttm_raw = v(ttm, "eps_diluted")
    out["eps_diluted_ttm"] = round(eps_ttm_raw, 2) if eps_ttm_raw is not None else None
    gp, oi = v(latest_q, "gross_profit"), v(latest_q, "operating_income")
    out["gross_margin_q"] = round(gp / rev_q, 4) if gp is not None and rev_q else None
    out["operating_margin_q"] = round(oi / rev_q, 4) if oi is not None and rev_q else None
    ocf, capex = v(ttm, "op_cash_flow"), v(ttm, "capex")
    out["fcf_ttm"] = (ocf - (capex or 0.0)) if ocf is not None else None
    out["equity"] = v(stocks, "equity")
    out["long_term_debt"] = v(stocks, "long_term_debt")
    out["cash"] = v(stocks, "cash")
    eq = out["equity"]
    out["debt_to_equity"] = (round(out["long_term_debt"] / eq, 3)
                             if out["long_term_debt"] is not None and eq else None)
    eps_ttm = out["eps_diluted_ttm"]
    if price:
        # Caller passes a split-adjusted (yfinance) price → un-adjust it.
        price = round(price * split_factor_after(ticker, as_of), 2)
    out["price"] = price
    out["pe_ttm"] = round(price / eps_ttm, 2) if price and eps_ttm and eps_ttm > 0 else None
    out["sources"] = {
        k: {"tag": r.get("_tag"), "end": r.get("end"), "filed": r.get("filed"),
            "form": r.get("form")}
        for k, r in {**latest_q, **stocks}.items()
    }
    out["fetch_s"] = round(time.time() - t0, 2)
    return out


def _fmt_money(x: Optional[float]) -> str:
    if x is None:
        return "n/a"
    a = abs(x)
    if a >= 1e9:
        return f"${x / 1e9:,.2f}B"
    if a >= 1e6:
        return f"${x / 1e6:,.1f}M"
    return f"${x:,.0f}"


def _fmt_pct(x: Optional[float]) -> str:
    return "n/a" if x is None else f"{x * 100:+.1f}%"


def _fmt_ratio(x: Optional[float]) -> str:
    return "n/a" if x is None else f"{x * 100:.1f}%"


def _explicit_yoy() -> bool:
    """FUND_YOY_EXPLICIT=1 (default off: legacy prompt byte-for-byte).
    Found 2026-12-08: a signed % on a negative base ("Net income $-49.3M
    YoY +25.8%", a loss that NARROWED) was read by the analyst as
    "net income worsening". With the switch on, each YoY line names the
    year-ago value and says in words which way it moved."""
    import os
    return os.environ.get("FUND_YOY_EXPLICIT", "0").strip().lower() in ("1", "true", "yes")


def _fmt_yoy(f: dict, key: str, money: bool = True) -> str:
    g, prev = f.get(f"{key}_yoy_q"), f.get(f"{key}_prev_q")
    if not _explicit_yoy() or g is None or prev is None:
        return _fmt_pct(g)
    cur = f.get(f"{key}_q")
    fmt = _fmt_money if money else (lambda x: f"{x:.2f}")
    if cur is not None and (cur < 0 or prev < 0):
        if cur < 0 and prev < 0:
            word = "loss narrowed" if cur > prev else "loss widened"
        elif cur < 0:
            word = "swung from profit to loss"
        else:
            word = "swung from loss to profit"
        return f"{word} vs {fmt(prev)} a year earlier ({_fmt_pct(g)} on |year-ago|)"
    return f"{_fmt_pct(g)} vs {fmt(prev)} a year earlier"


def format_block(f: dict) -> str:
    """Compact, citable text block for the Fundamentals prompt."""
    if not f.get("ok"):
        return ""
    lines = [
        f"## POINT-IN-TIME FUNDAMENTALS (SEC EDGAR XBRL, filed on/before {f['as_of']})",
        f"Entity: {f.get('entity')}  (CIK {f.get('cik')})",
        f"Latest quarter: period end {f.get('latest_quarter_end')}, filed {f.get('latest_quarter_filed')}"
        + ("  (Q4 derived as FY − 9M)" if f.get("latest_quarter_derived") else ""),
        f"[F1] Revenue (quarter): {_fmt_money(f.get('revenue_q'))}   YoY: {_fmt_yoy(f, 'revenue')}",
        f"[F2] Revenue (TTM): {_fmt_money(f.get('revenue_ttm'))}",
        f"[F3] Net income (quarter): {_fmt_money(f.get('net_income_q'))}   YoY: {_fmt_yoy(f, 'net_income')}",
        f"[F4] Diluted EPS (quarter): {f.get('eps_diluted_q') if f.get('eps_diluted_q') is not None else 'n/a'}   TTM: {f.get('eps_diluted_ttm') if f.get('eps_diluted_ttm') is not None else 'n/a'}   YoY: {_fmt_yoy(f, 'eps_diluted', money=False)}",
        f"[F5] Gross margin (quarter): {_fmt_ratio(f.get('gross_margin_q'))}   Operating margin: {_fmt_ratio(f.get('operating_margin_q'))}",
        f"[F6] Free cash flow (TTM, OCF − capex): {_fmt_money(f.get('fcf_ttm'))}",
        f"[F7] Long-term debt: {_fmt_money(f.get('long_term_debt'))}   Equity: {_fmt_money(f.get('equity'))}   D/E: {f.get('debt_to_equity') if f.get('debt_to_equity') is not None else 'n/a'}   Cash: {_fmt_money(f.get('cash'))}",
        f"[F8] P/E (TTM, price {f.get('price')}): {f.get('pe_ttm') if f.get('pe_ttm') is not None else 'n/a'}",
    ]
    return "\n".join(lines)


__all__ = ["point_in_time_fundamentals", "format_block"]
