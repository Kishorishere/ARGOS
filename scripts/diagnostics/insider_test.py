"""I1: do insider buys and sells raise the ranker's accuracy? (docs/plan/edge_hunt.md, pre-registered)

    python scripts/diagnostics/insider_test.py   -> reports/edge_hunt/insider.md
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from book_review import book_dates  # noqa: E402
from edge_hunt import GAP_DAYS  # noqa: E402
from edge_replicate import MAIN, MID, load  # noqa: E402
from insider_build import FEATS as INS, OUT as INS_DIR  # noqa: E402
from sector_pairs import book, boot_diff  # noqa: E402
from signal_ml import FEATS  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
H = "1m"
END = "2026-03-31"   # SEC insider data sets are published through 2026Q1; later books would see no insiders


def scored(main_p: pd.DataFrame, allp: pd.DataFrame, feats: list[str]) -> pd.DataFrame:
    import lightgbm as lgb
    main_p = main_p.copy()
    main_p["y"] = main_p.groupby("date")[f"fwdx_{H}"].rank(pct=True)
    out = []
    for yr in range(2016, 2027):
        cut = pd.Timestamp(f"{yr}-01-01") - pd.Timedelta(days=GAP_DAYS[H])
        tr = (main_p.date < cut) & main_p.y.notna()
        te = (allp.date >= f"{yr}-01-01") & (allp.date <= f"{yr}-12-31")
        m = lgb.LGBMRegressor(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=300, subsample=0.7,
                              subsample_freq=1, colsample_bytree=0.7, reg_lambda=5.0, verbose=-1, n_jobs=3,
                              random_state=0).fit(main_p.loc[tr, feats], main_p.loc[tr, "y"])
        q = allp.loc[te, ["ticker", "date", "universe", f"fwd_{H}"]].copy()
        q["score"] = m.predict(allp.loc[te, feats])
        out.append(q)
    return pd.concat(out, ignore_index=True).rename(columns={f"fwd_{H}": "r"})


def monthly(t: pd.DataFrame, universe: str) -> pd.DataFrame:
    t = t[t.universe == universe].dropna(subset=["score", "r"])
    rows = []
    for d in book_dates(t, "2016-01-01", END, universe=universe):
        b = book(t[t.date == pd.Timestamp(d)], within_sector=False)
        rows.append({"date": d, "acc": float((b.outcome > 0).mean()),
                     "spread": float(b[b.side == 1].r.clip(-50, 50).mean() - b[b.side == -1].r.clip(-50, 50).mean() - 0.20)})
    return pd.DataFrame(rows)


def main() -> None:
    F = pickle.load(open(INS_DIR / "features.pkl", "rb"))  # local cache written by insider_build.py --features
    main_p, mid_p = load(MAIN), load(MID)
    main_p["universe"], mid_p["universe"] = "main", "mid"
    main_p, mid_p = (p.merge(F, on=["ticker", "date"], how="left") for p in (main_p, mid_p))
    allp = pd.concat([main_p, mid_p], ignore_index=True)
    base, ins = scored(main_p, allp, FEATS), scored(main_p, allp, FEATS + INS)
    L = ["# I1: insider trading as ranker inputs (pre-registered in docs/plan/edge_hunt.md)", "",
         "Monthly books 2016-01..2026-03 (SEC insider data ends 2026Q1), top/bottom 10%, 1-month horizon. Same model and settings; the only change is the five "
         "insider features. Accuracy = picks that beat (long) or trail (short) the universe average. Spread net of 0.20%, "
         "returns clipped at +/-50% (Yahoo data errors). Intervals: bootstrap over months.", "",
         "| universe | ranker | months | pick accuracy | net spread % / month |", "|---|---|---:|---:|---:|"]
    verdict = []
    for u in ("mid", "main"):
        a, b = monthly(base, u), monthly(ins, u)
        for name, df in (("current", a), ("+ insider", b)):
            L.append(f"| {u} | {name} | {len(df)} | {100 * df.acc.mean():.1f}% | {df.spread.mean():+.2f} |")
        ci = boot_diff(a.acc.to_numpy(), b.acc.to_numpy())
        verdict.append(f"- {u}: accuracy change {100 * (b.acc.mean() - a.acc.mean()):+.1f} pts [{100 * ci[0]:+.1f}, {100 * ci[1]:+.1f}]"
                       + (f" -> **{'PASS' if ci[0] > 0 else 'FAIL'}** (primary)" if u == "mid" else " (secondary)"))
    L += [""] + verdict + ["", "## Stand-alone: 2+ insiders bought in the last 30 days (no pass line)", "",
                           "| universe | stock-months | beat the universe average next month | mean excess % |", "|---|---:|---:|---:|"]
    for u, P in (("main", main_p), ("mid", mid_p)):
        P = P[P.date >= "2016-01-01"].copy()
        P["ex"] = P[f"fwd_{H}"].clip(-50, 50) - P.groupby("date")[f"fwd_{H}"].transform(lambda s: s.clip(-50, 50).mean())
        dates = set(pd.to_datetime(book_dates(P.assign(score=0.0, r=P[f"fwd_{H}"]), "2016-01-01", END, universe=u)))
        s = P[P.date.isin(dates) & (P.ins_buyers30 >= 2)].dropna(subset=["ex"])
        L.append(f"| {u} | {len(s)} | {100 * (s.ex > 0).mean():.1f}% | {s.ex.mean():+.2f} |" if len(s) else f"| {u} | 0 | - | - |")
    out = REPO / "reports" / "edge_hunt" / "insider.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
