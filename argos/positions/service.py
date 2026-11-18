"""Settings + positions persistence and CRUD (no pricing here — see marking.py)."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from argos.positions.models import (
    POSITIONS_SCHEMA, SETTINGS_SCHEMA, Position, PositionClose, PositionIn,
    PositionPatch, PositionsFile, Settings,
)
from argos.store import DATA_DIR, read_json, update_json, write_json

logger = logging.getLogger(__name__)

SETTINGS_PATH = DATA_DIR / "settings.json"
POSITIONS_PATH = DATA_DIR / "positions.json"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ── Settings ────────────────────────────────────────────────────────────────

def get_settings(path: Path | None = None) -> Settings:
    raw = read_json(path or SETTINGS_PATH, default=None, schema_version=SETTINGS_SCHEMA)
    return Settings(**raw) if raw else Settings()


def save_settings(s: Settings, path: Path | None = None) -> Settings:
    write_json(path or SETTINGS_PATH, s.model_dump())
    return s


# ── Positions ──────────────────────────────────────────────────────────────

def _load(path: Path | None = None) -> PositionsFile:
    raw = read_json(path or POSITIONS_PATH, default=None, schema_version=POSITIONS_SCHEMA)
    return PositionsFile(**raw) if raw else PositionsFile()


def list_positions(status: Optional[str] = None, kind: Optional[str] = None,
                   path: Path | None = None) -> list[Position]:
    ps = _load(path).positions
    return [p for p in ps if (status is None or p.status == status)
            and (kind is None or p.kind == kind)]


def get_position(pid: str, path: Path | None = None) -> Optional[Position]:
    return next((p for p in _load(path).positions if p.id == pid), None)


def _mutate(fn, path: Path | None = None):
    p = path or POSITIONS_PATH
    with update_json(p, lambda: PositionsFile().model_dump()) as raw:
        pf = PositionsFile(**raw)
        result = fn(pf)
        raw.clear()
        raw.update(pf.model_dump())
    return result


def default_stop(entry_price: float, atr: Optional[float], settings: Settings) -> float:
    if atr and atr > 0:
        return round(entry_price - settings.stop_atr_mult * atr, 4)
    return round(entry_price * 0.92, 4)  # no ATR available → 8% fallback


def create_position(inp: PositionIn, atr: Optional[float] = None,
                    sector: Optional[str] = None, settings: Optional[Settings] = None,
                    path: Path | None = None) -> Position:
    s = settings or get_settings()
    stop = inp.stop if inp.stop is not None else default_stop(inp.entry_price, atr, s)
    if stop >= inp.entry_price:
        raise ValueError("stop must be below entry")
    risk_ps = inp.entry_price - stop
    target = inp.target if inp.target is not None else round(inp.entry_price + s.target_r * risk_ps, 4)
    notes = inp.notes
    if inp.stop is None:
        notes = (notes + " " if notes else "") + f"[auto-stop {s.stop_atr_mult}×ATR]"
    pos = Position(
        ticker=inp.ticker, kind=inp.kind, qty=inp.qty, entry_price=inp.entry_price,
        entry_date=inp.entry_date, initial_stop=stop, stop=stop, target=target,
        trail_atr_mult=inp.trail_atr_mult if inp.trail_atr_mult is not None else s.trail_atr_mult,
        highest_close=inp.entry_price,
        time_stop_bars=inp.time_stop_bars if inp.time_stop_bars is not None else s.time_stop_bars,
        sector=sector, fees=inp.fees, notes=notes, source=inp.source, plan_id=inp.plan_id,
        stop_history=[{"at": _now(), "stop": stop, "why": "initial"}],
    )
    _mutate(lambda pf: pf.positions.append(pos), path)
    return pos


def update_position(pid: str, patch: PositionPatch, path: Path | None = None) -> Position:
    def fn(pf: PositionsFile) -> Position:
        p = next((x for x in pf.positions if x.id == pid), None)
        if p is None:
            raise KeyError(pid)
        data = patch.model_dump(exclude_none=True)
        if "stop" in data:
            if data["stop"] != p.stop:
                why = "manual raise" if data["stop"] > p.stop else "manual LOWER (rule break)"
                p.stop_history.append({"at": _now(), "stop": data["stop"], "from": p.stop, "why": why})
        for k, v in data.items():
            setattr(p, k, v)
        p.updated_at = _now()
        return p
    return _mutate(fn, path)


def close_position(pid: str, c: PositionClose, path: Path | None = None) -> Position:
    def fn(pf: PositionsFile) -> Position:
        p = next((x for x in pf.positions if x.id == pid), None)
        if p is None:
            raise KeyError(pid)
        if p.status == "closed":
            raise ValueError("position already closed")
        p.status = "closed"
        p.exit_price, p.exit_date, p.exit_reason = c.exit_price, c.exit_date, c.exit_reason
        p.fees += c.fees
        p.updated_at = _now()
        return p
    return _mutate(fn, path)


def delete_position(pid: str, path: Path | None = None) -> None:
    def fn(pf: PositionsFile) -> None:
        before = len(pf.positions)
        pf.positions = [x for x in pf.positions if x.id != pid]
        if len(pf.positions) == before:
            raise KeyError(pid)
    _mutate(fn, path)


def apply_updates(updates: dict[str, dict], path: Path | None = None) -> None:
    """Persist marking side-effects (trail ratchet, highest_close, splits)."""
    if not updates:
        return

    def fn(pf: PositionsFile) -> None:
        for p in pf.positions:
            u = updates.get(p.id)
            if not u:
                continue
            for k, v in u.items():
                if k == "stop_history_append":
                    p.stop_history.append(v)
                elif k == "splits_applied_extend":
                    p.splits_applied.extend(v)
                else:
                    setattr(p, k, v)
            p.updated_at = _now()
    _mutate(fn, path)


def export_all() -> dict:
    return {"settings": get_settings().model_dump(),
            "positions": _load().model_dump(), "exported_at": _now()}


__all__ = ["get_settings", "save_settings", "list_positions", "get_position",
           "create_position", "update_position", "close_position", "delete_position",
           "apply_updates", "default_stop", "export_all", "SETTINGS_PATH", "POSITIONS_PATH"]
