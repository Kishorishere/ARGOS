"""Generic broker positions CSV import (preview → commit).

Broker exports differ (IBKR Flex "Open Positions", Schwab and Fidelity
positions exports): preamble lines before the header, "$"/","/"%"
formatting, cash/money-market rows (e.g. `SPAXX**`), and total/footer rows.
This parser finds the header row by alias matching, normalizes numbers,
skips non-equity rows with a reason, and returns a preview the user
confirms. Nothing is written until `commit`.

Column aliases are matched case-insensitively after stripping spaces/
punctuation. Unknown layouts can pass an explicit `mapping`.
"""
from __future__ import annotations

import csv
import io
import re
from typing import Optional

ALIASES: dict[str, tuple[str, ...]] = {
    "ticker": ("symbol", "ticker", "symbolcusip", "instrument", "underlyingsymbol"),
    "qty": ("quantity", "qty", "qtyquantity", "position", "shares", "positionquantity"),
    "entry_price": ("averagecostbasis", "costbasisprice", "costbasispershare", "costpershare",
                    "openprice", "avgprice", "averageprice", "avgcost", "averagecost", "pricepaid",
                    "costbasisshare", "unitcost"),
    "cost_total": ("costbasistotal", "costbasis", "totalcost", "costbasisvalue"),
    "asset_class": ("assetclass", "securitytype", "type", "assettype"),
    "entry_date": ("opendatetime", "acquireddate", "dateacquired", "opendate", "tradedate"),
}

_CASH_PAT = re.compile(r"(\*\*$)|^(cash|pending|account total|total|core|money market)", re.I)


def _norm_header(h: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (h or "").lower())


def _num(s: object) -> Optional[float]:
    if s is None:
        return None
    t = str(s).strip().replace("$", "").replace(",", "").replace("%", "")
    if t in ("", "--", "n/a", "N/A"):
        return None
    neg = t.startswith("(") and t.endswith(")")
    t = t.strip("()")
    try:
        v = float(t)
    except ValueError:
        return None
    return -v if neg else v


def _detect(header: list[str], mapping: Optional[dict[str, str]]) -> dict[str, int]:
    idx: dict[str, int] = {}
    normed = [_norm_header(h) for h in header]
    if mapping:
        for field, col in mapping.items():
            if col in header:
                idx[field] = header.index(col)
    for field, aliases in ALIASES.items():
        if field in idx:
            continue
        for a in aliases:
            if a in normed:
                idx[field] = normed.index(a)
                break
    return idx


def preview(text: str, mapping: Optional[dict[str, str]] = None) -> dict:
    rows = list(csv.reader(io.StringIO(text.lstrip("﻿"))))
    header_i, cols = None, {}
    for i, r in enumerate(rows[:40]):
        c = _detect(r, mapping)
        if "ticker" in c and "qty" in c:
            header_i, cols = i, c
            break
    if header_i is None:
        return {"ok": False, "error": "could not find a header row with symbol + quantity columns",
                "first_lines": [",".join(r) for r in rows[:5]]}
    header = rows[header_i]
    out, skipped = [], []
    for ln, r in enumerate(rows[header_i + 1:], start=header_i + 2):
        if not any(x.strip() for x in r):
            continue
        get = lambda f: r[cols[f]] if f in cols and cols[f] < len(r) else None  # noqa: E731
        sym = (get("ticker") or "").strip().upper()
        if not sym or _CASH_PAT.search(sym):
            skipped.append({"line": ln, "symbol": sym, "reason": "cash/total/blank row"})
            continue
        ac = (get("asset_class") or "").strip().upper()
        if ac and ac not in ("STK", "STOCK", "EQUITY", "EQUITIES", "ETF", "ETFS", "COMMON STOCK"):
            skipped.append({"line": ln, "symbol": sym, "reason": f"asset class {ac} not supported"})
            continue
        qty = _num(get("qty"))
        if qty is None or qty == 0:
            skipped.append({"line": ln, "symbol": sym, "reason": "no quantity"})
            continue
        if qty < 0:
            skipped.append({"line": ln, "symbol": sym, "reason": "short positions not supported"})
            continue
        price = _num(get("entry_price"))
        if price is None and "cost_total" in cols:
            tot = _num(get("cost_total"))
            price = (tot / qty) if tot else None
        warn = []
        if price is None:
            warn.append("no cost basis — enter the entry price before committing")
        if not re.fullmatch(r"[A-Z][A-Z0-9.\-]{0,9}", sym):
            warn.append("unusual symbol — check it")
        out.append({"line": ln, "ticker": sym.replace(" ", ""), "qty": qty,
                    "entry_price": round(price, 4) if price else None,
                    "entry_date": (get("entry_date") or "")[:10] or None,
                    "warnings": warn})
    return {"ok": True, "header_line": header_i + 1, "header": header,
            "mapping": {f: header[i] for f, i in cols.items()},
            "rows": out, "skipped": skipped,
            "note": "Stops default to entry − stop_atr_mult×ATR (flagged auto-stop) unless given."}


__all__ = ["preview", "ALIASES"]
