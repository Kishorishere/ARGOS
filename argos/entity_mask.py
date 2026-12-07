"""Entity masking for the memorization test (ENTITY_MASK=1).

Question: when the debaters argue NVDA bull-heavy and TSLA bear-heavy, are
they reading the evidence or recalling the company? Masking replaces the
identity and the calendar in every prompt the debaters and the judge see:

  ticker, company names, CEO names      → "Company X" / "the CEO"
  ISO dates (YYYY-MM-DD)                → "day t" / "day t-k" (calendar days
                                           before the decision date)
  "Jan 25, 2024", "January 25"          → "[date]"
  standalone years 1990-2035, "FY2024"  → "[year]", "FY[year]"

It is a PARTIAL mask, and the paper must say so:
  * absolute price levels ($ closes, EMAs, Kronos forecasts) and dollar
    fundamentals stay — a model can still recognise "a $900 stock in a
    semiconductor rally";
  * product names (Blackwell, Cybertruck), competitors and sector words
    stay; only the aliases listed below are removed;
  * it is applied to prompt text, so evidence quoted inside analyst
    reasoning is masked too, but whatever the debaters infer is not.
A residual effect under the mask is therefore an upper bound on what the
evidence alone explains, not a clean zero-memory measurement.
"""
from __future__ import annotations

import re
from datetime import date

MASK_ENTITY = "Company X"
MASK_CEO = "the CEO"

# Universe aliases (nasdaq_focus + the two older tickers in the journals).
# Order matters only within a ticker: longer names are tried first.
ALIASES: dict[str, tuple[str, ...]] = {
    "NVDA": ("NVIDIA Corporation", "NVIDIA Corp", "Nvidia", "NVIDIA", "nVidia"),
    "TSLA": ("Tesla, Inc.", "Tesla Inc", "Tesla Motors", "Tesla"),
    "ORCL": ("Oracle Corporation", "Oracle Corp", "Oracle"),
    "KO": ("The Coca-Cola Company", "Coca-Cola Company", "Coca-Cola", "Coca Cola", "Coke"),
    "INTC": ("Intel Corporation", "Intel Corp", "Intel"),
    "CELH": ("Celsius Holdings", "Celsius"),
    "PLTR": ("Palantir Technologies", "Palantir"),
}
CEOS: dict[str, tuple[str, ...]] = {
    "NVDA": ("Jensen Huang", "Huang"),
    "TSLA": ("Elon Musk", "Musk"),
    "ORCL": ("Larry Ellison", "Safra Catz", "Ellison", "Catz"),
    "KO": ("James Quincey", "Quincey"),
    "INTC": ("Pat Gelsinger", "Gelsinger"),
}

_MONTHS = ("January|February|March|April|May|June|July|August|September|October|November|December|"
           "Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec")
_RE_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})(?:[T ][0-9:.]+Z?)?")
_RE_MDY = re.compile(rf"\b(?:{_MONTHS})\.?\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,?\s+\d{{4}})?\b")
_RE_FY = re.compile(r"\b(FY|Q[1-4]\s?)(?:19|20)\d{2}\b")
_RE_YEAR = re.compile(r"(?<![\w.$])(?:199\d|20[0-3]\d)(?![\w.%])")


def aliases_for(ticker: str) -> tuple[str, ...]:
    names = list(ALIASES.get(ticker.upper(), ()))
    try:
        from argos.positions.sectors import company_name
        n = company_name(ticker)
        if n and n not in names:
            names.append(n)
    except Exception:  # noqa: BLE001
        pass
    return tuple(sorted(set(names), key=len, reverse=True))


def _rel_day(m: re.Match, as_of: date) -> str:
    try:
        d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return "[date]"
    k = (as_of - d).days
    if k == 0:
        return "day t"
    return f"day t-{k}" if k > 0 else f"day t+{-k}"


def mask_text(text: str, ticker: str, as_of: str, names: tuple[str, ...] | None = None) -> str:
    """Mask one prompt string. Deterministic; idempotent."""
    if not text:
        return text
    out = text
    for ceo in CEOS.get(ticker.upper(), ()):
        out = re.sub(rf"\b{re.escape(ceo)}\b", MASK_CEO, out)
    for name in names if names is not None else aliases_for(ticker):
        out = re.sub(rf"(?<![\w-]){re.escape(name)}(?:'s)?(?![\w-])",
                     lambda m: MASK_ENTITY + ("'s" if m.group(0).endswith("'s") else ""),
                     out, flags=re.IGNORECASE)
    out = re.sub(rf"(?<![\w$]){re.escape(ticker.upper())}(?![\w])", MASK_ENTITY, out)
    try:
        ref = date.fromisoformat(as_of[:10])
        out = _RE_ISO.sub(lambda m: _rel_day(m, ref), out)
    except ValueError:
        out = _RE_ISO.sub("[date]", out)
    out = _RE_MDY.sub("[date]", out)
    out = _RE_FY.sub(lambda m: m.group(1) + "[year]", out)
    out = _RE_YEAR.sub("[year]", out)
    return out


def leaks(text: str, ticker: str, as_of: str, names: tuple[str, ...] | None = None) -> list[str]:
    """Identity / calendar strings still present (empty list = clean)."""
    found = []
    for name in (names if names is not None else aliases_for(ticker)) + CEOS.get(ticker.upper(), ()):
        if re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", text, flags=re.IGNORECASE):
            found.append(name)
    if re.search(rf"(?<![\w$]){re.escape(ticker.upper())}(?![\w])", text):
        found.append(ticker.upper())
    if as_of[:10] in text:
        found.append(as_of[:10])
    if _RE_YEAR.search(text):
        found.append("year")
    return found


__all__ = ["mask_text", "leaks", "aliases_for", "MASK_ENTITY", "ALIASES", "CEOS"]
