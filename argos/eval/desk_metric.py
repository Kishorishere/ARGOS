"""Desk metric: score BUY / HOLD / SELL calls the way a trading desk would.

For a horizon h the trader profile gives a HOLD band ±b and a critical move ±c
(b < c). The realized move r over h bars falls into one of five zones:

    UP     r >= +c          correct call: BUY
    GRAY+  +b <= r < +c     soft: HOLD ok, BUY ok (made money, missed target), SELL fails
    FLAT   |r| < b          correct call: HOLD
    GRAY-  -c < r <= -b     soft: HOLD ok, SELL ok, BUY fails
    DOWN   r <= -c          correct call: SELL

Two labels are produced per (date, horizon):
  * close  - the close h bars later decides the zone.
  * path   - for a BUY/SELL, a stop hit (high/low) before the critical level
             counts as a failure even if the close lands in the right zone
             (stop-before-target, as a desk books it).

Metrics (`score`): soft accuracy, per-zone recall (UP-capture, DOWN-capture,
FLAT-respect), macro-F1 over {BUY, HOLD, SELL} vs {UP, FLAT, DOWN}, wrong-way
trades, missed big moves, coverage, and bootstrap CIs. `baselines` scores
always-HOLD / always-BUY / always-SELL / random-at-the-same-mix on the same rows.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
PROFILE_DIR = REPO / "data" / "trader_profiles"
ZONES = ("UP", "GRAY+", "FLAT", "GRAY-", "DOWN")
ACTIONS = ("buy", "hold", "sell")


@dataclass(frozen=True)
class Band:
    horizon: str
    bars: int
    hold_band_pct: float
    critical_pct: float
    stop_pct: float


def load_profile(name: str = "default_swing") -> dict:
    path = PROFILE_DIR / f"{name}.json"
    prof = json.loads(path.read_text(encoding="utf-8"))
    for h, v in prof["horizons"].items():
        assert 0 < v["hold_band_pct"] < v["critical_pct"], f"{name}/{h}: need 0 < band < critical"
    return prof


def bands(profile: dict) -> dict[str, Band]:
    return {h: Band(h, int(v["bars"]), float(v["hold_band_pct"]), float(v["critical_pct"]),
                    float(v["stop_pct"])) for h, v in profile["horizons"].items()}


def profile_hash(profile: dict) -> str:
    import hashlib
    return hashlib.sha256(json.dumps(profile["horizons"], sort_keys=True).encode()).hexdigest()[:12]


# ── Labels ────────────────────────────────────────────────────────────────

def zone_of(r_pct: float, b: float, c: float) -> Optional[str]:
    if r_pct is None or not np.isfinite(r_pct):
        return None
    if r_pct >= c:
        return "UP"
    if r_pct <= -c:
        return "DOWN"
    if abs(r_pct) < b:
        return "FLAT"
    return "GRAY+" if r_pct > 0 else "GRAY-"


def label(prices: pd.DataFrame, as_of: str | pd.Timestamp, band: Band) -> dict:
    """Realized outcome for one decision. `prices` has Open/High/Low/Close and a
    DatetimeIndex; the decision is made at the as-of close."""
    idx = prices.index
    pos = idx.searchsorted(pd.Timestamp(as_of), side="right") - 1
    if pos < 0 or pos + band.bars >= len(idx):
        return {"zone": None, "r_pct": None, "path": None}
    p0 = float(prices["Close"].iloc[pos])
    fwd = prices.iloc[pos + 1: pos + 1 + band.bars]
    r = (float(fwd["Close"].iloc[-1]) / p0 - 1) * 100
    up = (fwd["High"] / p0 - 1) * 100
    dn = (fwd["Low"] / p0 - 1) * 100
    # first bar where each level is touched (inf = never)
    def first(mask) -> float:
        hits = np.flatnonzero(mask.to_numpy())
        return float(hits[0]) if len(hits) else np.inf
    long_target, long_stop = first(up >= band.critical_pct), first(dn <= -band.stop_pct)
    short_target, short_stop = first(dn <= -band.critical_pct), first(up >= band.stop_pct)
    return {
        "zone": zone_of(r, band.hold_band_pct, band.critical_pct), "r_pct": r,
        "max_up_pct": float(up.max()), "max_dn_pct": float(dn.min()),
        # a same-bar touch of target and stop is booked as the stop (conservative)
        "long_target_first": bool(long_target < np.inf and long_target < long_stop),
        "short_target_first": bool(short_target < np.inf and short_target < short_stop),
        "long_stopped": bool(long_stop < np.inf and long_stop <= long_target),
        "short_stopped": bool(short_stop < np.inf and short_stop <= short_target),
    }


# ── Scoring ───────────────────────────────────────────────────────────────

def correct(action: str, zone: str, gray: str = "soft") -> Optional[bool]:
    """Close-label correctness of one call. gray: soft | strict | exclude."""
    a = (action or "hold").lower()
    if zone is None:
        return None
    if zone in ("GRAY+", "GRAY-"):
        if gray == "exclude":
            return None
        if gray == "strict":
            return a == "hold"
        right_way = (a == "buy" and zone == "GRAY+") or (a == "sell" and zone == "GRAY-")
        return a == "hold" or right_way
    return {"UP": a == "buy", "FLAT": a == "hold", "DOWN": a == "sell"}[zone]


def correct_path(action: str, lab: dict, gray: str = "soft") -> Optional[bool]:
    """Path-label correctness: a trade that hit its stop before the critical
    level is a failure; a trade that hit the critical level first is a success
    even if the close later fell back. HOLD is scored on the close zone."""
    a = (action or "hold").lower()
    z = lab.get("zone")
    if z is None:
        return None
    if a == "buy":
        if lab.get("long_target_first"):
            return True
        if lab.get("long_stopped"):
            return False
    elif a == "sell":
        if lab.get("short_target_first"):
            return True
        if lab.get("short_stopped"):
            return False
    return correct(a, z, gray)


def _f1(tp: int, fp: int, fn: int) -> float:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return 2 * p * r / (p + r) if p + r else 0.0


def score(actions: Iterable[str], zones: Iterable[str], gray: str = "soft",
          path_ok: Optional[Iterable[Optional[bool]]] = None, n_boot: int = 1000,
          seed: int = 0) -> dict:
    a = np.array([(x or "hold").lower() for x in actions], dtype=object)
    z = np.array(list(zones), dtype=object)
    keep = np.array([zz is not None for zz in z])
    a, z = a[keep], z[keep]
    ok = np.array([correct(x, y, gray) for x, y in zip(a, z)], dtype=object)
    scored = np.array([o is not None for o in ok])
    acc_vec = ok[scored].astype(bool)
    out = {"n": int(len(a)), "n_scored": int(scored.sum()),
           "accuracy": float(acc_vec.mean()) if len(acc_vec) else None}
    if path_ok is not None:
        po = np.array(list(path_ok), dtype=object)[keep]
        pv = np.array([p for p in po if p is not None], dtype=bool)
        out["accuracy_path"] = float(pv.mean()) if len(pv) else None
    rng = np.random.default_rng(seed)
    if len(acc_vec) and n_boot > 0:
        boots = [acc_vec[rng.integers(0, len(acc_vec), len(acc_vec))].mean() for _ in range(n_boot)]
        out["accuracy_ci95"] = [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]
    # confusion on the three clear zones
    conf = {act: {zz: int(((a == act) & (z == zz)).sum()) for zz in ZONES} for act in ACTIONS}
    out["confusion"] = conf
    cnt = {zz: int((z == zz).sum()) for zz in ZONES}
    out["zone_counts"] = cnt
    out["up_capture"] = conf["buy"]["UP"] / cnt["UP"] if cnt["UP"] else None
    out["down_capture"] = conf["sell"]["DOWN"] / cnt["DOWN"] if cnt["DOWN"] else None
    out["flat_respect"] = conf["hold"]["FLAT"] / cnt["FLAT"] if cnt["FLAT"] else None
    clear = np.isin(z, ["UP", "FLAT", "DOWN"])
    pairs = [("buy", "UP"), ("hold", "FLAT"), ("sell", "DOWN")]
    f1s = []
    for act, zz in pairs:
        tp = int(((a == act) & (z == zz) & clear).sum())
        fp = int(((a == act) & (z != zz) & clear).sum())
        fn = int(((a != act) & (z == zz)).sum())
        f1s.append(_f1(tp, fp, fn))
    out["macro_f1"] = float(np.mean(f1s))
    out["wrong_way"] = int(((a == "buy") & np.isin(z, ["DOWN", "GRAY-"])).sum()
                           + ((a == "sell") & np.isin(z, ["UP", "GRAY+"])).sum())
    out["missed_big_moves"] = int(((a == "hold") & np.isin(z, ["UP", "DOWN"])).sum())
    out["coverage"] = float((a != "hold").mean()) if len(a) else None
    out["mix"] = {act: int((a == act).sum()) for act in ACTIONS}
    return out


def baselines(zones: Iterable[str], mix: Optional[dict] = None, gray: str = "soft",
              n_random: int = 500, seed: int = 0) -> dict:
    z = [x for x in zones if x is not None]
    res = {name: score([act] * len(z), z, gray, n_boot=0)
           for name, act in (("always_hold", "hold"), ("always_buy", "buy"), ("always_sell", "sell"))}
    if mix and sum(mix.values()):
        rng = np.random.default_rng(seed)
        p = np.array([mix.get(a, 0) for a in ACTIONS], dtype=float)
        p /= p.sum()
        accs, f1s = [], []
        for _ in range(n_random):
            acts = rng.choice(ACTIONS, size=len(z), p=p)
            s = score(acts, z, gray, n_boot=0)
            accs.append(s["accuracy"])
            f1s.append(s["macro_f1"])
        res["random_same_mix"] = {"accuracy": float(np.mean(accs)),
                                  "accuracy_ci95": [float(np.percentile(accs, 2.5)), float(np.percentile(accs, 97.5))],
                                  "macro_f1": float(np.mean(f1s))}
    return res


# ── Decision scorecard ────────────────────────────────────────────────────

def _wilson(k: int, n: int) -> Optional[list[float]]:
    if n == 0:
        return None
    p, z = k / n, 1.96
    mid = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [float(mid - half), float(mid + half)]


def _boot_ratio(num: np.ndarray, den: np.ndarray, g: np.ndarray, n_boot: int, rng) -> Optional[list[float]]:
    """95% interval of sum(num) / sum(den) with whole groups (dates) resampled."""
    if n_boot <= 0 or not len(g) or den.sum() == 0:
        return None
    n_g = int(g.max()) + 1
    num_g, den_g = np.bincount(g, num, n_g), np.bincount(g, den, n_g)
    pick = rng.integers(0, n_g, (n_boot, n_g))
    with np.errstate(invalid="ignore", divide="ignore"):
        v = num_g[pick].sum(1) / den_g[pick].sum(1)
    v = v[np.isfinite(v)]
    return [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))] if len(v) else None


def scorecard(actions: Iterable[str], r_pct: Iterable[float], band: Band,
              dates: Optional[Iterable] = None, gray: str = "soft",
              n_boot: int = 2000, n_shuffle: int = 5000, seed: int = 0) -> dict:
    """Trade quality and abstention quality next to soft accuracy, on the same rows.

    Soft accuracy alone cannot say whether an arm lost to always-HOLD because
    its direction was wrong or because it traded the wrong weeks. This reports
    both: trade precision and signed return (direction), and the arm's own
    calls dealt at random across its own rows (timing). `r_pct` is the realized
    move in %, gross. Intervals resample whole dates when `dates` is given and
    rows otherwise. gray: soft | strict.
    """
    r = np.asarray(list(r_pct), dtype=float)
    idx = np.array([ACTIONS.index((x or "hold").lower()) for x in actions])
    g = np.arange(len(r)) if dates is None else np.unique(np.asarray(list(dates), dtype=str), return_inverse=True)[1]
    keep = np.isfinite(r)
    r, idx, g = r[keep], idx[keep], np.unique(g[keep], return_inverse=True)[1]
    n, cols, rng = len(r), np.arange(len(r)), np.random.default_rng(seed)
    b, c = band.hold_band_pct, band.critical_pct
    z = np.array([zone_of(x, b, c) for x in r], dtype=object)
    ok3 = np.array([[bool(correct(act, zz, gray)) for zz in z] for act in ACTIONS], dtype=float)  # action x row
    ok, one = ok3[idx, cols], np.ones(n)
    s = score([ACTIONS[i] for i in idx], z, gray, n_boot=0)
    trade, inside = idx != 1, np.abs(r) < c
    signed = np.where(idx == 0, r, -r)
    nt, nh = int(trade.sum()), int((~trade).sum())
    k_dir, k_band = int((signed[trade] > 0).sum()), int(ok[trade].sum())
    caught = s["confusion"]["buy"]["UP"] + s["confusion"]["sell"]["DOWN"]
    diff = _boot_ratio(100 * (ok - ok3[1]), one, g, n_boot, rng)
    card = {
        "n": n, "mix": s["mix"], "coverage": float(trade.mean()) if n else None,
        "accuracy": float(ok.mean()) if n else None, "accuracy_ci95": _boot_ratio(ok, one, g, n_boot, rng),
        "baselines": {"always_hold": float(ok3[1].mean()), "always_buy": float(ok3[0].mean()),
                      "always_sell": float(ok3[2].mean()),
                      # knows every sign and always trades: still wrong whenever the move stays inside the band
                      "perfect_sign": float(ok3[np.where(r > 0, 0, 2), cols].mean())} if n else {},
        "vs_always_hold": {"diff_pts": float(100 * (ok.mean() - ok3[1].mean())) if n else None, "ci95": diff},
        "trades": {"n": nt, "direction_right": k_dir, "direction_right_ci95": _wilson(k_dir, nt),
                   "reached_band": k_band, "reached_band_ci95": _wilson(k_band, nt),
                   "mean_signed_return_pct": float(signed[trade].mean()) if nt else None,
                   "mean_signed_return_ci95": _boot_ratio(np.where(trade, signed, 0.0), trade.astype(float), g, n_boot, rng)},
        "holds": {"n": nh, "inside_critical": int((~trade & inside).sum()),
                  "inside_critical_ci95": _wilson(int((~trade & inside).sum()), nh),
                  "all_weeks_inside_critical_share": float(inside.mean()) if n else None},
        "big_moves": {"n": int((~inside).sum()), "caught": caught,
                      "missed_while_holding": s["missed_big_moves"], "wrong_way": s["wrong_way"]},
        "macro_f1": s["macro_f1"], "shuffled": None,
    }
    if nt and n_shuffle > 0:
        big3 = np.array([z == "UP", np.zeros(n, dtype=bool), z == "DOWN"])
        acc_s, caught_s = np.empty(n_shuffle), np.empty(n_shuffle)
        for i in range(n_shuffle):                     # the arm's own calls, dealt at random across its own rows
            p = rng.permutation(idx)
            acc_s[i], caught_s[i] = ok3[p, cols].mean(), big3[p, cols].sum()
        card["shuffled"] = {"n_shuffle": n_shuffle, "accuracy": float(acc_s.mean()),
                            "p_accuracy": float((1 + (acc_s >= ok.mean() - 1e-12).sum()) / (1 + n_shuffle)),
                            "caught_expected": float(caught_s.mean()),
                            "p_caught": float((1 + (caught_s >= caught).sum()) / (1 + n_shuffle))}
    return card


def scorecard_md(cards: dict[str, dict]) -> list[str]:
    """One markdown table, one row per arm. Shares need 5 trades before a percentage is shown."""
    def share(k: int, n: int, ci: Optional[list[float]]) -> str:
        return f"{k} of {n}" + (f" ({100 * k / n:.0f}%, [{100 * ci[0]:.0f}, {100 * ci[1]:.0f}])" if n >= 5 else "")

    def rng_(ci: Optional[list[float]], scale: float = 1.0, fmt: str = "+.1f") -> str:
        return "" if ci is None else f" [{scale * ci[0]:{fmt}}, {scale * ci[1]:{fmt}}]"

    out = ["| Arm | n | BUY / SELL / HOLD | soft accuracy [95% CI] | always-HOLD | always-BUY | always-SELL | "
           "knows every sign, always trades | minus always-HOLD, pts [95% CI] | direction right on trades [95% CI] | "
           "reached the band | mean signed return % [95% CI] | HOLDs that stayed inside the critical level | "
           "all weeks inside it | big moves | caught | missed while holding | wrong-way trades | "
           "caught if the same calls were shuffled (p) |",
           "|---|---:|---|---|---:|---:|---:|---:|---|---|---|---|---|---:|---:|---:|---:|---:|---|"]
    for name, c in cards.items():
        t, h, bm, bl, sh, m = c["trades"], c["holds"], c["big_moves"], c["baselines"], c["shuffled"], c["mix"]
        out.append(
            f"| {name} | {c['n']} | {m['buy']} / {m['sell']} / {m['hold']} | "
            f"{100 * c['accuracy']:.1f}%{rng_(c['accuracy_ci95'], 100, '.0f')} | "
            f"{100 * bl['always_hold']:.1f}% | {100 * bl['always_buy']:.1f}% | {100 * bl['always_sell']:.1f}% | "
            f"{100 * bl['perfect_sign']:.1f}% | {c['vs_always_hold']['diff_pts']:+.1f}{rng_(c['vs_always_hold']['ci95'])} | "
            f"{share(t['direction_right'], t['n'], t['direction_right_ci95'])} | "
            f"{share(t['reached_band'], t['n'], t['reached_band_ci95'])} | "
            + (f"{t['mean_signed_return_pct']:+.2f}{rng_(t['mean_signed_return_ci95'], 1, '+.2f')}" if t["n"] >= 5 else "n/a")
            + f" | {share(h['inside_critical'], h['n'], h['inside_critical_ci95'])} | "
            f"{100 * h['all_weeks_inside_critical_share']:.0f}% | {bm['n']} | {bm['caught']} | "
            f"{bm['missed_while_holding']} | {bm['wrong_way']} | "
            + (f"{sh['caught_expected']:.1f} (p = {sh['p_caught']:.2f})" if sh else "n/a") + " |")
    return out
