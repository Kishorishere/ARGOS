"""M0 foundations: NYSE calendar, atomic store, cached OHLCV loader (offline)."""
from __future__ import annotations

from datetime import date, datetime

import numpy as np
import pandas as pd
import pytest


# ── Calendar ───────────────────────────────────────────────────────────────

def test_calendar_holidays_and_weekends():
    from argos import market_calendar as mc
    assert not mc.is_session("2026-11-26")      # Thanksgiving
    assert not mc.is_session("2026-07-03")      # Independence Day observed
    assert not mc.is_session("2026-11-21")      # Saturday
    assert mc.is_session("2026-11-27")          # day after Thanksgiving (early close)
    assert mc.next_session("2026-11-25") == date(2026, 11, 27)
    assert mc.prev_session("2026-11-30") == date(2026, 11, 27)


def test_calendar_session_boundaries_dst():
    from argos import market_calendar as mc
    ny = mc.NY
    # Before the close → last completed is the previous session
    assert mc.last_completed_session(datetime(2026, 11, 18, 15, 59, tzinfo=ny)) == date(2026, 11, 17)
    assert mc.last_completed_session(datetime(2026, 11, 18, 16, 0, tzinfo=ny)) == date(2026, 11, 18)
    # A Nepal-evening timestamp is still the same NY session date
    from zoneinfo import ZoneInfo
    npt = datetime(2026, 11, 18, 21, 0, tzinfo=ZoneInfo("Asia/Kathmandu"))
    assert mc.session_date(npt) == date(2026, 11, 18)
    assert mc.is_open(datetime(2026, 11, 18, 10, 0, tzinfo=ny))
    assert not mc.is_open(datetime(2026, 11, 18, 9, 29, tzinfo=ny))
    # DST: 09:30 ET is 14:30 UTC in winter, 13:30 UTC in summer
    assert mc.next_open(datetime(2026, 1, 5, 8, 0, tzinfo=ny)).utcoffset().total_seconds() == -5 * 3600
    assert mc.next_open(datetime(2026, 7, 6, 8, 0, tzinfo=ny)).utcoffset().total_seconds() == -4 * 3600


def test_calendar_session_arithmetic():
    from argos import market_calendar as mc
    # 5 sessions after Wed 2026-11-25 skip Thanksgiving + weekend
    assert mc.add_sessions("2026-11-25", 5) == date(2026, 12, 3)
    assert mc.sessions_between("2026-11-25", "2026-12-03") == 5


# ── Store ──────────────────────────────────────────────────────────────────

def test_store_atomic_and_versioned(tmp_path):
    from argos.store import SchemaVersionError, read_json, update_json, write_json
    p = tmp_path / "s.json"
    assert read_json(p, default={"x": 0}) == {"x": 0}
    write_json(p, {"schema_version": 1, "x": 1})
    with update_json(p, dict) as d:
        d["x"] += 1
    assert read_json(p, schema_version=1)["x"] == 2
    assert not list(tmp_path.glob("*.tmp"))
    write_json(p, {"schema_version": 9})
    with pytest.raises(SchemaVersionError):
        read_json(p, schema_version=1)


# ── Cached loader ──────────────────────────────────────────────────────────

def _fake_frame(n=800, start="2023-01-02"):
    idx = pd.bdate_range(start, periods=n)
    c = 100 + np.arange(n) * 0.1
    return pd.DataFrame({"Open": c, "High": c + 1, "Low": c - 1, "Close": c,
                         "Volume": np.full(n, 1_000_000)}, index=idx)


@pytest.fixture
def fake_yf(tmp_path, monkeypatch):
    from argos.data import ohlcv_loader as ol
    monkeypatch.setattr(ol, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(ol, "_session_key", lambda: "2026-01-05")
    ol.clear_cache()
    calls = {"n": 0}

    def fake_download(tickers, start=None, end=None, **kw):
        calls["n"] += 1
        if isinstance(tickers, list):
            return pd.concat({t: _fake_frame() for t in tickers}, axis=1)
        return _fake_frame()

    monkeypatch.setattr(ol.yf, "download", fake_download)
    yield ol, calls
    ol.clear_cache()


def test_loader_caches_and_never_leaks_future(fake_yf):
    ol, calls = fake_yf
    w1 = ol.load_ohlcv("ABC", "2024-03-12")
    w2 = ol.load_ohlcv("ABC", "2024-01-10", lookback_days=30)
    assert calls["n"] == 1                                   # second call served from cache
    assert w1["ohlcv"][-1]["date"] <= "2024-03-12"
    assert w2["ohlcv"][-1]["date"] <= "2024-01-10"
    ol.clear_cache()                                         # memory gone → disk hit
    ol.load_ohlcv("ABC", "2024-03-12")
    assert calls["n"] == 1


def test_loader_batch_one_call(fake_yf):
    ol, calls = fake_yf
    out = ol.load_many(["AAA", "BBB", "CCC"], "2024-03-12")
    assert calls["n"] == 1
    assert all(v.get("rows") for v in out.values())


def test_loader_future_date_rejected(fake_yf):
    ol, _ = fake_yf
    with pytest.raises(ValueError):
        ol.load_ohlcv("ABC", "2999-01-01")
