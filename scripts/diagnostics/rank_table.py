"""Out-of-sample ranker scores for argos.learn.ranker (zero tokens).

For each year 2016-2026 the E5 LightGBM (docs/plan/edge_hunt.md) is trained only on the 244-stock panel's
earlier years (with the E5 gap) and scores that year's weeks for both the training-universe stocks and the
184 mid-caps it never trained on. Rows whose forward return is not known yet are scored too, so the newest
week can be booked.

    python scripts/diagnostics/rank_table.py   -> data/cache/signal_panel/rank_oos.pkl  {"1m": DataFrame}
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from edge_hunt import GAP_DAYS  # noqa: E402
from edge_replicate import MAIN, MID, load  # noqa: E402
from signal_ml import FEATS  # noqa: E402

H = "1m"


def main() -> None:
    import lightgbm as lgb
    main_p, mid_p = load(MAIN), load(MID)
    main_p["universe"], mid_p["universe"] = "main", "mid"
    allp = pd.concat([main_p, mid_p], ignore_index=True)
    main_p["y"] = main_p.groupby("date")[f"fwdx_{H}"].rank(pct=True)
    out = []
    for yr in range(2016, 2027):
        cut = pd.Timestamp(f"{yr}-01-01") - pd.Timedelta(days=GAP_DAYS[H])
        tr = (main_p.date < cut) & main_p.y.notna()
        te = (allp.date >= f"{yr}-01-01") & (allp.date <= f"{yr}-12-31")
        m = lgb.LGBMRegressor(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=300, subsample=0.7,
                              subsample_freq=1, colsample_bytree=0.7, reg_lambda=5.0, verbose=-1, n_jobs=3,
                              random_state=0).fit(main_p.loc[tr, FEATS], main_p.loc[tr, "y"])
        q = allp.loc[te, ["ticker", "date", "universe", f"fwd_{H}", f"fwdx_{H}"]].copy()
        q["score"] = m.predict(allp.loc[te, FEATS])
        q["model_trained_before"] = cut.strftime("%Y-%m-%d")
        out.append(q)
        print(f"{yr}: trained on {int(tr.sum()):,} rows, scored {int(te.sum()):,}", flush=True)
    T = pd.concat(out, ignore_index=True).rename(columns={f"fwd_{H}": "r", f"fwdx_{H}": "rx"})
    with open(MAIN / "rank_oos.pkl", "wb") as f:
        pickle.dump({H: T}, f)
    print("rank_oos.pkl", T.shape, T.date.min().date(), "..", T.date.max().date())


if __name__ == "__main__":
    main()
