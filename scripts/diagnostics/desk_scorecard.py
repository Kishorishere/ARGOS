"""Decision scorecard for the journalled arms, and the move-size gate (zero tokens).

Re-reads the journals (legacy desk, Brain v2, Kronos-tier rule) and reports what
soft accuracy alone hides: trade precision, big-move capture, placement against
the same calls shuffled, the PM's own zone probabilities and the forecast node's band against outcomes, and
how the move-size gate of Part L addendum G splits calm from volatile weeks.

Inputs: reports/signal_census/debate_evidence_rows.csv (debate_evidence_audit.py),
logs/kronos_rule/, logs/decisions/*_brain_v2/, data/cache/signal_panel/{prices,ml_oos}.pkl.
Output: reports/signal_census/desk_scorecard.{md,json}
"""
from __future__ import annotations

import glob
import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest, fisher_exact, norm
from sklearn.metrics import roc_auc_score

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from argos.eval.desk_metric import Band, score, scorecard, scorecard_md, zone_of  # noqa: E402
from argos.learn import move_size as ms  # noqa: E402
from signal_census import OUT, PANEL, load  # noqa: E402

B, C, Q = 2.0, 5.0, 0.55                     # 1w band, critical level, assumed direction accuracy of the gate
MEGA = ["MSFT", "GOOGL", "AAPL", "META", "COST", "AVGO", "NFLX"]
VOL4 = ["SMCI", "RKLB", "CRWD", "AMZN"]


def wilson(k: int, n: int) -> list[float]:
    if n == 0:
        return [float("nan")] * 2
    p, z = k / n, 1.96
    mid, half = (p + z * z / (2 * n)) / (1 + z * z / n), z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [mid - half, mid + half]


def ns(x: pd.DataFrame) -> pd.DataFrame:
    return x.assign(date=pd.to_datetime(x["date"]).astype("datetime64[ns]")).sort_values("date")


def fwd5(px: dict, t: str, d: str, n: int = 5) -> float:
    c = px[t]["Adj Close"]
    pos = c.index.searchsorted(pd.Timestamp(d), side="right") - 1
    return float((c.iloc[pos + n] / c.iloc[pos] - 1) * 100) if pos + n < len(c) else float("nan")


def arms(px: dict) -> dict[str, pd.DataFrame]:
    d = pd.read_csv(OUT / "debate_evidence_rows.csv").dropna(subset=["fwd5"])
    k = [{"ticker": j["ticker"], "date": j["date"], "action": j["action"], "fwd5": fwd5(px, j["ticker"], j["date"])}
         for j in (json.loads(Path(p).read_text(encoding="utf-8")) for p in glob.glob(str(REPO / "logs" / "kronos_rule" / "*" / "*.json")))]
    return {"Legacy desk (SMCI, RKLB, CRWD, AMZN)": d[d.arm == "L"], "Brain v2 (CRWD, AMZN)": d[d.arm == "B2"],
            "Kronos-tier rule (7 megacaps)": pd.DataFrame(k).dropna(subset=["fwd5"])}


def shuffled(a: np.ndarray, z: np.ndarray, n: int = 5000) -> dict:
    """The arm's own calls dealt at random across its own weeks."""
    rng, real = np.random.default_rng(0), score(a, z, "soft", n_boot=0)
    cap = lambda s: s["confusion"]["buy"]["UP"] + s["confusion"]["sell"]["DOWN"]
    sim = [score(rng.permutation(a), z, "soft", n_boot=0) for _ in range(n)]
    f1, acc, cp = np.array([x["macro_f1"] for x in sim]), np.array([x["accuracy"] for x in sim]), np.array([cap(x) for x in sim])
    return {"caught": cap(real), "caught_shuffled": float(cp.mean()), "p_caught": float((cp >= cap(real)).mean()), "f1_shuffled": float(f1.mean()),
            "p_f1": float((f1 >= real["macro_f1"]).mean()), "acc_shuffled": float(acc.mean()), "p_acc": float((acc >= real["accuracy"]).mean())}


def main() -> None:
    px = pickle.load(open(PANEL / "prices.pkl", "rb"))                # local caches written by signal_panel_build.py / signal_ml.py
    oos = pickle.load(open(PANEL / "ml_oos.pkl", "rb"))
    ml = oos["1w"]
    res, L = {}, ["# Decision scorecard and move-size gate (zero tokens)", "",
                  "1-week horizon, soft scoring (band 2%, critical 5%), gross returns. Journals: weekly 2026-06-01 to 2026-11-23. All journal rows are preliminary (few trades).", "",
                  "## 1. The journalled arms", ""]
    A, shuf, cards = arms(px), {}, {}
    for name, g in A.items():
        a, r = g.action.str.lower().to_numpy(), g.fwd5.to_numpy()
        z = np.array([zone_of(x, B, C) for x in r], dtype=object)
        s = score(a, z, "soft", n_boot=0)
        tr, sg = a != "hold", np.where(a == "buy", 1, -1)
        k, n = int((np.sign(r[tr]) == sg[tr]).sum()), int(tr.sum())
        band = int(np.where(a == "buy", r >= B, r <= -B)[tr].sum())
        w = wilson(k, n)
        big = s["zone_counts"]["UP"] + s["zone_counts"]["DOWN"]
        caught = s["confusion"]["buy"]["UP"] + s["confusion"]["sell"]["DOWN"]
        res[name] = {"n": len(g), "mix": s["mix"], "soft": s["accuracy"], "hold": float((np.abs(r) < C).mean()), "buy": float((r >= B).mean()), "sell": float((r <= -B).mean()),
                     "dir_right": [k, n], "dir_ci": w, "band_right": band, "mean_signed": float((sg[tr] * r[tr]).mean()) if n else None, "big": big, "caught": caught,
                     "missed": s["missed_big_moves"], "wrong_way": s["wrong_way"], "macro_f1": s["macro_f1"], "hold_macro_f1": score(["hold"] * len(z), z, "soft", n_boot=0)["macro_f1"]}
        cd = cards[name] = scorecard(a, r, Band("1w", 5, B, C, 3.0), dates=g.date)
        # the library scorecard must agree with the numbers computed by hand above
        assert abs(cd["accuracy"] - s["accuracy"]) < 1e-9 and cd["trades"]["direction_right"] == k and cd["trades"]["reached_band"] == band
        assert cd["big_moves"] == {"n": big, "caught": caught, "missed_while_holding": s["missed_big_moves"], "wrong_way": s["wrong_way"]}
        res[name]["scorecard"] = cd
        if n >= 5:
            shuf[name] = shuffled(a, z)
            res[name]["shuffled"] = shuf[name]
    L += scorecard_md(cards)
    L += ["", "Placement against chance: the arm's own calls dealt at random across its own weeks, 5,000 times.", "",
          "| Arm | big moves caught | same calls shuffled (p) | macro-F1 | shuffled (p) | always-HOLD macro-F1 | soft accuracy | shuffled (p) |", "|---|---:|---|---:|---|---:|---:|---|"]
    for name, sh in shuf.items():
        v = res[name]
        L.append(f"| {name} | {sh['caught']} | {sh['caught_shuffled']:.1f} (p = {sh['p_caught']:.2f}) | {v['macro_f1']:.3f} | {sh['f1_shuffled']:.3f} (p = {sh['p_f1']:.2f}) | {v['hold_macro_f1']:.3f} | "
                 f"{100 * v['soft']:.1f}% | {100 * sh['acc_shuffled']:.1f}% (p = {sh['p_acc']:.2f}) |")

    # 2. where the desk traded, against the move-size probability
    L += ["", "## 2. Did the desk trade the weeks that moved?", "",
          "| Arm | weeks | n | stayed inside +/-5% | mean abs move % | mean model P(move beyond 5%) |", "|---|---|---:|---:|---:|---:|"]
    mlk, pool = ns(ml[["ticker", "date", "p_up", "p_dn", "p_big"]]), []
    for name, g in A.items():
        m = pd.merge_asof(ns(g[["ticker", "date", "action", "fwd5"]]), mlk, on="date", by="ticker", direction="backward", tolerance=pd.Timedelta(days=6))
        tr = (m.action.str.lower() != "hold").to_numpy()
        for lab, k in (("trade weeks", tr), ("HOLD weeks", ~tr)):
            if k.sum():
                L.append(f"| {name} | {lab} | {int(k.sum())} | {100 * (m.fwd5.abs()[k] < C).mean():.0f}% | {m.fwd5.abs()[k].mean():.2f} | {m.p_big[k].mean():.2f} |")
        r, a = m.fwd5.to_numpy(), np.where(m.action.str.lower() == "buy", 1, np.where(m.action.str.lower() == "sell", -1, 0))
        gate = (Q * (m.p_up + m.p_dn) > 1 - m.p_big).to_numpy()
        # the desk's own look-up (argos/learn/move_size.py) must give the same forecast and gate for every journalled decision
        for t_, d_, g_, pb_ in zip(m.ticker, m.date, gate, m.p_big):
            f_ = ms.forecast(t_, d_.strftime("%Y-%m-%d"))
            assert (f_ is None and pd.isna(pb_)) or (f_ is not None and f_["gate_open"] == g_ and abs(f_["p_big"] - pb_) < 1e-12), (t_, d_)
        soft = lambda x: np.where(x > 0, r >= B, np.where(x < 0, r <= -B, np.abs(r) < C)).mean()
        res[name].update({"gate_open": float(gate.mean()), "trades_in_gate_only": float(soft(np.where(gate, a, 0))), "trades_left": int((gate & (a != 0)).sum()),
                          "p_big_auc": float(roc_auc_score((np.abs(r) >= C).astype(int), m.p_big)),
                          "fisher_p": float(fisher_exact([[int((np.abs(r[tr]) < C).sum()), int((np.abs(r[tr]) >= C).sum())], [int((np.abs(r[~tr]) < C).sum()), int((np.abs(r[~tr]) >= C).sum())]])[1]) if tr.sum() >= 5 else None})
        # the zero-token rule on the same rows, paired with the arm as journalled
        ra = np.where(gate, np.where((m.p_up > m.p_dn).to_numpy(), 1, -1), 0)
        okf = lambda x: np.where(x > 0, r >= B, np.where(x < 0, r <= -B, np.abs(r) < C))
        ok_r, ok_a, dts, rng = okf(ra), okf(a), m.date.to_numpy(), np.random.default_rng(0)
        assert abs(ok_a.mean() - res[name]["soft"]) < 1e-9, "soft scoring here disagrees with argos.eval.desk_metric.score"
        ud = np.unique(dts)
        rows_of = {d: np.flatnonzero(dts == d) for d in ud}
        bs = []
        for _ in range(2000):                                        # whole dates resampled
            ii = np.concatenate([rows_of[d] for d in rng.choice(ud, len(ud))])
            bs.append(ok_r[ii].mean() - ok_a[ii].mean())
        b_, c_, rt = int((ok_r & ~ok_a).sum()), int((~ok_r & ok_a).sum()), ra != 0
        pool.append((ok_r, ok_a, dts))
        res[name]["rule"] = {"mix": [int((ra > 0).sum()), int((ra < 0).sum()), int((ra == 0).sum())], "soft": float(ok_r.mean()), "minus_arm": float(ok_r.mean() - ok_a.mean()),
                             "ci": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))], "mcnemar": [b_, c_, float(binomtest(min(b_, c_), b_ + c_, 0.5).pvalue) if b_ + c_ else 1.0],
                             "dir_right": [int((np.sign(r[rt]) == ra[rt]).sum()), int(rt.sum())]}
    L += ["", "| Arm | gate open on | model P(big) AUC on these rows | soft accuracy as journalled | journalled trades kept only inside the gate (trades left) | always-HOLD | trade weeks vs HOLD weeks inside +/-5%: Fisher p |", "|---|---:|---:|---:|---|---:|---:|"]
    for name in A:
        v = res[name]
        L.append(f"| {name} | {100 * v['gate_open']:.0f}% | {v['p_big_auc']:.2f} | {100 * v['soft']:.1f}% | {100 * v['trades_in_gate_only']:.1f}% ({v['trades_left']}) | {100 * v['hold']:.1f}% | " + (f"{v['fisher_p']:.2f}" if v["fisher_p"] is not None else "n/a") + " |")

    L += ["", "The zero-token rule (HOLD outside the gate; inside it the larger of the model's up and down probabilities) on the same rows. The 2026 predictions come from a model trained through 2025. "
          "The gate was designed after these journals existed, so this is an illustration, not a test.", "",
          "| Rows | n | rule BUY / SELL / HOLD | rule soft accuracy | the arm as journalled | always-HOLD | rule minus the arm, points [95% CI] | rule right and arm wrong / the reverse (exact McNemar p) | rule direction right on its trades |",
          "|---|---:|---|---:|---:|---:|---|---|---|"]
    for name in A:
        v, q = res[name], res[name]["rule"]
        L.append(f"| {name} | {v['n']} | {q['mix'][0]} / {q['mix'][1]} / {q['mix'][2]} | {100 * q['soft']:.1f}% | {100 * v['soft']:.1f}% | {100 * v['hold']:.1f}% | {100 * q['minus_arm']:+.1f} [{100 * q['ci'][0]:+.1f}, {100 * q['ci'][1]:+.1f}] | "
                 f"{q['mcnemar'][0]} / {q['mcnemar'][1]} (p = {q['mcnemar'][2]:.2f}) | {q['dir_right'][0]} of {q['dir_right'][1]} |")
    ok_r, ok_a, dts = (np.concatenate(x) for x in zip(*pool))      # all journalled decisions; the arms share dates, so dates are resampled together
    rng, ud = np.random.default_rng(0), np.unique(dts)
    rows_of = {d: np.flatnonzero(dts == d) for d in ud}
    bs = [(lambda ii: ok_r[ii].mean() - ok_a[ii].mean())(np.concatenate([rows_of[d] for d in rng.choice(ud, len(ud))])) for _ in range(2000)]
    b_, c_ = int((ok_r & ~ok_a).sum()), int((~ok_r & ok_a).sum())
    res["rule_vs_all_journalled"] = {"n": int(len(dts)), "rule": float(ok_r.mean()), "arms": float(ok_a.mean()), "ci": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))], "mcnemar": [b_, c_]}
    L.append(f"| all three arms' decisions | {len(dts)} | | {100 * ok_r.mean():.1f}% | {100 * ok_a.mean():.1f}% | | {100 * (ok_r.mean() - ok_a.mean()):+.1f} [{100 * np.percentile(bs, 2.5):+.1f}, {100 * np.percentile(bs, 97.5):+.1f}] | "
             f"{b_} / {c_} (not independent: two arms share CRWD and AMZN dates) | |")

    # 3. the PM's own zone probabilities
    rows = []
    for p in glob.glob(str(REPO / "logs" / "decisions" / "*_brain_v2" / "*" / "*.jsonl")):
        r = json.loads(Path(p).read_text(encoding="utf-8").splitlines()[-1])
        zp = (r.get("final_decision") or {}).get("zone_probs")
        if zp and all(zp.get(k) is not None for k in ("p_up", "p_flat", "p_down")):
            rows.append({"ticker": r["ticker"], "date": r["date"], **zp, "r": fwd5(px, r["ticker"], r["date"])})
    z = pd.merge_asof(ns(pd.DataFrame(rows).dropna(subset=["r"])), mlk.rename(columns={"p_up": "m_up", "p_dn": "m_dn", "p_big": "m_big"}), on="date", by="ticker",
                      direction="backward", tolerance=pd.Timedelta(days=6)).dropna(subset=["m_big"])
    brier = lambda p, y: float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))
    auc = lambda y, p: float(roc_auc_score(y, p)) if 0 < np.sum(y) < len(y) else float("nan")
    L += ["", "## 3. The PM's own zone probabilities against outcomes (Brain v2 journals)", "",
          "| Rows | n | moved beyond 5%: realised | PM's mean probability | model's mean probability | PM AUC | model AUC | PM Brier | model Brier | base-rate Brier | stayed inside 2%: realised | PM | model |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    res["pm_zone"] = {}
    for name, g in [("CRWD and AMZN", z)] + [(t, x) for t, x in z.groupby("ticker") if len(x) >= 15]:
        y = (g.r.abs() >= C).astype(int).to_numpy()
        pm = (g.p_up + g.p_down).to_numpy()
        res["pm_zone"][name] = {"n": len(g), "realised_big": float(y.mean()), "pm_big": float(pm.mean()), "model_big": float(g.m_big.mean()), "pm_auc": auc(y, pm), "model_auc": auc(y, g.m_big),
                                "pm_brier": brier(pm, y), "model_brier": brier(g.m_big, y), "base_brier": brier(np.full(len(g), y.mean()), y)}
        L.append(f"| {name} | {len(g)} | {100 * y.mean():.0f}% | {100 * pm.mean():.0f}% | {100 * g.m_big.mean():.0f}% | {auc(y, pm):.2f} | {auc(y, g.m_big):.2f} | {brier(pm, y):.3f} | {brier(g.m_big, y):.3f} | "
                 f"{brier(np.full(len(g), y.mean()), y):.3f} | {100 * (g.r.abs() < B).mean():.0f}% | {100 * g.p_flat.mean():.0f}% | {100 * (1 - g.m_up - g.m_dn).mean():.0f}% |")

    # 4. the gate on the long out-of-sample panel, model against a plain volatility rule
    P = load()
    # 3b. the size reading the pipeline already has: the forecast node's p10-p90 band, printed in the PM prompt
    fr, tk = [], []
    for arm, pat in (("legacy", "*_luna_head_kbase"), ("Brain v2", "*_brain_v2")):
        for p in glob.glob(str(REPO / "logs" / "decisions" / pat / "*" / "*.jsonl")):
            j = json.loads(Path(p).read_text(encoding="utf-8").splitlines()[-1])
            tk.append({"arm": arm, "ticker": j["ticker"], "date": j["date"], "action": ((j.get("final_decision") or {}).get("action") or "hold").lower(),
                       "tokens": ((j.get("token_usage") or {}).get("totals") or {}).get("total_tokens"), "r": fwd5(px, j["ticker"], j["date"])})
            for h, n in (("1w", 5), ("1m", 21)):
                f = ((j.get("multi_horizon_forecast") or {}).get("horizons") or {}).get(h)
                if f:
                    fr.append({"arm": arm, "ticker": j["ticker"], "date": j["date"], "h": h, "p_up": f["probability_up"], "exp": f["expected_return_pct"],
                               "p10": f["p10_return_pct"], "p90": f["p90_return_pct"], "r": fwd5(px, j["ticker"], j["date"], n)})
    fb = pd.DataFrame(fr).dropna(subset=["r"])
    fb.to_csv(OUT / "desk_forecast_band_rows.csv", index=False)
    L += ["", "## 3b. The size reading the pipeline already has: the forecast node's band", "",
          "`argos/nodes/forecast.py` sets p10 and p90 = expected return -/+ 1.2 x ATR% x sqrt(sessions), and the PM prompt prints them. A calibrated p10-p90 band holds 80% of outcomes. "
          "Implied probabilities read the band as the 10th and 90th percentiles of a normal distribution.", "",
          "| Horizon | Rows | n | outcome inside the band | implied chance of a move beyond the critical level | realised | band-width AUC for a big move | implied chance of staying inside the HOLD band | realised | p_up AUC for direction |",
          "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    res["forecast_band"] = {}
    for h, bb, cc in (("1w", B, C), ("1m", 4.0, 10.0)):
        x = fb[fb.h == h]
        for name, g in [("legacy journals, 4 tickers", x[x.arm == "legacy"]), ("Brain v2 journals", x[x.arm == "Brain v2"])] + [(f"legacy journals, {t}", w) for t, w in x[x.arm == "legacy"].groupby("ticker")]:
            r, mu, sd = g.r.to_numpy(), g.exp.to_numpy(), ((g.p90 - g.p10) / 2 / 1.2816).to_numpy()
            pbig = 1 - norm.cdf((cc - mu) / sd) + norm.cdf((-cc - mu) / sd)
            pin = norm.cdf((bb - mu) / sd) - norm.cdf((-bb - mu) / sd)
            y = (np.abs(r) >= cc).astype(int)
            v = {"n": len(g), "inside": float(((r >= g.p10) & (r <= g.p90)).mean()), "implied_big": float(pbig.mean()), "realised_big": float(y.mean()), "width_auc": auc(y, sd),
                 "implied_flat": float(pin.mean()), "realised_flat": float((np.abs(r) < bb).mean()), "p_up_auc": auc((r > 0).astype(int), g.p_up.to_numpy())}
            res["forecast_band"][f"{h}:{name}"] = v
            L.append(f"| {h} | {name} | {v['n']} | {100 * v['inside']:.0f}% | {100 * v['implied_big']:.0f}% | {100 * v['realised_big']:.0f}% | {v['width_auc']:.2f} | {100 * v['implied_flat']:.0f}% | {100 * v['realised_flat']:.0f}% | {v['p_up_auc']:.2f} |")
    L += ["", "The same band formula on the whole panel (centre zero, since the panel has no Kronos forecast):", "",
          "| Horizon | Rows | n | outcome inside +/-1.2 x ATR% x sqrt(sessions) | multiplier that would hold 80% | implied chance of a move beyond the critical level | realised | implied chance of staying inside the HOLD band | realised |",
          "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for h, n, col, bb, cc in (("1w", 5, "fwd_1w", B, C), ("1m", 21, "fwd_1m", 4.0, 10.0)):
        d = P.dropna(subset=[col, "atr_pct"])
        r, unit = d[col].to_numpy(), d.atr_pct.to_numpy() * np.sqrt(n)
        sd = 1.2 * unit / 1.2816
        for name, k in (("all 244 stocks, 2010-2026", np.ones(len(d), bool)), ("7 megacaps", d.ticker.isin(MEGA).to_numpy()), ("SMCI, RKLB, CRWD, AMZN", d.ticker.isin(VOL4).to_numpy())):
            v = {"n": int(k.sum()), "inside": float((np.abs(r[k]) <= 1.2 * unit[k]).mean()), "mult_80": float(np.percentile(np.abs(r[k]) / unit[k], 80)),
                 "implied_big": float((2 * (1 - norm.cdf(cc / sd[k]))).mean()), "realised_big": float((np.abs(r[k]) >= cc).mean()),
                 "implied_flat": float((2 * norm.cdf(bb / sd[k]) - 1).mean()), "realised_flat": float((np.abs(r[k]) < bb).mean())}
            res["forecast_band"][f"panel:{h}:{name}"] = v
            L.append(f"| {h} | {name} | {v['n']:,} | {100 * v['inside']:.1f}% | {v['mult_80']:.2f} | {100 * v['implied_big']:.0f}% | {100 * v['realised_big']:.0f}% | {100 * v['implied_flat']:.0f}% | {100 * v['realised_flat']:.0f}% |")
    m = ml.merge(P[["ticker", "date", "sigma5", "atr_pct", "bars_to_earn"]], on=["ticker", "date"], how="left").dropna(subset=["r", "sigma5", "atr_pct"])
    r, y = m.r.to_numpy(), (m.r.abs() >= C).astype(int).to_numpy()
    s5 = m.sigma5.to_numpy()
    gate_ml = (Q * (m.p_up + m.p_dn) > 1 - m.p_big).to_numpy()
    gate_vol = Q * 2 * (1 - norm.cdf(B / s5)) > 1 - 2 * (1 - norm.cdf(C / s5))          # normal approximation from the stock's own weekly sd
    L += ["", "## 4. The move-size gate, out of sample 2016-2026 (all 244 stocks unless stated)", "",
          f"AUC for a move beyond 5% next week: model {roc_auc_score(y, m.p_big):.3f}, ATR% alone {roc_auc_score(y, m.atr_pct):.3f}, the stock's 60-session sd of weekly returns alone {roc_auc_score(y, s5):.3f}. "
          f"The plain-volatility gate opens when that sd is above {s5[gate_vol].min():.1f}%. Earnings due within 5 sessions: {100 * y[(m.bars_to_earn <= 5).to_numpy()].mean():.0f}% big moves against {100 * y[~(m.bars_to_earn <= 5).to_numpy()].mean():.0f}% otherwise.", "",
          "| Gate | rows | gate open | HOLD right, gate closed | HOLD right, gate open | moved at least 2%, gate open | direction accuracy needed to beat HOLD inside |", "|---|---|---:|---:|---:|---:|---:|"]
    hold, moved = np.abs(r) < C, np.abs(r) >= B
    res["gate"] = {}
    for gname, g in (("model", gate_ml), ("plain volatility (no model)", gate_vol)):
        for rname, k in (("all 244", np.ones(len(m), bool)), ("7 megacaps", m.ticker.isin(MEGA).to_numpy()), ("SMCI, RKLB, CRWD, AMZN", m.ticker.isin(VOL4).to_numpy()), ("2022 only", (m.date.dt.year == 2022).to_numpy())):
            gi, go = g & k, ~g & k
            if not gi.sum():
                continue
            res["gate"][f"{gname}:{rname}"] = {"open": float(g[k].mean()), "hold_closed": float(hold[go].mean()), "hold_open": float(hold[gi].mean()), "moved_open": float(moved[gi].mean())}
            L.append(f"| {gname} | {rname} | {100 * g[k].mean():.1f}% | {100 * hold[go].mean():.1f}% | {100 * hold[gi].mean():.1f}% | {100 * moved[gi].mean():.1f}% | {100 * hold[gi].mean() / moved[gi].mean():.0f}% |")
    # 5. where the size skill comes from: knowing WHICH stocks move, or WHICH weeks of one stock
    L += ["", "## 5. Where the size skill comes from", "",
          "AUC for a move beyond the critical level, out of sample 2016-2026. Within one stock = mean of per-ticker AUCs (which weeks of this stock). Across stocks = mean of per-date AUCs (which stocks this week). "
          "The last predictor knows only how often the stock made big moves in the past (expanding, outcomes known at the as-of date), so it has no timing by construction.", "",
          "| Horizon | Predictor | pooled | within one stock through time | across stocks in one week |", "|---|---|---:|---:|---:|"]
    res["size_skill"] = {}
    for h, cc, col, lag in (("1w", C, "fwd_1w", 2), ("1m", 10.0, "fwd_1m", 5)):
        x = oos[h].dropna(subset=["r"]).merge(P[["ticker", "date", "atr_pct", "sigma5"]], on=["ticker", "date"], how="left")
        x["big"] = (x.r.abs() >= cc).astype(int)
        past = P[["ticker", "date", col]].dropna().sort_values(["ticker", "date"])
        past["past_rate"] = (past[col].abs() >= cc).astype(float).groupby(past.ticker).transform(lambda v: v.shift(lag).expanding(min_periods=26).mean())
        x = x.merge(past[["ticker", "date", "past_rate"]], on=["ticker", "date"], how="left")
        for lab, k in (("model", "p_big"), ("ATR%", "atr_pct"), ("60-session sd of weekly returns", "sigma5"), ("the stock's own past big-move rate (no timing)", "past_rate")):
            xk = x.dropna(subset=[k])
            wi = [auc(g.big.to_numpy(), g[k].to_numpy()) for _, g in xk.groupby("ticker") if len(g) >= 100]
            ac = [auc(g.big.to_numpy(), g[k].to_numpy()) for _, g in xk.groupby("date")]
            v = {"pooled": auc(xk.big.to_numpy(), xk[k].to_numpy()), "within": float(np.nanmean(wi)), "across": float(np.nanmean(ac))}
            res["size_skill"][f"{h}:{lab}"] = v
            L.append(f"| {h} | {lab} | {v['pooled']:.3f} | {v['within']:.3f} | {v['across']:.3f} |")
    # 6. the gate in the journal window, where the model had not seen the year
    w = ml.dropna(subset=["r"])
    w = w[(w.date >= "2026-06-01") & (w.date <= "2026-11-30")]
    gw, hw, bw = (Q * (w.p_up + w.p_dn) > 1 - w.p_big).to_numpy(), (w.r.abs() < C).to_numpy(), (w.r.abs() >= C).to_numpy()
    L += ["", "## 6. The gate in the journal window (2026-06-01 to 2026-11-30, model trained through 2025)", "",
          "| Rows | n | gate open | HOLD right, gate closed | HOLD right, gate open | model's mean P(move beyond 5%) | realised |", "|---|---:|---:|---:|---:|---:|---:|"]
    res["gate_window"] = {}
    pct = lambda a: f"{100 * a.mean():.0f}%" if len(a) else "n/a"
    for name, k in [("all 244 stocks", np.ones(len(w), bool)), ("SMCI, RKLB, CRWD, AMZN", w.ticker.isin(VOL4).to_numpy())] + [(t, (w.ticker == t).to_numpy()) for t in VOL4]:
        res["gate_window"][name] = {"n": int(k.sum()), "open": float(gw[k].mean()), "hold_closed": float(hw[k & ~gw].mean()) if (k & ~gw).any() else None,
                                    "hold_open": float(hw[k & gw].mean()) if (k & gw).any() else None, "p_big": float(w.p_big[k].mean()), "realised_big": float(bw[k].mean())}
        L.append(f"| {name} | {int(k.sum()):,} | {pct(gw[k])} | {pct(hw[k & ~gw])} | {pct(hw[k & gw])} | {100 * w.p_big[k].mean():.0f}% | {pct(bw[k])} |")
    gap = w.assign(big=bw).groupby("ticker").agg(p=("p_big", "mean"), y=("big", "mean"))
    gap = (gap.y - gap.p).sort_values(ascending=False)
    res["gate_window"]["per_ticker_gap"] = {"sd": float(gap.std()), "under_by_20": int((gap >= 0.20).sum()), "worst": {t: float(v) for t, v in gap.head(4).items()}}
    L += ["", f"Per ticker in this window, realised minus predicted big-move rate: mean {100 * gap.mean():+.1f} points, sd {100 * gap.std():.1f}. "
          f"{int((gap >= 0.20).sum())} of {len(gap)} tickers were under-predicted by 20 points or more: " + ", ".join(f"{t} ({100 * v:+.0f})" for t, v in gap[gap >= 0.20].items()) + "."]
    t6 = pd.merge_asof(ns(pd.DataFrame(tk).dropna(subset=["r"])), mlk, on="date", by="ticker", direction="backward", tolerance=pd.Timedelta(days=6))
    t6["gate"] = Q * (t6.p_up + t6.p_dn) > 1 - t6.p_big
    t6["ok"] = np.where(t6.action == "buy", t6.r >= B, np.where(t6.action == "sell", t6.r <= -B, t6.r.abs() < C))
    L += ["", "What the committee spent on weeks the gate would have closed (LLM tokens from the journals):", "",
          "| Arm | Ticker | decisions | gate open | trades (inside the gate) | tokens per decision | tokens on gate-closed weeks | desk scored correct on gate-closed weeks | always-HOLD on the same weeks |",
          "|---|---|---:|---:|---|---:|---|---:|---:|"]
    res["tokens"] = {}
    for key, g in [((a, t), g) for (a, t), g in t6.groupby(["arm", "ticker"])] + [((a, "all"), g) for a, g in t6.groupby("arm")]:
        c, tr = ~g.gate, g.action != "hold"
        res["tokens"][" ".join(key)] = {"n": len(g), "gate_open": int(g.gate.sum()), "trades": int(tr.sum()), "trades_in_gate": int((tr & g.gate).sum()), "tokens": float(g.tokens.sum()),
                                        "tokens_gate_closed": float(g.tokens[c].sum()), "desk_ok_closed": float(g.ok[c].mean()) if c.any() else None, "hold_ok_closed": float((g.r.abs() < C)[c].mean()) if c.any() else None}
        L.append(f"| {key[0]} | {key[1]} | {len(g)} | {int(g.gate.sum())} | {int(tr.sum())} ({int((tr & g.gate).sum())}) | {g.tokens.mean():,.0f} | {g.tokens[c].sum():,.0f} of {g.tokens.sum():,.0f} ({100 * g.tokens[c].sum() / g.tokens.sum():.0f}%) | "
                 f"{pct(g.ok[c].to_numpy())} | {pct((g.r.abs() < C)[c].to_numpy())} |")
    (OUT / "desk_scorecard.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (OUT / "desk_scorecard.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
