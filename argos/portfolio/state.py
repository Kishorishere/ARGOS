"""Portfolio snapshot handed to the LLM pipeline (risk manager, exit manager,
pre-gate "open position" rule).

Source of truth (trader desk M1): open REAL positions in
`data/positions.json` (managed via the Positions page / API, see
`argos.positions`). Paper positions are a separate forward-test book and are
NOT shown to the committee as holdings.

Legacy: an explicit `path` argument or `$PAPER_PORTFOLIO_PATH` still loads
the old hand-edited JSON shape:

    {"cash": 100000.0, "day_pnl": 0.0,
     "positions": [{"ticker": "NABIL", "sector": "Commercial Banks",
                    "quantity": 100, "avg_price": 1050.5, "market_price": 1080.0}]}

`to_risk_context()` now carries quantity / avg_price / entry_date /
bars_held / stop / target per position. (It used to emit only ticker,
sector, weight and P&L, so `exit_manager._find_open_position` — which needs
`quantity > 0` — and the pre-gate's open-position rule could never fire.)
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[2]
LEGACY_PATH = REPO_ROOT / "data" / "portfolio.json"


class Position(BaseModel):
    ticker: str
    sector: str = "Unknown"
    quantity: float = 0.0
    avg_price: float = 0.0
    market_price: float = 0.0
    entry_date: Optional[str] = None
    bars_held: int = 0
    stop: Optional[float] = None
    target: Optional[float] = None

    @property
    def market_value(self) -> float:
        return self.quantity * self.market_price

    @property
    def unrealized_pnl(self) -> float:
        return (self.market_price - self.avg_price) * self.quantity


class PortfolioSnapshot(BaseModel):
    cash: float = 100_000.0
    day_pnl: float = 0.0
    positions: list[Position] = Field(default_factory=list)

    def gross_exposure(self) -> float:
        return sum(abs(p.market_value) for p in self.positions)

    def total_equity(self) -> float:
        return self.cash + sum(p.market_value for p in self.positions)

    def sector_weights(self) -> dict[str, float]:
        eq = max(self.total_equity(), 1e-9)
        weights: dict[str, float] = {}
        for p in self.positions:
            weights[p.sector] = weights.get(p.sector, 0.0) + p.market_value / eq
        return weights

    def to_risk_context(self) -> dict:
        """Compact dict the Risk Manager / Exit Manager reason about."""
        eq = max(self.total_equity(), 1e-9)
        return {
            "cash": round(self.cash, 2),
            "total_equity": round(self.total_equity(), 2),
            "cash_pct": round(100 * self.cash / eq, 2),
            "gross_exposure_pct": round(100 * self.gross_exposure() / eq, 2),
            "day_pnl": round(self.day_pnl, 2),
            "day_pnl_pct": round(100 * self.day_pnl / eq, 3),
            "n_positions": len(self.positions),
            "positions": [
                {
                    "ticker": p.ticker,
                    "sector": p.sector,
                    "quantity": p.quantity,
                    "avg_price": round(p.avg_price, 4),
                    "market_price": round(p.market_price, 4),
                    "entry_date": p.entry_date,
                    "bars_held": p.bars_held,
                    "stop": p.stop,
                    "target": p.target,
                    "weight_pct": round(100 * p.market_value / eq, 2),
                    "unrealized_pnl": round(p.unrealized_pnl, 2),
                }
                for p in self.positions
            ],
            "sector_weights_pct": {
                k: round(100 * v, 2) for k, v in self.sector_weights().items()
            },
        }


def empty_portfolio() -> PortfolioSnapshot:
    return PortfolioSnapshot()


def _from_legacy(resolved: Path) -> PortfolioSnapshot:
    if not resolved.exists():
        logger.info("Paper portfolio not found at %s — starting with empty portfolio", resolved)
        return empty_portfolio()
    try:
        raw = json.loads(resolved.read_text(encoding="utf-8"))
        return PortfolioSnapshot(**raw)
    except Exception as e:  # noqa: BLE001
        logger.warning("Failed to load paper portfolio at %s: %s — using empty", resolved, e)
        return empty_portfolio()


def _from_positions(mark: bool = True) -> Optional[PortfolioSnapshot]:
    """Open REAL positions from data/positions.json → PortfolioSnapshot.
    Marks with cached prices when available; falls back to entry price."""
    try:
        from argos.positions.service import POSITIONS_PATH, get_settings, list_positions
    except Exception:  # noqa: BLE001
        return None
    if not POSITIONS_PATH.exists():
        return None
    settings = get_settings()
    real = [p for p in list_positions(status="open") if p.kind == "real"]
    views: dict[str, dict] = {}
    if mark and real:
        try:
            from argos.positions.marking import mark_portfolio
            m = mark_portfolio(settings, list_positions(), persist=False)
            views = {v["id"]: v for v in m["positions"]}
            eq = m["books"]["real"]["sizing_equity"]
        except Exception as e:  # noqa: BLE001
            logger.warning("portfolio marking failed (%s) — using entry prices", e)
            eq = settings.equity
    else:
        eq = settings.equity
    cost = sum(p.qty * p.entry_price for p in real)
    positions = []
    for p in real:
        v = views.get(p.id, {})
        positions.append(Position(
            ticker=p.ticker, sector=p.sector or "Unknown", quantity=p.qty,
            avg_price=p.entry_price, market_price=float(v.get("mark") or p.entry_price),
            entry_date=p.entry_date, bars_held=int(v.get("bars_held") or 0),
            stop=v.get("stop", p.stop), target=p.target,
        ))
    return PortfolioSnapshot(cash=eq - cost, day_pnl=0.0, positions=positions)


def load_portfolio(path: str | Path | None = None) -> PortfolioSnapshot:
    """Load the portfolio the committee should see.

    Resolution order:
      1. explicit `path` argument (legacy JSON shape)
      2. $PAPER_PORTFOLIO_PATH (legacy JSON shape)
      3. data/positions.json — open REAL positions (trader desk)
      4. data/portfolio.json (legacy) — with a warning if it coexists with (3)
      5. empty portfolio
    """
    if path is not None:
        return _from_legacy(Path(path))
    if os.environ.get("PAPER_PORTFOLIO_PATH"):
        return _from_legacy(Path(os.environ["PAPER_PORTFOLIO_PATH"]))
    snap = _from_positions()
    if snap is not None:
        if LEGACY_PATH.exists():
            logger.warning("Both data/positions.json and legacy data/portfolio.json exist — "
                           "using positions.json; the legacy file is ignored.")
        return snap
    return _from_legacy(LEGACY_PATH)
