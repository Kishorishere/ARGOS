"""The zero-token rule against always-HOLD, close label and path label (zero tokens).

Rule: open the move-size gate when 0.55 x (p_up + p_dn) > 1 - p_big (walk-forward
probabilities from signal_ml.py); inside the gate trade the larger of p_up and
p_dn; otherwise HOLD. Close label = the desk's soft score on the close after the
horizon. Path label = a stop touched before the target is a failed trade
(1w stop 3% / target 5%, 1m stop 6% / target 10%).

Output: reports/signal_census/gate_path_check.{md,json}
"""
from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from argos.eval.desk_metric import bands, correct, correct_path, label, load_profile  # noqa: E402
from argos.learn import move_size as ms  # noqa: E402
from signal_census import OUT, PANEL, block_counts, load  # noqa: E402

DESK = ["MSFT", "GOOGL", "AAPL", "META", "COST", "AVGO", "NFLX", "SMCI", "RKLB", "CRWD", "AMZN"]
VOL4 = ["SMCI", "RKLB", "CRWD", "AMZN"]
PARTL = DESK + ["ABBV", "ABT", "ACN", "ADBE", "AMAT", "AMD", "AMGN", "AMT", "ANET", "AXP", "BA", "BAC", "BKNG"]
QS = (0.45, 0.50, 0.55, 0.60, 0.65, 0.70)         # 0.55 was fixed in Part L addendum G; the others are shown for robustness only
SUBSETS = {"all 244 stocks, 2016-2026": lambda m: np.ones(len(m), bool),
           "11 desk tickers, 2016-2026": lambda m: m.ticker.isin(DESK).to_numpy(),
           "11 desk tickers, 2024-2026": lambda m: (m.ticker.isin(DESK) & (m.date >= "2024-01-01")).to_numpy(),
           "SMCI, RKLB, CRWD, AMZN, 2016-2026": lambda m: m.ticker.isin(VOL4).to_numpy(),
           "24 Part L tickers, 2025-09 onward": lambda m: (m.ticker.isin(PARTL) & (m.date >= "2025-09-01")).to_numpy()}


def main() -> None:
    px = pickle.load(open(PANEL / "prices.pkl", "rb"))             # local caches written by signal_panel_build.py / signal_ml.py
    o = pickle.load(open(PANEL / "ml_oos.pkl", "rb"))
    bd = bands(load_profile("default_swing"))
    years, sens, parts, P = {}, {"1w": {}, "1m": {}}, {"1w": {}, "1m": {}}, load()
    res, L = {}, ["# The zero-token rule against always-HOLD, close label and path label", "",
                  "Out of sample 2016-2026 (each year predicted by a model trained on earlier years). Brackets: 95% CI, dates resampled in blocks. Gross, survivor universe.", ""]
    for h, step in (("1w", 1), ("1m", 4)):
        m = o[h].dropna(subset=["r"]).reset_index(drop=True)
        gate = (0.55 * (m.p_up + m.p_dn) > 1 - m.p_big).to_numpy()
        # the rule the desk runs (argos/learn/move_size.py) must be the rule measured here
        desk = np.array([ms.rule_action(p) for p in m[["p_up", "p_dn", "p_big"]].to_dict("records")])
        assert ((desk != "hold") == gate).all() and ((desk == "buy") == (gate & (m.p_up > m.p_dn).to_numpy())).all()
        gi = np.flatnonzero(gate)
        labs = [label(px[t], d, bd[h]) for t, d in zip(m.ticker.to_numpy()[gi], m.date.to_numpy()[gi])]
        ok = np.array([lb["zone"] is not None for lb in labs])
        gi, labs = gi[ok], [lb for lb, k in zip(labs, ok) if k]
        md = np.where(m.p_up.to_numpy()[gi] > m.p_dn.to_numpy()[gi], "buy", "sell")
        hold = np.array([correct("hold", lb["zone"], "soft") for lb in labs], float)
        sc = {name: {"close": np.array([correct(a, lb["zone"], "soft") for a, lb in zip(acts, labs)], float),
                     "path": np.array([correct_path(a, lb, "soft") for a, lb in zip(acts, labs)], float)}
              for name, acts in (("always BUY", ["buy"] * len(gi)), ("always SELL", ["sell"] * len(gi)), ("the model's own direction", md))}
        dc_all, u = pd.factorize(m["date"], sort=True)
        cnt = block_counts(len(u), step, B=400)

        def ci(rows: np.ndarray, v: np.ndarray, denom: np.ndarray) -> list[float]:
            """CI of sum(v over rows) / sum(denom) with whole dates resampled; denom = rows counted per date."""
            num = np.bincount(dc_all[rows], v, len(u))
            with np.errstate(divide="ignore", invalid="ignore"):
                b = (cnt @ num) / (cnt @ denom)
            return [float(np.nanpercentile(b, 2.5)), float(np.nanpercentile(b, 97.5))]

        n_gate = np.bincount(dc_all[gi], minlength=len(u)).astype(float)
        st = lambda k: float(np.mean([lb[k] for lb in labs]))
        L += [f"## {h}: stop {bd[h].stop_pct:g}%, target {bd[h].critical_pct:g}%", "",
              f"{len(gi):,} gated stock-weeks of {len(m):,}. On them HOLD is right {100 * hold.mean():.1f}% of the time. A long is stopped out before its target in {100 * st('long_stopped'):.0f}% "
              f"and reaches the target first in {100 * st('long_target_first'):.0f}%; a short in {100 * st('short_stopped'):.0f}% and {100 * st('short_target_first'):.0f}%.", "",
              "| Direction rule, gated weeks only | scored correct, close label | minus HOLD [95% CI] | scored correct, path label | minus HOLD [95% CI] |", "|---|---:|---|---:|---|"]
        res[h] = {"n_gated": int(len(gi)), "hold": float(hold.mean()), "long_stopped": st("long_stopped"), "short_stopped": st("short_stopped")}
        for name, v in sc.items():
            c1, c2 = ci(gi, v["close"] - hold, n_gate), ci(gi, v["path"] - hold, n_gate)
            res[h][name] = {"close": float(v["close"].mean()), "path": float(v["path"].mean()), "close_minus_hold": float((v["close"] - hold).mean()), "close_ci": c1,
                            "path_minus_hold": float((v["path"] - hold).mean()), "path_ci": c2}
            L.append(f"| {name} | {100 * v['close'].mean():.1f}% | {100 * (v['close'] - hold).mean():+.1f} [{100 * c1[0]:+.1f}, {100 * c1[1]:+.1f}] | {100 * v['path'].mean():.1f}% | "
                     f"{100 * (v['path'] - hold).mean():+.1f} [{100 * c2[0]:+.1f}, {100 * c2[1]:+.1f}] |")
        # the whole rule (HOLD outside the gate) against always-HOLD, by subset
        L += ["", "| Rule (HOLD outside the gate) minus always-HOLD, all weeks | n | trades | direction right on trades | mean signed return % | always-HOLD | close label, pts [95% CI] | path label, pts [95% CI] |", "|---|---:|---:|---:|---:|---:|---|---|"]
        r_g = np.array([lb["r_pct"] for lb in labs])
        sg = np.where(md == "buy", 1, -1)
        v = sc["the model's own direction"]
        hold_all = (m.r.abs() < bd[h].critical_pct).to_numpy()
        for name, sel in SUBSETS.items():
            k_all = sel(m)
            k = k_all[gi]
            n_sub = np.bincount(dc_all[k_all], minlength=len(u)).astype(float)
            dcl, dpa = (v["close"] - hold)[k], (v["path"] - hold)[k]
            c1, c2 = ci(gi[k], dcl, n_sub), ci(gi[k], dpa, n_sub)
            n = int(k_all.sum())
            res[h][name] = {"n": n, "trades": int(k.sum()), "dir_right": float((np.sign(r_g[k]) == sg[k]).mean()), "mean_signed": float((sg[k] * r_g[k]).mean()), "hold": float(hold_all[k_all].mean()),
                            "close_minus_hold": float(dcl.sum() / n), "close_ci": c1, "path_minus_hold": float(dpa.sum() / n), "path_ci": c2}
            L.append(f"| {name} | {n:,} | {int(k.sum()):,} ({100 * k.sum() / n:.0f}%) | {100 * (np.sign(r_g[k]) == sg[k]).mean():.1f}% | {(sg[k] * r_g[k]).mean():+.2f} | {100 * hold_all[k_all].mean():.1f}% | "
                     f"{100 * dcl.sum() / n:+.1f} [{100 * c1[0]:+.1f}, {100 * c1[1]:+.1f}] | {100 * dpa.sum() / n:+.1f} [{100 * c2[0]:+.1f}, {100 * c2[1]:+.1f}] |")
        L.append("")
        yr = m.date.dt.year.to_numpy()
        years[h] = {int(y): 100 * float((v["close"] - hold)[yr[gi] == y].sum() / (yr == y).sum()) for y in sorted(set(yr))}
        r, b, c = m.r.to_numpy(), bd[h].hold_band_pct, bd[h].critical_pct      # adjusted-close returns here; label() above uses the raw close
        n_all, up = np.bincount(dc_all, minlength=len(u)).astype(float), (m.p_up > m.p_dn).to_numpy()
        for q in QS:
            g = (q * (m.p_up + m.p_dn) > 1 - m.p_big).to_numpy()
            d = np.where(g, np.where(up, r >= b, r <= -b), np.abs(r) < c).astype(float) - (np.abs(r) < c)
            sens[h][q] = {"open": float(g.mean()), "minus_hold": float(d.mean()), "ci": ci(np.arange(len(m)), d, n_all)}
        # which part does the work: the model's gate against gates that need no model, each with three direction rules
        x = m.merge(P[["ticker", "date", "sigma5", "bars_to_earn", "r63"]], on=["ticker", "date"], how="left")
        sd = x.sigma5.to_numpy() * np.sqrt(bd[h].bars / 5)                       # the stock's 60-session sd of 5-day returns, scaled to the horizon
        g_sd = 0.55 * 2 * (1 - norm.cdf(b / sd)) > 1 - 2 * (1 - norm.cdf(c / sd))  # same break-even as the model gate, normal approximation
        earn = (x.bars_to_earn <= bd[h].bars).to_numpy()
        gates = {"the model's gate": (0.55 * (m.p_up + m.p_dn) > 1 - m.p_big).to_numpy(), "sd-only gate (no model)": g_sd,
                 "sd-only gate, or earnings inside the horizon": g_sd | earn, "earnings inside the horizon only": earn}
        dirs = {"always BUY": np.ones(len(m)), "against the 3-month move": -np.sign(x.r63.fillna(0).to_numpy()), "the model's own direction": np.where(up, 1, -1)}
        for gn, g in gates.items():
            parts[h][gn] = {"open": float(g.mean()), "hold_closed": float((np.abs(r) < c)[~g].mean()), "hold_open": float((np.abs(r) < c)[g].mean())}
            for dn, dv in dirs.items():
                act = np.where(g, dv, 0)
                d = np.where(act > 0, r >= b, np.where(act < 0, r <= -b, np.abs(r) < c)).astype(float) - (np.abs(r) < c)
                parts[h][gn][dn] = [float(d.mean())] + ci(np.arange(len(m)), d, n_all)
    L += ["## Rule minus always-HOLD by test year (close label, points, all 244 stocks)", "", "| Year | 1 week | 1 month |", "|---|---:|---:|"]
    L += [f"| {y} | {years['1w'][y]:+.1f} | " + (f"{years['1m'][y]:+.1f}" if y in years["1m"] else "n/a") + " |" for y in years["1w"]]
    L += ["", "## Sensitivity to the assumed direction accuracy in the gate (close label, all 244 stocks)", "",
          "The gate opens when q x (p_up + p_dn) > 1 - p_big. q = 0.55 was fixed in Part L addendum G before any outcome was read. The other rows are shown for robustness and were not used to choose q.", "",
          "| q | 1 week: gate open | rule minus HOLD, pts [95% CI] | 1 month: gate open | rule minus HOLD, pts [95% CI] |", "|---:|---:|---|---:|---|"]
    for q in QS:
        a, bb = sens["1w"][q], sens["1m"][q]
        L.append(f"| {q:.2f} | {100 * a['open']:.1f}% | {100 * a['minus_hold']:+.2f} [{100 * a['ci'][0]:+.2f}, {100 * a['ci'][1]:+.2f}] | {100 * bb['open']:.1f}% | {100 * bb['minus_hold']:+.2f} [{100 * bb['ci'][0]:+.2f}, {100 * bb['ci'][1]:+.2f}] |")
    for h in ("1w", "1m"):
        L += ["", f"## Which part does the work, {h}: four gates by three direction rules (close label, all 244 stocks)", "",
              "Rule minus always-HOLD over all weeks, points [95% CI]. HOLD outside the gate, the direction rule inside it.", "",
              "| Gate | gate open | HOLD right, gate closed | HOLD right, gate open | always BUY | against the 3-month move | the model's own direction |", "|---|---:|---:|---:|---|---|---|"]
        for gn, v in parts[h].items():
            cell = lambda k: f"{100 * v[k][0]:+.2f} [{100 * v[k][1]:+.2f}, {100 * v[k][2]:+.2f}]"
            L.append(f"| {gn} | {100 * v['open']:.1f}% | {100 * v['hold_closed']:.1f}% | {100 * v['hold_open']:.1f}% | {cell('always BUY')} | {cell('against the 3-month move')} | {cell(chr(116) + 'he model' + chr(39) + 's own direction')} |")
    for h in ("1w", "1m"):                                         # self-check: two code paths, one number
        assert abs(parts[h]["the model's gate"]["the model's own direction"][0] - sens[h][0.55]["minus_hold"]) < 1e-12
    res["by_year"], res["q_sensitivity"], res["gate_parts"] = years, sens, parts
    (OUT / "gate_path_check.md").write_text(chr(10).join(L) + chr(10), encoding="utf-8")
    (OUT / "gate_path_check.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    print(chr(10).join(L))


if __name__ == "__main__":
    main()
