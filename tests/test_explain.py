"""Move attribution ("why is it moving") — offline, known answers."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest


def _series(n=400, seed=3, beta_m=1.5, beta_s=0.5, noise=0.004):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2025-01-01", periods=n)
    rm = rng.normal(0.0004, 0.01, n)
    rx = rm + rng.normal(0.0, 0.006, n)                       # sector ETF
    rs = beta_m * rm + beta_s * (rx - rm) + rng.normal(0, noise, n)
    to_px = lambda r: pd.Series(100 * np.exp(np.cumsum(r)), index=idx)
    return to_px(rs), to_px(rm), to_px(rx)


def test_attribution_recovers_betas_and_components_sum():
    from argos.explain import attribute
    s, m, x = _series()
    a = attribute(s, m, x)
    assert a["ok"]
    assert a["model"]["beta_market"] == pytest.approx(1.5, abs=0.1)
    assert a["model"]["beta_sector"] == pytest.approx(0.5, abs=0.15)
    for w in a["windows"].values():
        assert w["market_pct"] + w["sector_pct"] + w["own_pct"] == pytest.approx(w["total_pct"], abs=0.02)
        assert w["own_label"] in ("normal", "unusual")


def test_attribution_is_causal():
    """The betas are fitted only on sessions before the 20-session window."""
    from argos.explain import attribute
    s, m, x = _series()
    base = attribute(s, m, x)["model"]
    s2 = s.copy()
    s2.iloc[-20:] = s2.iloc[-20:] * np.linspace(1.0, 1.4, 20)     # violent move inside the window
    shocked = attribute(s2, m, x)
    assert shocked["model"]["beta_market"] == base["beta_market"]
    assert shocked["model"]["fit_end"] < shocked["windows"]["20"]["start"]
    assert shocked["windows"]["1"]["own_pct"] > 0


def test_unusual_flag_on_idiosyncratic_jump():
    from argos.explain import attribute
    s, m, x = _series(noise=0.002)
    s.iloc[-1] = s.iloc[-2] * 1.08                               # +8% on a quiet-noise stock
    w1 = attribute(s, m, x)["windows"]["1"]
    assert w1["own_label"] == "unusual" and w1["own_z"] > 2


def test_attribution_without_sector_etf():
    from argos.explain import attribute
    s, m, _ = _series()
    a = attribute(s, m, None)
    assert a["ok"] and a["model"]["beta_sector"] is None
    assert all(w["sector_pct"] == 0.0 for w in a["windows"].values())


def test_headline_session_bucketing():
    from argos.explain import _session_of
    assert _session_of("2026-12-04T15:00:00Z") == "2026-12-04"      # 10:00 ET Friday
    assert _session_of("2026-12-04T22:00:00Z") == "2026-12-07"      # 17:00 ET → Monday's session
    assert _session_of("2026-12-05T15:00:00Z") == "2026-12-07"      # Saturday → Monday


def test_explain_degrades_without_data(monkeypatch):
    from argos import explain as ex
    from argos.positions import sectors
    monkeypatch.setattr(sectors, "sector_of", lambda t: "Technology")
    monkeypatch.setattr(ex, "_load", lambda tickers, as_of: {})
    out = ex.explain("ZZZ", "2026-12-04")
    assert out["ok"] is False and "unavailable" in out["error"]
    assert "unavailable" in ex.one_line(out)


def test_one_line_format():
    from argos.explain import one_line
    e = {"ok": True, "ticker": "KO", "attribution": {"windows": {"1": {
        "end": "2026-12-04", "total_pct": -3.1, "market_pct": -1.2, "sector_pct": -0.8,
        "own_pct": -1.1, "own_z": -0.9, "own_label": "normal"}}},
        "catalysts": {"headlines": [{"session": "2026-12-04"}, {"session": "2026-12-03"}], "earnings": []}}
    line = one_line(e)
    assert line.startswith("KO -3.1% (1d): mkt -1.2") and "own -1.1 (normal, z -0.9)" in line
    assert "1 headline" in line
