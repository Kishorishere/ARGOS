"""Move-size forecast as a desk input (zero LLM tokens).

For a stock and a decision date a walk-forward LightGBM model gives three
probabilities for the next horizon, in the trader profile's bands:

    p_up   the move is at least +band          (a BUY would be scored right)
    p_dn   the move is at most -band           (a SELL would be scored right)
    p_big  the move goes beyond the critical   (a HOLD would be scored wrong)
           level, either way

Measured out of sample on 126,226 stock-weeks, 2016-2026
(reports/signal_census/ml.md, gate_path_check.md): AUC 0.79 for p_big, while
direction is close to a coin flip. So the desk uses the SIZE of the expected
move to decide when a trade is worth considering, and to give the PM a
measured starting point for its zone probabilities.

The forecasts are a batch job, not a model call per decision:

    python scripts/diagnostics/signal_panel_build.py --prices --events --panel
    python scripts/diagnostics/signal_ml.py --refit

writes data/cache/signal_panel/ml_oos.pkl, one row per (ticker, weekly date).
Every row was predicted by a model fitted only on earlier years, with a
buffer, so reading it for a past date is causal. A stock or date that is not
in the table has NO forecast: callers treat that as unknown, never as calm.
"""
from __future__ import annotations

import hashlib
import os
import pickle
from functools import lru_cache
from pathlib import Path
from typing import Optional

import pandas as pd

DEFAULT_TABLE = Path(__file__).resolve().parents[2] / "data" / "cache" / "signal_panel" / "ml_oos.pkl"
Q = 0.55                    # direction accuracy the gate assumes; fixed before any result, not tuned
GATE_RULE = f"{Q} * (p_up + p_dn) > 1 - p_big"
MAX_AGE_DAYS = 6            # a weekly forecast serves the week it was made for


@lru_cache(maxsize=4)
def load_table(horizon: str = "1w") -> Optional[pd.DataFrame]:
    path = Path(os.environ.get("MOVE_SIZE_TABLE") or DEFAULT_TABLE)
    if not path.exists():
        return None
    raw = path.read_bytes()
    table = pickle.loads(raw).get(horizon)      # local cache written by scripts/diagnostics/signal_ml.py on this machine
    if table is not None:
        table.attrs["table"] = f"{path.name}:{hashlib.sha256(raw).hexdigest()[:12]}"
    return table


def lookup(ticker: str, as_of: str, horizon: str = "1w", table: Optional[pd.DataFrame] = None) -> Optional[dict]:
    """The last forecast made at or before the decision date, if it is recent enough."""
    t = load_table(horizon) if table is None else table
    if t is None:
        return None
    d = pd.Timestamp(as_of)
    rows = t[(t["ticker"] == ticker.upper()) & (t["date"] <= d) & (t["date"] >= d - pd.Timedelta(days=MAX_AGE_DAYS))]
    rows = rows.dropna(subset=["p_up", "p_dn", "p_big"])
    if rows.empty:
        return None
    r = rows.loc[rows["date"].idxmax()]
    return {"p_up": float(r["p_up"]), "p_dn": float(r["p_dn"]), "p_big": float(r["p_big"]),
            "as_of": r["date"].strftime("%Y-%m-%d"), "horizon": horizon, "table": t.attrs.get("table")}


def gate_open(p: dict) -> bool:
    """Is a trade worth considering? True when a direction call that is right
    Q of the time on moves beyond the band would be scored above HOLD."""
    return Q * (p["p_up"] + p["p_dn"]) > 1 - p["p_big"]


def rule_action(p: dict) -> str:
    """The zero-token rule: HOLD outside the gate, the likelier side inside it."""
    if not gate_open(p):
        return "hold"
    return "buy" if p["p_up"] > p["p_dn"] else "sell"


def zone_prior(p: dict) -> dict:
    """Five zone probabilities that agree with the three forecasts.

    The model does not say how a move beyond the critical level splits between
    up and down, so it is split in the proportion p_up : p_dn. The three
    forecasts come from separate models and can disagree slightly; they are
    repaired first (p_up + p_dn <= 1, p_big <= p_up + p_dn).
    """
    up, dn = max(p["p_up"], 0.0), max(p["p_dn"], 0.0)
    if up + dn > 1:
        up, dn = up / (up + dn), dn / (up + dn)
    big = min(max(p["p_big"], 0.0), up + dn)
    share = up / (up + dn) if up + dn > 0 else 0.5
    return {"p_up": big * share, "p_gray_up": up - big * share, "p_flat": max(0.0, 1 - up - dn),
            "p_gray_down": dn - big * (1 - share), "p_down": big * (1 - share)}


def forecast(ticker: str, as_of: str, horizon: str = "1w", table: Optional[pd.DataFrame] = None) -> Optional[dict]:
    """Everything the gate, the PM and the journal need, or None when the stock or date is not covered."""
    p = lookup(ticker, as_of, horizon, table)
    if p is None:
        return None
    return {**p, "gate_open": gate_open(p), "gate_rule": GATE_RULE, "rule_action": rule_action(p),
            "zone_prior": {k: round(v, 4) for k, v in zone_prior(p).items()}}


def hold_kind(action: Optional[str], fc: Optional[dict]) -> Optional[str]:
    """Label an abstention so its quality can be measured afterwards.

    calm     no big move expected: out of sample HOLD was scored right on about
             80% of such weeks.
    no_view  a move was expected and the desk took no side: HOLD was scored
             right on under 40% of such weeks.
    """
    if (action or "").lower() != "hold" or not fc:
        return None
    return "no_view" if fc["gate_open"] else "calm"
