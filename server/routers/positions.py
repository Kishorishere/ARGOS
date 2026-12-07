"""Positions API — real + paper books, marked to market (zero LLM).

  GET    /api/positions                 marked open positions + closed + per-book aggregates
  POST   /api/positions                 create (stop defaults to entry − k×ATR)
  POST   /api/positions/refresh         mark + PERSIST trail ratchet / splits / highest close
  PATCH  /api/positions/{id}            edit stop/target/trail/notes/qty
  POST   /api/positions/{id}/close      close at a price/date with a reason
  DELETE /api/positions/{id}
  POST   /api/positions/import          CSV preview (nothing written)
  POST   /api/positions/import/commit   create the previewed rows
  GET    /api/positions/export          JSON backup of settings + positions
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from argos.positions.models import PositionClose, PositionIn, PositionPatch
from argos.positions import service as svc

router = APIRouter(prefix="/api/positions", tags=["positions"])


def _today() -> str:
    """Live as_of = the NY session (never the local Nepal date)."""
    from argos.market_calendar import live_as_of
    return live_as_of()


def _is_live(as_of: str) -> bool:
    from argos.market_calendar import is_live_as_of
    return is_live_as_of(as_of)


def _atr_at(ticker: str, as_of: str) -> Optional[float]:
    from argos.data.ohlcv_loader import load_ohlcv
    from argos.positions.marking import atr_from_bars
    try:
        w = load_ohlcv(ticker, as_of, lookback_days=90, allow_today=_is_live(as_of))
        return atr_from_bars(w["ohlcv"])
    except Exception:  # noqa: BLE001
        return None


def _sector(ticker: str) -> Optional[str]:
    try:
        from argos.positions.sectors import sector_of
        return sector_of(ticker)
    except Exception:  # noqa: BLE001
        return None


def _marked(persist: bool = False) -> dict:
    from argos.positions.marking import mark_portfolio
    return mark_portfolio(svc.get_settings(), svc.list_positions(), persist=persist)


@router.get("")
def positions() -> dict:
    return _marked(persist=False)


@router.post("/refresh")
def refresh() -> dict:
    return _marked(persist=True)


@router.post("")
def create(inp: PositionIn) -> dict:
    atr = None if inp.stop is not None else _atr_at(inp.ticker, inp.entry_date)
    try:
        p = svc.create_position(inp, atr=atr, sector=_sector(inp.ticker))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return {"position": p.model_dump()}


@router.patch("/{pid}")
def patch(pid: str, body: PositionPatch) -> dict:
    try:
        p = svc.update_position(pid, body)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=f"no position {pid}") from e
    return {"position": p.model_dump()}


@router.post("/{pid}/close")
def close(pid: str, body: PositionClose) -> dict:
    try:
        p = svc.close_position(pid, body)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=f"no position {pid}") from e
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    return {"position": p.model_dump(), "realized_pnl": p.realized_pnl(), "realized_r": p.realized_r()}


@router.delete("/{pid}")
def delete(pid: str) -> dict:
    try:
        svc.delete_position(pid)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=f"no position {pid}") from e
    return {"deleted": pid}


@router.get("/export")
def export() -> dict:
    return svc.export_all()


class ImportPreviewIn(BaseModel):
    text: str = Field(..., max_length=2_000_000)
    mapping: Optional[dict[str, str]] = None


@router.post("/import")
def import_preview(body: ImportPreviewIn) -> dict:
    from argos.positions.csv_import import preview
    return preview(body.text, body.mapping)


class ImportRow(BaseModel):
    ticker: str
    qty: float = Field(gt=0)
    entry_price: float = Field(gt=0)
    entry_date: Optional[str] = None
    stop: Optional[float] = None


class ImportCommitIn(BaseModel):
    rows: list[ImportRow]
    kind: Literal["real", "paper"] = "real"


@router.post("/import/commit")
def import_commit(body: ImportCommitIn) -> dict:
    created, errors = [], []
    for r in body.rows:
        d = (r.entry_date or _today())[:10]
        try:
            inp = PositionIn(ticker=r.ticker, kind=body.kind, qty=r.qty, entry_price=r.entry_price,
                             entry_date=d, stop=r.stop, source="csv")
            atr = None if r.stop is not None else _atr_at(inp.ticker, d)
            created.append(svc.create_position(inp, atr=atr, sector=_sector(inp.ticker)).model_dump())
        except Exception as e:  # noqa: BLE001
            errors.append({"ticker": r.ticker, "error": str(e)})
    return {"created": created, "errors": errors}
