"""US equity market calendar (NYSE) — sessions in America/New_York.

Everything time-sensitive in the trader desk (stale marks, alert dedupe,
"earnings inside the hold", brief scheduling) is keyed on the NY
`session_date`, never the local date: the user is in Nepal (UTC+5:45), so
16:30 ET is the middle of the night locally and the local date is often a
day ahead of New York.

No external calendar dependency: full-day NYSE holidays are listed for
2024–2027 (early closes are treated as full sessions — fine for daily bars).
Extend `NYSE_HOLIDAYS` when the exchange publishes later years.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
OPEN_T = time(9, 30)
CLOSE_T = time(16, 0)

NYSE_HOLIDAYS: frozenset[date] = frozenset(date.fromisoformat(d) for d in (
    # 2024
    "2024-01-01", "2024-01-15", "2024-02-19", "2024-03-29", "2024-05-27",
    "2024-06-19", "2024-07-04", "2024-09-02", "2024-11-28", "2024-12-25",
    # 2025
    "2025-01-01", "2025-01-09", "2025-01-20", "2025-02-17", "2025-04-18",
    "2025-05-26", "2025-06-19", "2025-07-04", "2025-09-01", "2025-11-27",
    "2025-12-25",
    # 2026
    "2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25",
    "2026-06-19", "2026-07-03", "2026-09-07", "2026-11-26", "2026-12-25",
    # 2027
    "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31",
    "2027-06-18", "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24",
))


def _d(x: date | datetime | str) -> date:
    if isinstance(x, datetime):
        return x.date()
    if isinstance(x, date):
        return x
    return date.fromisoformat(str(x)[:10])


def now_ny() -> datetime:
    return datetime.now(NY)


def is_session(d: date | datetime | str) -> bool:
    """True if NYSE is open (full or early-close) on that calendar date."""
    d = _d(d)
    return d.weekday() < 5 and d not in NYSE_HOLIDAYS


def next_session(d: date | datetime | str) -> date:
    d = _d(d) + timedelta(days=1)
    while not is_session(d):
        d += timedelta(days=1)
    return d


def prev_session(d: date | datetime | str) -> date:
    d = _d(d) - timedelta(days=1)
    while not is_session(d):
        d -= timedelta(days=1)
    return d


def last_completed_session(now: datetime | None = None) -> date:
    """Most recent session whose regular close (16:00 ET) has passed."""
    now = (now or now_ny()).astimezone(NY)
    d = now.date()
    if is_session(d) and now.time() >= CLOSE_T:
        return d
    return prev_session(d)


def session_date(now: datetime | None = None) -> date:
    """The NY trading date a moment belongs to: today if it is a session
    (pre-open, intraday or after close), else the last completed session."""
    now = (now or now_ny()).astimezone(NY)
    d = now.date()
    return d if is_session(d) else prev_session(d)


def live_session(now: datetime | None = None) -> date:
    """The NY session a *live* run should be stamped with: today's NY date
    once the regular session has opened (intraday or after close), else the
    last completed session (pre-open, weekends, holidays).

    Use this — never the machine's local date — for live `as_of`. From Nepal
    (UTC+5:45) the local date runs a day ahead of New York from 00:00 to
    ~09:45 NPT, which used to stamp live decisions with tomorrow's date."""
    now = (now or now_ny()).astimezone(NY)
    d = now.date()
    if is_session(d) and now.time() >= OPEN_T:
        return d
    return last_completed_session(now)


def is_live(as_of: date | datetime | str, now: datetime | None = None) -> bool:
    """True when `as_of` is the current live session (or later) — i.e. a
    live run that may read today's partial bar and fresh news."""
    return _d(as_of) >= live_session(now)


def live_as_of(market: str = "nasdaq") -> str:
    """Default `as_of` (YYYY-MM-DD) for a live run. US markets → the NY live
    session; NEPSE trades on Nepal time, so the local date is correct there."""
    if (market or "nasdaq").lower() == "nepse":
        return datetime.now().strftime("%Y-%m-%d")
    return live_session().isoformat()


def is_live_as_of(as_of: str | date | None, market: str = "nasdaq") -> bool:
    """Whether a run dated `as_of` is live (may read today's partial bar)."""
    if not as_of:
        return True
    if (market or "nasdaq").lower() == "nepse":
        return _d(as_of) >= datetime.now().date()
    return is_live(as_of)


def is_open(now: datetime | None = None) -> bool:
    now = (now or now_ny()).astimezone(NY)
    return is_session(now.date()) and OPEN_T <= now.time() < CLOSE_T


def next_open(now: datetime | None = None) -> datetime:
    now = (now or now_ny()).astimezone(NY)
    d = now.date()
    if is_session(d) and now.time() < OPEN_T:
        return datetime.combine(d, OPEN_T, NY)
    return datetime.combine(next_session(d), OPEN_T, NY)


def add_sessions(d: date | datetime | str, n: int) -> date:
    """The date n sessions after d (n ≥ 0; d itself need not be a session)."""
    d = _d(d)
    for _ in range(max(0, int(n))):
        d = next_session(d)
    return d


def sessions_between(a: date | datetime | str, b: date | datetime | str) -> int:
    """Number of sessions in (a, b]."""
    a, b = _d(a), _d(b)
    n, d = 0, a
    while d < b:
        d = next_session(d)
        if d <= b:
            n += 1
    return n


def et_to_local(hhmm: str, on: date | None = None) -> datetime:
    """Convert an ET wall-clock time on a date to the machine's local tz
    (DST-aware) — used to (re)schedule Windows tasks."""
    h, m = (int(x) for x in hhmm.split(":"))
    on = on or now_ny().date()
    return datetime.combine(on, time(h, m), NY).astimezone()


__all__ = ["NY", "NYSE_HOLIDAYS", "now_ny", "is_session", "next_session",
           "prev_session", "last_completed_session", "session_date", "live_session",
           "is_live", "live_as_of", "is_live_as_of", "is_open",
           "next_open", "add_sessions", "sessions_between", "et_to_local"]
