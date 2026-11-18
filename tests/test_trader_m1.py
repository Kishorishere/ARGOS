"""M1: settings, positions, marking math, CSV import, portfolio bridge (offline)."""
from __future__ import annotations

import pytest


@pytest.fixture
def desk(tmp_path, monkeypatch):
    from argos.positions import marking, service
    monkeypatch.setattr(service, "SETTINGS_PATH", tmp_path / "settings.json")
    monkeypatch.setattr(service, "POSITIONS_PATH", tmp_path / "positions.json")
    monkeypatch.setattr(marking, "_splits_after", lambda t, after: [])
    return service, marking


def _bars(closes, start="2026-11-02", lows=None, highs=None, opens=None):
    import pandas as pd
    days = pd.bdate_range(start, periods=len(closes))
    out = []
    for i, c in enumerate(closes):
        out.append({"date": days[i].strftime("%Y-%m-%d"),
                    "open": opens[i] if opens else c,
                    "high": highs[i] if highs else c + 1,
                    "low": lows[i] if lows else c - 1,
                    "close": c, "volume": 1_000_000})
    return out


def _patch_prices(monkeypatch, bars_by_ticker):
    from argos.data import ohlcv_loader
    monkeypatch.setattr(ohlcv_loader, "load_many",
                        lambda tickers, as_of, **kw: {t: {"ticker": t, "ohlcv": bars_by_ticker[t]} for t in tickers})


def test_settings_defaults_and_validation(desk):
    from argos.positions.models import Settings
    service, _ = desk
    s = service.get_settings()
    assert (s.equity, s.risk_pct, s.max_open_risk_pct, s.stop_atr_mult, s.target_r) == (10_000, 0.01, 0.06, 2.0, 2.0)
    with pytest.raises(Exception):
        Settings(risk_pct=0.5)
    service.save_settings(Settings(equity=25_000))
    assert service.get_settings().equity == 25_000


def test_create_defaults_stop_and_target(desk):
    from argos.positions.models import PositionIn
    service, _ = desk
    p = service.create_position(PositionIn(ticker="abc", qty=10, entry_price=100, entry_date="2026-11-02"), atr=2.5)
    assert p.ticker == "ABC"
    assert p.initial_stop == p.stop == 95.0          # 100 − 2×2.5
    assert p.target == 110.0                         # 100 + 2R
    assert "auto-stop" in p.notes
    with pytest.raises(ValueError):
        PositionIn(ticker="X", qty=1, entry_price=10, entry_date="2026-11-02", stop=11)


def test_marking_math_heat_and_r(desk, monkeypatch):
    from argos.positions.models import PositionIn
    service, marking = desk
    s = service.get_settings()
    service.create_position(PositionIn(ticker="AAA", qty=20, entry_price=100, entry_date="2026-11-02",
                                       stop=95, target=110, trail_atr_mult=0), settings=s)
    service.create_position(PositionIn(ticker="BBB", kind="paper", qty=5, entry_price=50,
                                       entry_date="2026-11-02", stop=45), settings=s)
    _patch_prices(monkeypatch, {"AAA": _bars([100] * 15 + [103]), "BBB": _bars([50] * 16)})
    m = marking.mark_portfolio(s, service.list_positions(), as_of="2026-11-23")
    real = m["books"]["real"]
    a = next(v for v in m["positions"] if v["ticker"] == "AAA")
    assert a["unrealized_r"] == pytest.approx(0.6)            # (103−100)/5
    assert a["dist_to_stop_r"] == pytest.approx(1.6)          # (103−95)/5
    assert real["heat"] == pytest.approx(100.0)               # 20 × (100−95)
    assert real["heat_pct"] == pytest.approx(0.01)
    assert real["remaining_risk_budget"] == pytest.approx(500.0)   # 6% of 10k − 100
    assert real["pnl_if_all_stops_hit"] == pytest.approx(-100.0)
    assert m["books"]["paper"]["heat"] == pytest.approx(25.0)      # paper book separate


def test_trail_ratchets_up_never_down_and_r_uses_initial_stop(desk, monkeypatch):
    from argos.positions.models import PositionIn
    service, marking = desk
    s = service.get_settings()
    service.create_position(PositionIn(ticker="TRL", qty=10, entry_price=100, entry_date="2026-11-02",
                                       stop=96, trail_atr_mult=3.0), settings=s)
    # ATR ≈ 2 (high−low), run-up to 120
    closes = [100] * 15 + [105, 110, 115, 120]
    _patch_prices(monkeypatch, {"TRL": _bars(closes)})
    m = marking.mark_portfolio(s, service.list_positions(), as_of="2026-11-27", persist=True)
    v = m["positions"][0]
    assert v["stop_raised"] and v["stop"] > 96
    raised = service.list_positions()[0].stop
    assert raised == pytest.approx(v["stop"])
    assert v["unrealized_r"] == pytest.approx((120 - 100) / 4)     # initial R = 4
    # Volatility expands → trail level would be lower; stop must not drop
    wild = _bars(closes + [119], highs=[c + 8 for c in closes + [119]], lows=[c - 8 for c in closes + [119]])
    _patch_prices(monkeypatch, {"TRL": wild})
    m2 = marking.mark_portfolio(s, service.list_positions(), as_of="2026-11-30", persist=True)
    assert service.list_positions()[0].stop == pytest.approx(raised)
    assert not m2["positions"][0]["stop_raised"]


def test_split_applied_once(desk, monkeypatch):
    from argos.positions.models import PositionIn
    service, marking = desk
    s = service.get_settings()
    service.create_position(PositionIn(ticker="SPL", qty=10, entry_price=1000, entry_date="2026-11-02",
                                       stop=900, target=1200), settings=s)
    monkeypatch.setattr(marking, "_splits_after", lambda t, after: [("2026-11-10", 10.0)])
    _patch_prices(monkeypatch, {"SPL": _bars([100] * 16)})
    marking.mark_portfolio(s, service.list_positions(), as_of="2026-11-23", persist=True)
    p = service.list_positions()[0]
    assert (p.qty, p.entry_price, p.initial_stop, p.target) == pytest.approx((100, 100, 90, 120))
    assert p.splits_applied == ["2026-11-10"]
    marking.mark_portfolio(s, service.list_positions(), as_of="2026-11-23", persist=True)
    assert service.list_positions()[0].qty == pytest.approx(100)    # not re-applied


def test_close_and_realized_r(desk):
    from argos.positions.models import PositionClose, PositionIn
    service, _ = desk
    p = service.create_position(PositionIn(ticker="CLS", qty=10, entry_price=100, entry_date="2026-11-02", stop=95))
    c = service.close_position(p.id, PositionClose(exit_price=110, exit_date="2026-11-20", exit_reason="target"))
    assert c.realized_pnl() == pytest.approx(100.0)
    assert c.realized_r() == pytest.approx(2.0)
    with pytest.raises(ValueError):
        service.close_position(p.id, PositionClose(exit_price=110, exit_date="2026-11-20"))


IBKR = """Open Positions
Symbol,AssetClass,Quantity,MarkPrice,CostBasisPrice,FifoPnlUnrealized
NVDA,STK,15,180.1,120.5,889.0
NVDA  261218C00200000,OPT,1,12,10,200
"""
SCHWAB = """Positions for account XXXX-1234 as of 11/17/2026
"","",""
"Symbol","Description","Qty (Quantity)","Price","Mkt Val (Market Value)","Cost Basis"
"KO","COCA COLA CO","40","$98.79","$3,951.60","$2,360.00"
"Cash & Cash Investments","--","--","--","$1,000.00","--"
"Account Total","--","--","--","$4,951.60","$2,360.00"
"""
FIDELITY = """Account Number,Account Name,Symbol,Description,Quantity,Last Price,Current Value,Cost Basis Total,Average Cost Basis
Z1234,Individual,SPAXX**,HELD IN MONEY MARKET,,,$512.20,,
Z1234,Individual,ORCL,ORACLE CORP,12,$115.00,"$1,380.00","$1,200.00",$100.00

"The data and information in this spreadsheet is provided to you solely for your use..."
"""


def test_csv_import_three_broker_layouts():
    from argos.positions.csv_import import preview
    ib = preview(IBKR)
    assert ib["ok"] and [r["ticker"] for r in ib["rows"]] == ["NVDA"]
    assert ib["rows"][0]["entry_price"] == 120.5
    assert any("OPT" in s["reason"] for s in ib["skipped"])

    sw = preview(SCHWAB)
    assert sw["ok"] and sw["header_line"] == 3
    assert sw["rows"][0]["ticker"] == "KO" and sw["rows"][0]["qty"] == 40
    assert sw["rows"][0]["entry_price"] == pytest.approx(59.0)   # $2,360 / 40 from total cost basis
    assert len(sw["rows"]) == 1

    fd = preview(FIDELITY)
    assert [r["ticker"] for r in fd["rows"]] == ["ORCL"]
    assert fd["rows"][0]["entry_price"] == 100.0
    assert any(s["symbol"] == "SPAXX**" for s in fd["skipped"])


def test_bridge_exit_manager_sees_real_positions(desk, monkeypatch):
    """Regression: to_risk_context used to drop quantity → exit manager never fired."""
    from argos.nodes.exit_manager import _find_open_position
    from argos.portfolio import state as pstate
    from argos.positions.models import PositionIn
    service, marking = desk
    monkeypatch.delenv("PAPER_PORTFOLIO_PATH", raising=False)
    monkeypatch.setattr(pstate, "LEGACY_PATH", service.POSITIONS_PATH.parent / "nope.json")
    service.create_position(PositionIn(ticker="HELD", qty=7, entry_price=50, entry_date="2026-11-02", stop=45))
    service.create_position(PositionIn(ticker="PAPR", kind="paper", qty=7, entry_price=50,
                                       entry_date="2026-11-02", stop=45))
    _patch_prices(monkeypatch, {"HELD": _bars([50] * 15 + [52]), "PAPR": _bars([50] * 16)})
    ctx = pstate.load_portfolio().to_risk_context()
    state = {"ticker": "HELD", "portfolio_state": ctx}
    pos = _find_open_position(state)
    assert pos is not None and pos["quantity"] == 7 and pos["avg_price"] == 50
    assert pos["stop"] == 45 and pos["entry_date"] == "2026-11-02"
    # paper positions are not shown to the committee as holdings
    assert _find_open_position({"ticker": "PAPR", "portfolio_state": ctx}) is None
