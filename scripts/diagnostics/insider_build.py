"""I1 data: SEC insider transactions (Form 4 open-market buys / sells) for the ranked universe.

Downloads the SEC's quarterly "Insider Transactions Data Sets" one at a time into an isolated temp folder,
keeps only open-market purchases (P) and sales (S) by insiders of our 428 tickers, then deletes the zip.
Sends a generic client name as the SEC asks for, never the user's details.

    python scripts/diagnostics/insider_build.py --download   -> data/cache/insider/transactions.pkl
    python scripts/diagnostics/insider_build.py --features   -> data/cache/insider/features.pkl
    python scripts/diagnostics/insider_build.py --selfcheck
"""
from __future__ import annotations

import io
import pickle
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import requests

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "data" / "cache" / "insider"
URL = "https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/{q}_form345.zip"
UA = "Argos Research Desk research@argos.local"   # generic: the SEC asks for a contact, we never send the user's
QUARTERS = [f"{y}q{q}" for y in range(2009, 2027) for q in range(1, 5)]
FEATS = ["ins_buyers30", "ins_buyers90", "ins_sellers90", "ins_net_val90", "ins_officer_buy90"]


def universe() -> set[str]:
    t = pickle.load(open(REPO / "data" / "cache" / "signal_panel" / "rank_oos.pkl", "rb"))["1m"]  # local cache, this machine
    return set(t.ticker.unique())


def norm_symbol(s: pd.Series) -> pd.Series:
    return s.fillna("").astype(str).str.strip().str.upper().str.replace(".", "-", regex=False)


def parse(raw: bytes, tickers: set[str]) -> pd.DataFrame:
    """Open-market P/S rows of our tickers from one quarterly zip (read as data, nothing executed)."""
    z = zipfile.ZipFile(io.BytesIO(raw))
    rd = lambda n, cols: pd.read_csv(z.open(n), sep="\t", dtype=str, usecols=cols, quoting=3, on_bad_lines="skip")
    sub = rd("SUBMISSION.tsv", ["ACCESSION_NUMBER", "FILING_DATE", "DOCUMENT_TYPE", "ISSUERTRADINGSYMBOL"])
    sub["ticker"] = norm_symbol(sub.ISSUERTRADINGSYMBOL)
    sub = sub[sub.ticker.isin(tickers) & sub.DOCUMENT_TYPE.isin(["4", "4/A"])]
    tr = rd("NONDERIV_TRANS.tsv", ["ACCESSION_NUMBER", "TRANS_CODE", "TRANS_SHARES", "TRANS_PRICEPERSHARE", "TRANS_DATE"])
    tr = tr[tr.TRANS_CODE.isin(["P", "S"]) & tr.ACCESSION_NUMBER.isin(sub.ACCESSION_NUMBER)]
    own = rd("REPORTINGOWNER.tsv", ["ACCESSION_NUMBER", "RPTOWNERCIK", "RPTOWNER_RELATIONSHIP", "RPTOWNER_TITLE"])
    own = own[own.ACCESSION_NUMBER.isin(sub.ACCESSION_NUMBER)].drop_duplicates("ACCESSION_NUMBER")
    df = tr.merge(sub, on="ACCESSION_NUMBER").merge(own, on="ACCESSION_NUMBER", how="left")
    if df.empty:
        return pd.DataFrame()
    rel = (df.RPTOWNER_RELATIONSHIP.fillna("") + " " + df.RPTOWNER_TITLE.fillna("")).str.lower()
    out = pd.DataFrame({
        "ticker": df.ticker, "accession": df.ACCESSION_NUMBER, "owner": df.RPTOWNERCIK.fillna(""),
        "filed": pd.to_datetime(df.FILING_DATE, format="%d-%b-%Y", errors="coerce"),
        "code": df.TRANS_CODE,
        "value": pd.to_numeric(df.TRANS_SHARES, errors="coerce") * pd.to_numeric(df.TRANS_PRICEPERSHARE, errors="coerce"),
        "officer": rel.str.contains("officer|ceo|cfo|chief", regex=True),
    })
    return out.dropna(subset=["filed"])


def download() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "transactions.pkl"
    have = pickle.load(open(path, "rb")) if path.exists() else {}   # local cache written by this script
    tickers = universe()
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Encoding": "gzip, deflate"})
    for q in QUARTERS:
        if q in have:
            continue
        with tempfile.TemporaryDirectory() as tmp:            # the zip is untrusted data: kept apart, then deleted
            r = s.get(URL.format(q=q), timeout=120)
            if r.status_code == 404:
                print(f"{q}: not published", flush=True)
                continue
            r.raise_for_status()
            (Path(tmp) / f"{q}.zip").write_bytes(r.content)
            have[q] = parse((Path(tmp) / f"{q}.zip").read_bytes(), tickers)
        pickle.dump(have, open(path, "wb"))
        d = have[q]
        print(f"{q}: {len(d):,} rows, buys {int((d.code == 'P').sum()) if len(d) else 0}", flush=True)
        time.sleep(0.5)


def features_for(tx: pd.DataFrame, dates: pd.DatetimeIndex, dvol_log: pd.Series) -> pd.DataFrame:
    """Per as-of date: insider activity from filings strictly before that date (usable from the next session)."""
    tx = tx.sort_values("filed")
    f = tx.filed.to_numpy()
    rows = []
    for d in dates:
        hi = np.searchsorted(f, np.datetime64(d), side="left")    # filed before d
        def win(days):
            lo = np.searchsorted(f, np.datetime64(d - pd.Timedelta(days=days)), side="left")
            return tx.iloc[lo:hi]
        w30, w90 = win(30), win(90)
        b30, b90, s90 = w30[w30.code == "P"], w90[w90.code == "P"], w90[w90.code == "S"]
        net = float(b90.value.sum() - s90.value.sum())
        dv = float(np.exp(dvol_log.get(d, np.nan)))
        rows.append({"date": d, "ins_buyers30": b30.owner.nunique(), "ins_buyers90": b90.owner.nunique(),
                     "ins_sellers90": s90.owner.nunique(),
                     "ins_net_val90": np.sign(net) * np.log1p(abs(net) / dv) if np.isfinite(dv) and dv > 0 else np.nan,
                     "ins_officer_buy90": float(bool(b90.officer.any()))})
    return pd.DataFrame(rows)


def build_features() -> None:
    have = pickle.load(open(OUT / "transactions.pkl", "rb"))   # local cache written by --download
    tx = pd.concat([d for d in have.values() if len(d)], ignore_index=True)
    tx = tx.drop_duplicates(["accession", "owner", "code", "value", "filed"])
    out = []
    for name in ("signal_panel", "signal_panel_mid"):
        P = pickle.load(open(REPO / "data" / "cache" / name / "panel.pkl", "rb"))  # local cache written on this machine
        for t, g in P.groupby("ticker"):
            dv = g.set_index("date").dvol
            f = features_for(tx[tx.ticker == t], pd.DatetimeIndex(g.date), dv)
            f.insert(0, "ticker", t)
            out.append(f)
        print(name, "done", flush=True)
    F = pd.concat(out, ignore_index=True)
    pickle.dump(F, open(OUT / "features.pkl", "wb"))
    print("features", F.shape, "| stock-weeks with an insider buyer in 90d:", f"{(F.ins_buyers90 > 0).mean():.1%}")


def selfcheck() -> None:
    tx = pd.DataFrame({"owner": ["a", "b", "a", "c"], "code": ["P", "P", "S", "P"], "value": [100.0, 50.0, 30.0, 10.0],
                       "officer": [True, False, False, False],
                       "filed": pd.to_datetime(["2026-01-02", "2026-01-20", "2026-01-21", "2026-02-02"])})
    f = features_for(tx, pd.DatetimeIndex(["2026-02-02"]), pd.Series({pd.Timestamp("2026-02-02"): 0.0}))
    r = f.iloc[0]
    assert r.ins_buyers30 == 1 and r.ins_buyers90 == 2   # a is 31 days back; c filed ON the as-of date: not yet usable
    assert r.ins_sellers90 == 1 and r.ins_officer_buy90 == 1.0
    assert r.ins_net_val90 == np.log1p(120.0)            # (150 - 30) / exp(0)
    assert list(norm_symbol(pd.Series([" brk.b", "NVDA"]))) == ["BRK-B", "NVDA"]
    print("selfcheck ok")


if __name__ == "__main__":
    if "--selfcheck" in sys.argv:
        selfcheck()
    if "--download" in sys.argv:
        download()
    if "--features" in sys.argv:
        build_features()
