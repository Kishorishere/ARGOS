"""R1: replicate the E5 cross-sectional ranker on mid-caps it has never seen (docs/plan/edge_hunt.md).

    python scripts/diagnostics/edge_replicate.py --build     # Yahoo prices + events -> data/cache/signal_panel_mid/
    python scripts/diagnostics/edge_replicate.py --test      # frozen-model test -> reports/edge_hunt/replication.{md,json}
"""
from __future__ import annotations

import json
import pickle
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
warnings.filterwarnings("ignore")
import signal_panel_build as spb  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
MID = REPO / "data" / "cache" / "signal_panel_mid"
MAIN = REPO / "data" / "cache" / "signal_panel"
OUT = REPO / "reports" / "edge_hunt"
CANDIDATES = """ACM AYI AFG AGCO ALLY ALV AMG AMKR AN AR ARW ASH ATR AVT AXTA BC BCO BJ BLD BRBR BRKR BWXT BYD CACI
CASY CBSH CC CG CHDN CHE CHH CHRD CIEN CLF CMC CNM CNX COHR COKE COLM CR CROX CSL CUBE CW DAR DCI DKS DT EHC EME
ENSG EQH ESAB EVR EWBC EXEL EXP FAF FBIN FCN FHN FIVE FIX FLR FLS FND FNF FTI GGG GLPI GME GNTX GPK H HALO HLI
HQY HRB IBKR INGR ITT JAZZ JEF JLL KBR KEX KNSL KNX LAD LAMR LEA LECO LII LNTH LPX LSCC MANH MASI MAT MEDP MIDD
MKSI MORN MSA MTDR MTN MTZ MUSA NBIX NLY NNN NOV NVT NXST NYT OC OGE OHI OLED OLLI ONTO ORI OSK OVV PAG PB PCTY
PEN PFGC PNFP POST PR PRI PSTG R RBC RGA RGEN RGLD RH RLI RNR RPM RRC RRX RS SAIA SAIC SCI SEIC SF SFM SIGI SKX
SNX SON SSD ST STAG STWD SWX TKR TOL TPX TREX TTC TXRH UFPI UNM USFD UTHR VOYA WAL WBS WCC WEX WFRD WH WING WMS
WSM WSO WTRG WTS WWD X XPO XRAY YETI ZION""".split()


def mid_universe() -> list[str]:
    main = set(pickle.load(open(MAIN / "prices.pkl", "rb")))  # local cache written on this machine
    return [t for t in dict.fromkeys(CANDIDATES) if t not in main]


def build() -> None:
    MID.mkdir(parents=True, exist_ok=True)
    spb.OUT = MID                      # the builder reads both globals at call time
    spb.universe = mid_universe
    spb.fetch_prices()
    spb.fetch_events()
    # both caches were just written by the builder above on this machine
    px = pickle.load(open(MID / "prices.pkl", "rb"))
    ev = pickle.load(open(MID / "events.pkl", "rb"))
    p = spb.build_panel(px, ev)
    print("mid panel", p.shape, p["date"].min().date(), p["date"].max().date(), p["ticker"].nunique(), "tickers")


def load(path: Path) -> pd.DataFrame:
    from argos.learn import base_rates
    P = pickle.load(open(path / "panel.pkl", "rb"))  # local cache written by signal_panel_build.py on this machine
    return base_rates.add_event_columns(P).sort_values(["date", "ticker"]).reset_index(drop=True)


def score_years(train: pd.DataFrame, test: pd.DataFrame, h: str) -> pd.DataFrame:
    import lightgbm as lgb
    from edge_hunt import GAP_DAYS
    from signal_ml import FEATS
    train = train.copy()
    train["y"] = train.groupby("date")[f"fwdx_{h}"].rank(pct=True)
    out = []
    for yr in range(2016, 2027):
        cut = pd.Timestamp(f"{yr}-01-01") - pd.Timedelta(days=GAP_DAYS[h])
        tr = (train.date < cut) & train.y.notna()
        te = (test.date >= f"{yr}-01-01") & (test.date <= f"{yr}-12-31")
        if te.sum() == 0:
            continue
        m = lgb.LGBMRegressor(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=300, subsample=0.7,
                              subsample_freq=1, colsample_bytree=0.7, reg_lambda=5.0, verbose=-1, n_jobs=3,
                              random_state=0).fit(train.loc[tr, FEATS], train.loc[tr, "y"])
        q = test.loc[te, ["date", "ticker", f"fwd_{h}", f"fwdx_{h}"]].copy()
        q["score"] = m.predict(test.loc[te, FEATS])
        out.append(q)
        print(f"  {h} {yr}: train {int(tr.sum()):,} test {int(te.sum()):,}", flush=True)
    return pd.concat(out)


def evaluate(Q: pd.DataFrame, P: pd.DataFrame, h: str) -> dict:
    from edge_hunt import ls_spread, periods, summarize
    Q = Q[Q.date.isin(periods(P, h).date.unique())]
    r = summarize(*ls_spread(Q, "score", h, high_long=True))
    ic = Q.groupby("date").apply(lambda g: g.score.corr(g[f"fwdx_{h}"], method="spearman")).dropna()
    r.update(rank_ic_mean=float(ic.mean()), rank_ic_t=float(ic.mean() / ic.std() * np.sqrt(len(ic))),
             stocks_per_period=float(Q.groupby("date").size().median()))
    return r


def test() -> None:
    main, mid = load(MAIN), load(MID)
    print("mid panel:", mid.ticker.nunique(), "tickers", mid.date.min().date(), "..", mid.date.max().date())
    res = {}
    for h in ("1m", "1w"):
        res[f"frozen_{h}"] = evaluate(score_years(main, mid, h), mid, h)
        res[f"midself_{h}"] = evaluate(score_years(mid, mid, h), mid, h)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "replication.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    L = ["# R1: E5 ranker on mid-caps it has never seen", "",
         f"Pre-registered in `docs/plan/edge_hunt.md` (R1). {mid.ticker.nunique()} mid-cap stocks, none in the training panel. "
         "Long top decile, short bottom decile; net of 0.20% per spread per period; moving-block bootstrap intervals. "
         "Only `frozen 1m` has a pass line.", "",
         "| arm | periods | stocks per period | mean net % per period [95% CI] | p | 2016-19 | 2020-23 | 2024-26 | rank IC (t) | verdict |",
         "|---|---:|---:|---|---:|---:|---:|---:|---|---|"]
    for k, v in res.items():
        e = v["eras"]
        verdict = ("PASS" if v["pass"] else "FAIL") if k == "frozen_1m" else "secondary"
        L.append(f"| {k.replace('_', ' ')} | {v['n_periods']} | {v['stocks_per_period']:.0f} | {v['mean']:+.3f} "
                 f"[{v['ci95'][0]:+.3f}, {v['ci95'][1]:+.3f}] | {v['p']:.3f} | "
                 + " | ".join(f"{e[x]:+.3f}" if e[x] is not None else "-" for x in ("2016-19", "2020-23", "2024-26"))
                 + f" | {v['rank_ic_mean']:+.3f} ({v['rank_ic_t']:+.1f}) | {verdict} |")
    md = "\n".join(L) + "\n"
    (OUT / "replication.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    if "--build" in sys.argv:
        build()
    if "--test" in sys.argv:
        test()
