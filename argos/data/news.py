"""News feed — Finnhub company-news on a free API key.

Config: set `FINNHUB_API_KEY` in `.env`. When the key is missing or an
error occurs, every function returns an empty result with a structured
`error` so the UI degrades to a clean placeholder instead of crashing.

Finnhub's free tier gives ~60 req/min and covers US-listed equities.
The `category` field is a plain string Finnhub assigns ("company news",
"press release", …). We expose it as-is and let the Sentiment analyst
(and the news trigger) decide what's material.

Disk cache: a live window is reused for 5 min (snappy panel refresh, free
quota preserved). A window is only treated as *final* (cached forever) when
the file was written after that window had fully closed — otherwise a
snapshot taken mid-day would be served for the rest of time. `fresh=True`
bypasses the cache. Responses carry `fetched_at` / `age_s` so the UI can say
how old the headlines are.

Live vs backtest: for a live `as_of` (the current NY session, see
argos.market_calendar.is_live) the window runs to *now* — no end-of-day
cut-off — so evening headlines after 19:00 NY (00:00 UTC) are kept.
Historical `as_of` keeps the strict end-of-day cut-off (no look-ahead).
"""
from __future__ import annotations

import json
import logging
import os
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import requests

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = REPO_ROOT / "data" / "cache" / "news"
CACHE_TTL_S = 5 * 60

FINNHUB_URL = "https://finnhub.io/api/v1/company-news"

# Categories we treat as "material" by default when firing news triggers.
# Finnhub's taxonomy is loose so we match case-insensitively on substring.
MATERIAL_CATEGORIES = (
    "earnings", "mergers", "acquisition", "guidance",
    "sec filing", "legal", "product launch", "downgrade", "upgrade",
)


@dataclass(frozen=True)
class NewsItem:
    ticker: str
    headline: str
    summary: str
    source: str
    category: str
    url: str
    datetime: str          # ISO
    image: Optional[str]
    related: Optional[str]

    def to_dict(self) -> dict:
        return asdict(self)


def _cache_path(ticker: str, from_: str, to: str) -> Path:
    return CACHE_DIR / f"{ticker.upper()}_{from_}_{to}.json"


def _window_closed_epoch(to: str) -> float:
    """Epoch after which a window ending on `to` can no longer change:
    end of that UTC day plus a 6 h grace for late-stamped items."""
    end = datetime.strptime(to, "%Y-%m-%d") + timedelta(days=1, hours=6)
    return end.replace(tzinfo=timezone.utc).timestamp()


def _read_cache(path: Path, ttl_s: Optional[float] = CACHE_TTL_S,
                to: Optional[str] = None) -> tuple[list[dict], float] | None:
    """Return (items, mtime) or None.

    `ttl_s=None` means "final if complete": the file is reused forever only
    when it was written after the window closed (`to`); a file written while
    the window was still open falls back to the live TTL and gets refreshed.
    """
    if not path.exists():
        return None
    try:
        mtime = path.stat().st_mtime
        if ttl_s is None:
            final = to is not None and mtime >= _window_closed_epoch(to)
            if not final and time.time() - mtime > CACHE_TTL_S:
                return None
        elif time.time() - mtime > ttl_s:
            return None
        return json.loads(path.read_text(encoding="utf-8")), mtime
    except Exception:  # noqa: BLE001
        return None


def _write_cache(path: Path, items: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        path.write_text(json.dumps(items), encoding="utf-8")
    except OSError as e:
        logger.debug("news cache write failed %s: %s", path, e)


def _parse_as_of(as_of: Optional[str]):
    if not as_of:
        return None
    try:
        return datetime.strptime(str(as_of)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _is_live(as_of: Optional[str]) -> bool:
    if not as_of:
        return True
    try:
        from argos.market_calendar import is_live
        return is_live(str(as_of)[:10])
    except Exception:  # noqa: BLE001
        return False


def recent_news(ticker: str, days: int = 7, limit: int = 20,
                as_of: Optional[str] = None, fresh: bool = False) -> dict:
    """Return a dict `{ticker, from, to, items, error?}`.

    `as_of` (YYYY-MM-DD) pins the window to `[as_of - days, as_of]` so a
    backtest decision only ever sees headlines published on or before the
    decision date (no look-ahead). Omitted → window ends today (live mode).

    Call shape kept uniform (not a bare list) so the API route can tell
    the frontend why a response is empty — missing key vs no items vs
    http error. The UI shows the reason inline.
    """
    key = os.environ.get("FINNHUB_API_KEY")
    today = datetime.utcnow().date()
    live = _is_live(as_of)
    anchor = _parse_as_of(as_of) or today
    # Live: run the window to now (UTC today can be a day past the NY date
    # in the evening). Historical: end on the as_of day.
    end = today if live else min(anchor, today)
    from_ = (min(anchor, end) - timedelta(days=max(1, days))).isoformat()
    to = end.isoformat()
    historical = (not live) and end < today

    if not key:
        return {"ticker": ticker.upper(), "from": from_, "to": to,
                "items": [], "error": "FINNHUB_API_KEY not set"}

    path = _cache_path(ticker, from_, to)
    # A closed historical window never changes → cache it forever. Live
    # windows use the short TTL.
    cache = None if fresh else _read_cache(path, ttl_s=None if historical else CACHE_TTL_S, to=to)
    if cache is not None:
        items_c, mtime = cache
        return {"ticker": ticker.upper(), "from": from_, "to": to,
                "items": items_c[:limit], "cached": True, "live": live,
                "fetched_at": datetime.fromtimestamp(mtime, timezone.utc).isoformat(timespec="seconds"),
                "age_s": int(time.time() - mtime)}

    try:
        r = requests.get(FINNHUB_URL, params={
            "symbol": ticker.upper(), "from": from_, "to": to, "token": key,
        }, timeout=10)
        r.raise_for_status()
        data = r.json()
    except Exception as e:  # noqa: BLE001
        return {"ticker": ticker.upper(), "from": from_, "to": to,
                "items": [], "error": f"finnhub_fetch_failed: {e}".replace(key, "***")}  # the failed URL carries the key

    if not isinstance(data, list):
        return {"ticker": ticker.upper(), "from": from_, "to": to,
                "items": [], "error": "finnhub_bad_response"}

    # Historical: anything stamped after the end of the as_of day is
    # look-ahead → drop. Live: keep everything up to now.
    cutoff = "9999-12-31T23:59:59Z" if live else f"{to}T23:59:59Z"
    items: list[dict] = []
    for d in data:
        if not isinstance(d, dict):
            continue
        ts = d.get("datetime")
        iso = ""
        try:
            if isinstance(ts, (int, float)):
                iso = datetime.utcfromtimestamp(ts).isoformat(timespec="seconds") + "Z"
        except Exception:  # noqa: BLE001
            iso = ""
        if not iso or iso > cutoff:
            continue
        items.append(NewsItem(
            ticker=ticker.upper(),
            headline=str(d.get("headline") or ""),
            summary=str(d.get("summary") or ""),
            source=str(d.get("source") or ""),
            category=str(d.get("category") or ""),
            url=str(d.get("url") or ""),
            datetime=iso,
            image=str(d.get("image") or "") or None,
            related=str(d.get("related") or "") or None,
        ).to_dict())

    items.sort(key=lambda x: x.get("datetime") or "", reverse=True)
    _write_cache(path, items)
    return {"ticker": ticker.upper(), "from": from_, "to": to,
            "items": items[:limit], "cached": False, "live": live,
            "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "age_s": 0}


def _name_tokens(ticker: str, name: Optional[str]) -> list[str]:
    toks = [ticker.upper()]
    if name:
        toks.append(name.lower())
        first = name.split()[0]
        if len(first) >= 4:                    # "Coca-Cola", "Oracle", "NVIDIA"
            toks.append(first.lower())
    return toks


def is_relevant(item: dict, ticker: str, name: Optional[str] = None) -> bool:
    """Does the headline/summary actually concern this company? Finnhub's
    company-news returns market round-ups that merely *tag* the ticker
    ("Qualcomm downgraded, Rivian upgraded: …" tagged KO). Matching the
    ticker (whole word, case-sensitive) or the company's short name keeps
    those out of triggers and out of the Sentiment prompt (fewer tokens)."""
    import re
    text = f"{item.get('headline') or ''} {item.get('summary') or ''}"
    low = text.lower()
    for i, tok in enumerate(_name_tokens(ticker, name)):
        if i == 0:
            if re.search(rf"(?<![A-Za-z]){re.escape(tok)}(?![A-Za-z])", text):
                return True
        elif tok in low:
            return True
    return False


def relevant_items(items: list[dict], ticker: str, name: Optional[str] = None,
                   lookup_name: bool = True) -> list[dict]:
    """Annotate each item with `relevant` and return only the relevant ones."""
    if name is None and lookup_name:
        try:
            from argos.positions.sectors import company_name
            name = company_name(ticker)
        except Exception:  # noqa: BLE001
            name = None
    out = []
    for it in items:
        it["relevant"] = is_relevant(it, ticker, name)
        if it["relevant"]:
            out.append(it)
    return out


def is_material(item: dict) -> bool:
    """Trigger-side helper: is this news item material?"""
    cat = (item.get("category") or "").lower()
    head = (item.get("headline") or "").lower()
    for word in MATERIAL_CATEGORIES:
        if word in cat or word in head:
            return True
    return False


__all__ = ["NewsItem", "MATERIAL_CATEGORIES", "recent_news", "is_material",
           "is_relevant", "relevant_items"]
