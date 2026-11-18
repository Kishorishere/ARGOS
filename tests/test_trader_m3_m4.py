"""M3 alerts/brief + M4 regime (offline)."""
from __future__ import annotations

from datetime import datetime

import numpy as np
import pandas as pd
import pytest


# ── Rules ──────────────────────────────────────────────────────────────────

def _view(**kw):
    base = {"ticker": "AAA", "kind": "real", "status": "open", "stop": 95.0, "target": 110.0,
            "mark": 100.0, "unrealized_r": 0.0, "dist_to_stop_r": 1.0, "stop_touched": False,
            "below_stop": False, "target_touched": False, "stop_raised": False, "time_stop_due": False,
            "gap_atr": 0.0, "bars_held": 3, "time_stop_bars": 20, "stale": False, "error": None}
    base.update(kw)
    return base


def test_position_rules_fire_and_dedupe_keys_are_stable():
    from argos.alerts.rules import position_alerts
    s = "2026-11-18"
    rules = lambda v, e=None: [a.rule for a in position_alerts([v], s, 0.5, {"AAA": e})]  # noqa: E731
    assert rules(_view(below_stop=True, stop_touched=True)) == ["closed_below_stop"]
    assert rules(_view(stop_touched=True)) == ["stop_touched"]
    assert rules(_view(dist_to_stop_r=0.4)) == ["near_stop"]
    assert rules(_view(target_touched=True)) == ["target_touched"]
    assert rules(_view(stop_raised=True, stop_before_refresh=93)) == ["trail_raised"]
    assert rules(_view(time_stop_due=True)) == ["time_stop_due"]
    assert rules(_view(gap_atr=-2.4)) == ["gap"]
    assert rules(_view(), {"date": "2026-11-20", "sessions_away": 2}) == ["earnings_holding"]
    assert rules(_view()) == []
    a1 = position_alerts([_view(stop_touched=True)], s, 0.5, {})[0]
    a2 = position_alerts([_view(stop_touched=True)], s, 0.5, {})[0]
    assert a1.dedupe_key == a2.dedupe_key == "stop_touched:AAA:2026-11-18:95.00"
    assert "confirm with your broker" in a1.message


def test_book_watch_regime_rules():
    from argos.alerts.rules import book_alerts, regime_alerts, watchlist_alerts
    s = "2026-11-18"
    b = {"real": {"over_heat_cap": True, "heat_pct": 0.07, "heat_cap_pct": 0.06,
                  "over_sector_cap": ["Technology"], "sector_exposure_pct": {"Technology": 0.4},
                  "sector_cap_pct": 0.3}}
    assert [a.rule for a in book_alerts(b, s)] == ["heat_over_cap", "sector_over_cap"]
    w = watchlist_alerts([{"ticker": "X", "held": False, "earnings": {"date": s, "sessions_away": 0},
                           "pregate": {"proceed": True, "reasons": ["RSI 22"]}},
                          {"ticker": "Y", "held": True, "earnings": {"date": s, "sessions_away": 0}}], s)
    assert [(a.rule, a.ticker) for a in w] == [("earnings_watch", "X"), ("setup", "X")]
    assert "today" in w[0].message and "not a buy signal" in w[1].message
    assert regime_alerts({"ok": True, "label": "risk-off", "since": s, "reasons": []}, s)[0].rule == "regime_flip"
    assert regime_alerts({"ok": True, "label": "risk-off", "since": "2026-11-01", "reasons": []}, s) == []


# ── Store: idempotent, acks, brief markers ─────────────────────────────────

@pytest.fixture
def alert_store(tmp_path, monkeypatch):
    from argos.alerts import store
    monkeypatch.setattr(store, "ALERTS_LOG", tmp_path / "alerts.jsonl")
    monkeypatch.setattr(store, "STATE_PATH", tmp_path / "alert_state.json")
    return store


def test_store_dedupes_and_acks(alert_store):
    a = {"rule": "near_stop", "ticker": "AAA", "severity": "medium", "message": "m",
         "session_date": "2026-11-18", "level": "95", "kind": "real", "payload": {},
         "dedupe_key": "near_stop:AAA:2026-11-18:95"}
    assert len(alert_store.append_alerts([a])) == 1
    assert alert_store.append_alerts([a]) == []                 # rerun → no duplicate
    assert alert_store.filter_new([a]) == []
    rows = alert_store.read_alerts()
    assert rows[0]["ack_at"] is None
    alert_store.ack(rows[0]["id"])
    assert alert_store.read_alerts()[0]["ack_at"]
    assert not alert_store.brief_sent("2026-11-18", "postclose")
    alert_store.mark_brief_sent("2026-11-18", "postclose", {"telegram": "sent"})
    assert alert_store.brief_sent("2026-11-18", "postclose")


def test_due_kind_windows_and_non_sessions(alert_store):
    from argos.alerts.engine import due_kind
    from argos.market_calendar import NY
    assert due_kind(datetime(2026, 11, 18, 8, 45, tzinfo=NY)) == "preopen"
    assert due_kind(datetime(2026, 11, 18, 12, 0, tzinfo=NY)) is None
    assert due_kind(datetime(2026, 11, 18, 16, 30, tzinfo=NY)) == "postclose"
    assert due_kind(datetime(2026, 11, 26, 16, 30, tzinfo=NY)) is None      # Thanksgiving
    alert_store.mark_brief_sent("2026-11-18", "postclose", {})
    assert due_kind(datetime(2026, 11, 18, 17, 0, tzinfo=NY)) is None       # already sent


# ── Notify: never raises, skips cleanly, redacts ───────────────────────────

def test_notify_skips_without_config_and_redacts(monkeypatch):
    from argos.alerts import notify
    for k in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "SMTP_HOST", "SMTP_USER", "SMTP_PASS", "SMTP_TO"):
        monkeypatch.delenv(k, raising=False)
    assert notify.send_telegram("x").startswith("skipped")
    assert notify.send_email("s", "x").startswith("skipped")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "SECRET123")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")

    def boom(*a, **k):
        raise RuntimeError("bad url https://api.telegram.org/botSECRET123/sendMessage")

    monkeypatch.setattr(notify.requests, "post", boom)
    out = notify.send_telegram("hi")
    assert out.startswith("failed") and "SECRET123" not in out
    assert len(notify._chunks("line\n" * 2000)) > 1


def test_settings_api_never_returns_secrets(monkeypatch):
    from server.routers import settings as srt
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "SECRET123")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    body = srt._channels_configured()
    assert body == {"telegram": True, "email": False} or body["telegram"] is True
    assert "SECRET123" not in str(body)


# ── Regime classifier (frozen synthetic fixture) ───────────────────────────

def _closes(spy_trend: float, vix_level: float, n: int = 400) -> pd.DataFrame:
    idx = pd.bdate_range("2024-01-02", periods=n)
    t = np.arange(n)
    data = {"SPY": 400 * np.exp(spy_trend * t)}
    from argos.regime import SECTOR_ETFS
    for i, s in enumerate(SECTOR_ETFS):
        data[s] = 50 * np.exp(spy_trend * t + 0.0001 * i)
    vix = 15.0 + np.random.default_rng(3).normal(0, 1.5, n)
    vix[-1] = vix_level                     # 15 ≈ median → ~50th percentile
    data["^VIX"] = vix
    return pd.DataFrame(data, index=idx)


def test_regime_series_labels():
    from argos.regime import regime_series
    up = regime_series(_closes(0.001, 15.0))
    assert up["label"].iloc[-1] == "risk-on"
    down = regime_series(_closes(-0.001, 15.0))
    assert down["label"].iloc[-1] == "risk-off"
    spike = regime_series(_closes(0.001, 60.0))
    assert spike["label"].iloc[-1] == "risk-off"                 # VIX at 1y high
    assert up["label"].iloc[:150].isna().all()                   # no label before SMA200 exists


def test_regime_series_is_causal():
    from argos.regime import regime_series
    c = _closes(0.001, 15.0)
    full = regime_series(c)
    cut = regime_series(c.iloc[:300])
    pd.testing.assert_series_equal(full["label"].iloc[:300], cut["label"], check_names=False)
