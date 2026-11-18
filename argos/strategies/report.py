"""Metrics for rule backtests: performance, block-bootstrap CIs, paired
comparison vs buy-and-hold, deflated Sharpe.

Bootstrap: circular block bootstrap (block = 20 sessions) — daily returns
are autocorrelated in volatility, so iid resampling understates the CI.
Paired: the rule and buy-and-hold are resampled with the SAME blocks, so the
CI of (Sharpe_rule − Sharpe_bh) reflects their correlation.
"""
from __future__ import annotations

import math
from typing import Optional

import numpy as np
import pandas as pd

from argos.validation.deflated_sharpe import deflated_sharpe

BLOCK = 20
N_BOOT = 1000


def _sharpe(r: np.ndarray) -> float:
    sd = r.std(ddof=1)
    return float(r.mean() / sd * math.sqrt(252)) if sd > 0 else 0.0


def perf(nav: pd.Series, trades: Optional[list[dict]] = None, exposure: Optional[float] = None) -> dict:
    nav = nav.dropna()
    r = nav.pct_change().dropna().to_numpy()
    if len(r) < 20:
        return {"n_days": len(r)}
    years = len(r) / 252
    cagr = float(nav.iloc[-1] / nav.iloc[0]) ** (1 / years) - 1 if years > 0 else None
    dd = nav / nav.cummax() - 1
    downside = r[r < 0]
    sortino = float(r.mean() / downside.std(ddof=1) * math.sqrt(252)) if len(downside) > 1 else None
    closed = [t for t in (trades or []) if t.get("exit")]
    wins = [t for t in closed if t["ret"] > 0]
    out = {
        "n_days": len(r), "start": nav.index[0].strftime("%Y-%m-%d"), "end": nav.index[-1].strftime("%Y-%m-%d"),
        "total_return": float(nav.iloc[-1] / nav.iloc[0] - 1), "cagr": cagr,
        "vol": float(r.std(ddof=1) * math.sqrt(252)), "sharpe": _sharpe(r), "sortino": sortino,
        "max_dd": float(dd.min()), "calmar": (cagr / abs(float(dd.min()))) if cagr is not None and dd.min() < 0 else None,
        "exposure": exposure, "n_trades": len(closed),
        "win_rate": (len(wins) / len(closed)) if closed else None,
        "avg_trade": (float(np.mean([t["ret"] for t in closed])) if closed else None),
        "stop_exits": sum(1 for t in closed if t.get("reason") == "stop"),
    }
    return out


def _block_indices(n: int, rng: np.random.Generator, block: int = BLOCK) -> np.ndarray:
    starts = rng.integers(0, n, size=math.ceil(n / block))
    idx = (starts[:, None] + np.arange(block)[None, :]).ravel() % n
    return idx[:n]


def sharpe_ci(nav: pd.Series, seed: int = 7) -> tuple[Optional[float], Optional[float]]:
    r = nav.pct_change().dropna().to_numpy()
    if len(r) < 60:
        return (None, None)
    rng = np.random.default_rng(seed)
    s = [_sharpe(r[_block_indices(len(r), rng)]) for _ in range(N_BOOT)]
    return (float(np.percentile(s, 2.5)), float(np.percentile(s, 97.5)))


def paired_vs_bh(nav: pd.Series, bh_nav: pd.Series, seed: int = 11) -> dict:
    j = pd.concat([nav.pct_change(), bh_nav.pct_change()], axis=1).dropna().to_numpy()
    if len(j) < 60:
        return {}
    rng = np.random.default_rng(seed)
    d_sh, d_dd = [], []
    for _ in range(N_BOOT):
        ii = _block_indices(len(j), rng)
        a, b = j[ii, 0], j[ii, 1]
        d_sh.append(_sharpe(a) - _sharpe(b))
        ea, eb = np.cumprod(1 + a), np.cumprod(1 + b)
        d_dd.append(float((ea / np.maximum.accumulate(ea) - 1).min() - (eb / np.maximum.accumulate(eb) - 1).min()))
    obs = _sharpe(j[:, 0]) - _sharpe(j[:, 1])
    return {"sharpe_diff": obs,
            "sharpe_diff_ci95": [float(np.percentile(d_sh, 2.5)), float(np.percentile(d_sh, 97.5))],
            "p_rule_better": float(np.mean(np.array(d_sh) > 0)),
            "maxdd_diff_ci95": [float(np.percentile(d_dd, 2.5)), float(np.percentile(d_dd, 97.5))]}


def dsr(nav: pd.Series, n_trials: int) -> dict:
    r = nav.pct_change().dropna().tolist()
    return deflated_sharpe(r, n_trials=n_trials)


__all__ = ["perf", "sharpe_ci", "paired_vs_bh", "dsr"]
