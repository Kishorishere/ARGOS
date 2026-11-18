"""Settings + position records (Pydantic) — the trader desk's own state.

Stored in `data/settings.json` and `data/positions.json` (gitignored —
private), via `argos.store` (atomic + locked). Secrets (Telegram/SMTP) are
NEVER stored here; they live only in `.env`.

R convention: one R = entry_price − initial_stop per share. `initial_stop`
is frozen at entry; the working `stop` may only ratchet UP (trailing), so R
multiples stay comparable across the life of a trade.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

SETTINGS_SCHEMA = 1
POSITIONS_SCHEMA = 1


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class AlertChannels(BaseModel):
    dashboard: bool = True
    telegram: bool = False
    email: bool = False


class Settings(BaseModel):
    schema_version: int = SETTINGS_SCHEMA
    equity: float = Field(10_000.0, gt=0, description="Account equity in USD at equity_asof")
    equity_asof: Optional[str] = None
    risk_pct: float = Field(0.01, gt=0, le=0.05, description="Risk per trade as a fraction of equity")
    max_open_risk_pct: float = Field(0.06, gt=0, le=0.5, description="Cap on total open heat")
    max_sector_pct: float = Field(0.30, gt=0, le=1.0)
    stop_atr_mult: float = Field(2.0, gt=0, le=10)
    target_r: float = Field(2.0, gt=0, le=20)
    trail_atr_mult: Optional[float] = Field(3.0, gt=0, le=20)
    time_stop_bars: int = Field(20, ge=1, le=500)
    near_stop_r: float = Field(0.5, ge=0, le=5)
    alert_channels: AlertChannels = Field(default_factory=AlertChannels)
    brief_times_et: list[str] = Field(default_factory=lambda: ["08:45", "16:30"])
    watchlist_alerts: bool = True

    @field_validator("brief_times_et")
    @classmethod
    def _hhmm(cls, v: list[str]) -> list[str]:
        for t in v:
            h, m = t.split(":")
            assert 0 <= int(h) < 24 and 0 <= int(m) < 60, f"bad time {t}"
        return v


class PositionIn(BaseModel):
    """What the user (or the plan card / CSV import) submits."""
    ticker: str
    kind: Literal["real", "paper"] = "real"
    qty: float = Field(gt=0)
    entry_price: float = Field(gt=0)
    entry_date: str
    stop: Optional[float] = Field(None, gt=0, description="Initial stop; default = entry − stop_atr_mult×ATR")
    target: Optional[float] = Field(None, gt=0)
    trail_atr_mult: Optional[float] = Field(None, ge=0, description="None → settings default; 0 → no trailing stop")
    time_stop_bars: Optional[int] = None
    fees: float = 0.0
    notes: str = ""
    source: Literal["manual", "csv", "plan"] = "manual"
    plan_id: Optional[str] = None

    @field_validator("ticker")
    @classmethod
    def _upper(cls, v: str) -> str:
        v = v.strip().upper()
        assert v and len(v) <= 12, "ticker required"
        return v

    @model_validator(mode="after")
    def _stop_below_entry(self):
        if self.stop is not None and self.stop >= self.entry_price:
            raise ValueError("stop must be below entry for a long position")
        if self.target is not None and self.target <= self.entry_price:
            raise ValueError("target must be above entry for a long position")
        return self


class PositionPatch(BaseModel):
    stop: Optional[float] = Field(None, gt=0)
    target: Optional[float] = Field(None, gt=0)
    trail_atr_mult: Optional[float] = None
    time_stop_bars: Optional[int] = None
    notes: Optional[str] = None
    qty: Optional[float] = Field(None, gt=0)


class PositionClose(BaseModel):
    exit_price: float = Field(gt=0)
    exit_date: str
    exit_reason: Literal["stop", "target", "trailing", "time", "manual", "earnings", "other"] = "manual"
    fees: float = 0.0


class Position(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    ticker: str
    side: Literal["long"] = "long"
    kind: Literal["real", "paper"] = "real"
    qty: float
    entry_price: float
    entry_date: str
    initial_stop: float
    stop: float
    target: Optional[float] = None
    trail_atr_mult: Optional[float] = None
    highest_close: Optional[float] = None
    time_stop_bars: Optional[int] = None
    sector: Optional[str] = None
    status: Literal["open", "closed"] = "open"
    exit_price: Optional[float] = None
    exit_date: Optional[str] = None
    exit_reason: Optional[str] = None
    fees: float = 0.0
    notes: str = ""
    source: Literal["manual", "csv", "plan"] = "manual"
    plan_id: Optional[str] = None
    split_factor_applied: float = 1.0
    splits_applied: list[str] = Field(default_factory=list)
    stop_history: list[dict] = Field(default_factory=list)
    created_at: str = Field(default_factory=_now)
    updated_at: str = Field(default_factory=_now)

    @property
    def risk_per_share(self) -> float:
        return max(self.entry_price - self.initial_stop, 1e-9)

    @property
    def initial_risk(self) -> float:
        return self.qty * self.risk_per_share

    def realized_pnl(self) -> Optional[float]:
        if self.status != "closed" or self.exit_price is None:
            return None
        return (self.exit_price - self.entry_price) * self.qty - self.fees

    def realized_r(self) -> Optional[float]:
        pnl = self.realized_pnl()
        return None if pnl is None else pnl / max(self.initial_risk, 1e-9)


class PositionsFile(BaseModel):
    schema_version: int = POSITIONS_SCHEMA
    positions: list[Position] = Field(default_factory=list)


__all__ = ["Settings", "AlertChannels", "Position", "PositionIn", "PositionPatch",
           "PositionClose", "PositionsFile", "SETTINGS_SCHEMA", "POSITIONS_SCHEMA"]
