"""Live-date, news-freshness and event-loop fixes (offline)."""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]


# ── live session (NY, not local Nepal date) ────────────────────────────────

def test_live_session_uses_ny_date_not_local():
    from argos.market_calendar import NY, live_session
    # Nepal 2026-12-03 01:00 NPT == NY 2026-12-02 14:15 → Wednesday's session
    assert live_session(datetime(2026, 12, 2, 14, 15, tzinfo=NY)) == date(2026, 12, 2)
    # NY pre-open on a session → the previous completed session
    assert live_session(datetime(2026, 12, 3, 6, 45, tzinfo=NY)) == date(2026, 12, 2)
    # after the close it is still today's session
    assert live_session(datetime(2026, 12, 2, 20, 0, tzinfo=NY)) == date(2026, 12, 2)


def test_live_session_weekend_and_holiday():
    from argos.market_calendar import NY, is_live, live_session
    assert live_session(datetime(2026, 12, 5, 12, 0, tzinfo=NY)) == date(2026, 12, 4)       # Saturday
    assert live_session(datetime(2026, 11, 26, 12, 0, tzinfo=NY)) == date(2026, 11, 25)     # Thanksgiving
    now = datetime(2026, 12, 5, 12, 0, tzinfo=NY)
    assert is_live("2026-12-04", now) and not is_live("2026-12-03", now)


# ── news cache freshness ───────────────────────────────────────────────────

def _fake_finnhub(monkeypatch, items):
    import requests

    class R:
        def raise_for_status(self):
            return None

        def json(self):
            return items

    calls = []

    def get(url, params=None, timeout=None):
        calls.append(params)
        return R()
    monkeypatch.setattr(requests, "get", get)
    return calls


def test_partial_window_is_not_frozen(tmp_path, monkeypatch):
    from argos.data import news
    monkeypatch.setattr(news, "CACHE_DIR", tmp_path)
    to = "2026-11-18"
    p = news._cache_path("NVDA", "2026-11-16", to)
    p.write_text(json.dumps([{"headline": "old"}]), encoding="utf-8")
    # written mid-day on the window's last day → not final; older than the TTL → refetch
    written = datetime(2026, 11, 18, 9, 45, tzinfo=timezone.utc).timestamp()
    os.utime(p, (written, written))
    assert news._read_cache(p, ttl_s=None, to=to) is None
    # written after the window closed → final, reused forever
    closed = datetime(2026, 11, 19, 12, 0, tzinfo=timezone.utc).timestamp()
    os.utime(p, (closed, closed))
    hit = news._read_cache(p, ttl_s=None, to=to)
    assert hit is not None and hit[0][0]["headline"] == "old"


def test_live_window_keeps_evening_headlines(tmp_path, monkeypatch):
    from argos.data import news
    monkeypatch.setattr(news, "CACHE_DIR", tmp_path)
    monkeypatch.setenv("FINNHUB_API_KEY", "x")
    yday = (datetime.now(timezone.utc) - timedelta(days=1)).date()
    # 01:30 UTC the next day == 20:30 NY on the session day: an after-hours headline
    evening = datetime.combine(yday, datetime.min.time(), timezone.utc) + timedelta(days=1, hours=1, minutes=30)
    item = [{"datetime": int(evening.timestamp()), "headline": "after-hours guidance cut",
             "category": "company news"}]
    _fake_finnhub(monkeypatch, item)
    # live run stamped with the NY session date (already "yesterday" in UTC): keep it
    monkeypatch.setattr(news, "_is_live", lambda as_of: True)
    live = news.recent_news("ZZZ", days=2, as_of=yday.isoformat(), fresh=True)
    assert [i["headline"] for i in live["items"]] == ["after-hours guidance cut"]
    assert live["live"] is True and live["age_s"] == 0 and live["fetched_at"]
    # the same date in a backtest: strict end-of-day cut-off → dropped (no look-ahead)
    monkeypatch.setattr(news, "_is_live", lambda as_of: False)
    hist = news.recent_news("ZZZ", days=2, as_of=yday.isoformat(), fresh=True)
    assert hist["items"] == []


def test_fresh_bypasses_cache(tmp_path, monkeypatch):
    from argos.data import news
    monkeypatch.setattr(news, "CACHE_DIR", tmp_path)
    monkeypatch.setenv("FINNHUB_API_KEY", "x")
    monkeypatch.setattr(news, "_is_live", lambda as_of: True)
    now = int(time.time()) - 60
    calls = _fake_finnhub(monkeypatch, [{"datetime": now, "headline": "h", "category": ""}])
    news.recent_news("ZZZ")
    assert news.recent_news("ZZZ")["cached"] is True and len(calls) == 1
    assert news.recent_news("ZZZ", fresh=True)["cached"] is False and len(calls) == 2


# ── event loop ──────────────────────────────────────────────────────────────

def _load_event_loop():
    spec = importlib.util.spec_from_file_location("event_loop_mod", REPO / "scripts" / "event_loop.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["event_loop_mod"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def alert_paths(tmp_path, monkeypatch):
    from argos.alerts import store
    monkeypatch.setattr(store, "ALERTS_LOG", tmp_path / "alerts.jsonl")
    monkeypatch.setattr(store, "STATE_PATH", tmp_path / "alert_state.json")
    return tmp_path


def _trigger(kind="rsi_cross_70"):
    from argos.triggers import Trigger
    return Trigger(ticker="KO", as_of="2026-12-02", kind=kind, direction="bearish",
                   magnitude=71.0, detail="RSI crossed 70 (71.0)", source="technical")


def test_event_loop_dedupes_fires(alert_paths):
    el = _load_event_loop()
    fires = [_trigger(), _trigger("volume_spike")]
    assert len(el.new_fires(fires, "2026-12-02", persist=False)) == 2
    assert len(el.new_fires(fires, "2026-12-02", persist=False)) == 2   # dry-run writes nothing
    assert len(el.new_fires(fires, "2026-12-02", persist=True)) == 2
    assert el.new_fires(fires, "2026-12-02", persist=True) == []         # rescan: nothing new
    assert len(el.new_fires(fires, "2026-12-03", persist=True)) == 2     # next session: new again


def test_event_loop_skips_non_session(alert_paths, monkeypatch):
    from argos import market_calendar as mc
    el = _load_event_loop()
    monkeypatch.setattr(mc, "now_ny", lambda: datetime(2026, 12, 5, 11, 0, tzinfo=mc.NY))
    out = el.scan_once(el._parse_args(["--tickers", "KO"]))
    assert out["ran"] is False and out["reason"] == "not a session"


def test_budget_preflight_refuses_before_starting(monkeypatch):
    from argos import budget
    monkeypatch.delenv("ARGOS_SPEND_LOG_DISABLED", raising=False)
    monkeypatch.setattr(budget, "remaining_today", lambda: 1000)
    monkeypatch.setattr(budget, "estimate_decision_tokens",
                        lambda *a, **k: {"estimate_tokens": 12000, "basis": "test"})
    with pytest.raises(budget.BudgetExceeded):
        budget.preflight("x")
    monkeypatch.setattr(budget, "remaining_today", lambda: 50000)
    assert budget.preflight("x")["estimate_tokens"] == 12000


def test_committee_cap_blocks_after_n_runs(alert_paths, tmp_path, monkeypatch):
    el = _load_event_loop()
    monkeypatch.setattr(el, "STATE_PATH", tmp_path / "el_state.json")
    ran = []
    monkeypatch.setattr(el, "_fire_committee", lambda *a: ran.append(a) or "ok")
    from argos import budget
    monkeypatch.setattr(budget, "preflight", lambda what="": {"estimate_tokens": 1, "remaining_tokens": 99})
    monkeypatch.setattr(el, "_already_journalled", lambda *a: False)
    args = el._parse_args(["--autofire", "committee", "--max-fires-per-day", "1"])
    el._maybe_committee(args, "KO", "2026-12-02", [_trigger()])
    el._maybe_committee(args, "ORCL", "2026-12-02", [_trigger()])
    assert len(ran) == 1


def test_headline_relevance_filter():
    from argos.data.news import is_relevant, relevant_items
    assert not is_relevant({"headline": "Qualcomm downgraded, Rivian upgraded: top analyst calls"}, "KO", "Coca-Cola")
    assert is_relevant({"headline": "Coca-Cola raises its dividend"}, "KO", "Coca-Cola")
    assert is_relevant({"headline": "Why KO slipped today"}, "KO", None)
    assert not is_relevant({"headline": "KOHLS beats"}, "KO", None)            # whole-word ticker only
    items = [{"headline": "Oracle closes below $100"}, {"headline": "Market wrap"}]
    kept = relevant_items(items, "ORCL", name="Oracle")
    assert [i["headline"] for i in kept] == ["Oracle closes below $100"] and items[1]["relevant"] is False


def test_finnhub_error_hides_the_key(monkeypatch):
    from argos.data import news

    def boom(*a, **k):
        raise news.requests.RequestException("500 for url: https://finnhub.io/x?token=SECRETKEY123")
    monkeypatch.setenv("FINNHUB_API_KEY", "SECRETKEY123")
    monkeypatch.setattr(news.requests, "get", boom)
    out = str(news.recent_news("ZZZQ", fresh=True))
    assert "finnhub_fetch_failed" in out and "SECRETKEY123" not in out
