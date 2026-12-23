"""L1 Lazy Prices: how much did each 10-K / 10-Q's wording change from the same filing a year earlier?
(docs/plan/edge_hunt.md, pre-registered.)

Streams each filing's primary document from EDGAR, keeps only word counts in memory, and journals the similarity
to the matching prior-year filing. No filing text is stored. Sends a generic client name, never the user's details
(argos/data/edgar.py is not used because it sends .env's EDGAR_USER_AGENT).

    python scripts/diagnostics/lazy_prices.py --selfcheck
    python scripts/diagnostics/lazy_prices.py --download   # resumable -> data/cache/lazy_prices/similarity.jsonl
    python scripts/diagnostics/lazy_prices.py --test       # -> reports/edge_hunt/lazy_prices.md
"""
from __future__ import annotations

import html
import json
import math
import pickle
import re
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
import requests

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO / "scripts"))
OUT = REPO / "data" / "cache" / "lazy_prices" / "similarity.jsonl"
UA = "Argos Research Desk research@argos.local"
FORMS = ("10-K", "10-Q")
START = "2008-01-01"          # a year before 2009 so 2009 filings have a prior
LAG_DAYS = (300, 430)


def clean_words(doc: str) -> Counter:
    doc = re.sub(r"(?is)<(ix:header|script|style)\b.*?</\1>", " ", doc)
    doc = html.unescape(re.sub(r"(?s)<[^>]+>", " ", doc)).lower()
    return Counter(re.findall(r"[a-z]{2,}", doc))


def cosine(a: Counter, b: Counter) -> float:
    dot = sum(v * b.get(k, 0) for k, v in a.items())
    na, nb = math.sqrt(sum(v * v for v in a.values())), math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else float("nan")


def jaccard(a: Counter, b: Counter) -> float:
    sa, sb = set(a), set(b)
    return len(sa & sb) / len(sa | sb) if sa | sb else float("nan")


def prior_of(filings: list[dict], i: int) -> int | None:
    """Index of the same form filed 300-430 days before filing i (the latest such one), else None."""
    f, d = filings[i]["form"], pd.Timestamp(filings[i]["filed"])
    best = None
    for j in range(i):
        g = filings[j]
        lag = (d - pd.Timestamp(g["filed"])).days
        if g["form"] == f and LAG_DAYS[0] <= lag <= LAG_DAYS[1]:
            best = j
    return best


def session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Encoding": "gzip, deflate"})
    return s


def get(s: requests.Session, url: str) -> requests.Response:
    time.sleep(0.15)                                   # ~6 requests/s, under the SEC's 10/s
    for attempt in range(3):
        r = s.get(url, timeout=60)
        if r.status_code in (429, 503):
            time.sleep(10 * (attempt + 1))
            continue
        r.raise_for_status()
        return r
    r.raise_for_status()
    return r


def filings_of(s: requests.Session, cik: int) -> list[dict]:
    sub = get(s, f"https://data.sec.gov/submissions/CIK{cik:010d}.json").json()
    blocks = [sub["filings"]["recent"]]
    for f in sub["filings"].get("files", []):
        if f.get("filingTo", "9999") >= START:
            blocks.append(get(s, f"https://data.sec.gov/submissions/{f['name']}").json())
    out = []
    for b in blocks:
        for k in range(len(b["form"])):
            if b["form"][k] in FORMS and b["filingDate"][k] >= START and b["primaryDocument"][k]:
                out.append({"form": b["form"][k], "filed": b["filingDate"][k], "accepted": b["acceptanceDateTime"][k],
                            "accession": b["accessionNumber"][k], "doc": b["primaryDocument"][k]})
    return sorted({f["accession"]: f for f in out}.values(), key=lambda f: f["filed"])


def universe() -> list[tuple[str, str]]:
    t = pickle.load(open(REPO / "data" / "cache" / "signal_panel" / "rank_oos.pkl", "rb"))["1m"]  # local cache, this machine
    u = t.drop_duplicates("ticker").set_index("ticker").universe
    return [(x, "mid") for x in sorted(u[u == "mid"].index)] + [(x, "main") for x in sorted(u[u == "main"].index)]


def download() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if OUT.exists():
        done = {json.loads(l)["ticker"] for l in OUT.read_text(encoding="utf-8").splitlines() if '"ticker_done"' in l}
    s = session()
    cmap = {v["ticker"].upper().replace(".", "-"): int(v["cik_str"])
            for v in get(s, "https://www.sec.gov/files/company_tickers.json").json().values()}
    todo = [x for x in universe() if x[0] not in done]
    print(f"{len(todo)} tickers to go ({len(done)} done)", flush=True)
    for n, (tk, uni) in enumerate(todo):
        recs = []
        cik = cmap.get(tk)
        if cik is None:
            recs.append({"ticker": tk, "error": "no CIK in SEC ticker map (delisted or renamed)"})
        else:
            try:
                fl = filings_of(s, cik)
            except Exception as e:  # noqa: BLE001 — journalled, ticker retried on the next run
                print(f"{tk}: submissions failed {e}", flush=True)
                continue
            words: dict[int, Counter] = {}
            for i, f in enumerate(fl):
                for k in [k for k in words if k < i - 8]:   # keep memory bounded: a prior is at most ~5 filings back
                    del words[k]
                j = prior_of(fl, i)
                if j is None or f["filed"] < "2009-01-01":
                    continue
                rec = {"ticker": tk, "universe": uni, "cik": cik, **{k: f[k] for k in ("form", "filed", "accepted", "accession")},
                       "prior_accession": fl[j]["accession"]}
                try:
                    for k in (j, i):
                        if k not in words:
                            url = (f"https://www.sec.gov/Archives/edgar/data/{cik}/"
                                   f"{fl[k]['accession'].replace('-', '')}/{fl[k]['doc']}")
                            words[k] = clean_words(get(s, url).text)
                    rec.update(n_words=sum(words[i].values()), cos=cosine(words[i], words[j]),
                               jaccard=jaccard(words[i], words[j]))
                except Exception as e:  # noqa: BLE001 — journalled per filing
                    rec["error"] = f"{type(e).__name__}: {e}"[:200]
                recs.append(rec)
        recs.append({"ticker": tk, "ticker_done": True})
        with OUT.open("a", encoding="utf-8") as fh:
            fh.write("".join(json.dumps(r) + "\n" for r in recs))
        ok = sum(1 for r in recs if "cos" in r)
        print(f"{n + 1}/{len(todo)} {tk} ({uni}): {ok} filings scored", flush=True)


def load() -> pd.DataFrame:
    rows = [json.loads(l) for l in OUT.read_text(encoding="utf-8").splitlines()]
    d = pd.DataFrame([r for r in rows if "cos" in r and r.get("n_words", 0) > 1000])
    d["avail"] = pd.to_datetime(d.accepted.str[:10]) + pd.Timedelta(days=1)   # usable from the next day
    return d


def boot_mean(x: np.ndarray) -> tuple[float, float, float, float]:
    """Mean, 95% CI and one-sided p (share of draws <= 0): 5,000 draws, 6-month blocks (pre-registered)."""
    from edge_hunt import block_boot
    b = block_boot(x, np.mean, n=5000, block=6)
    return float(x.mean()), float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5)), float((b <= 0).mean())


def test() -> None:
    from book_review import book_dates
    from edge_replicate import MAIN, MID, load as load_panel
    sim = load()
    L = ["# L1 Lazy Prices (pre-registered in docs/plan/edge_hunt.md)", "",
         f"{len(sim):,} scored filings, {sim.ticker.nunique()} stocks. Long the top similarity quintile (unchanged "
         "text), short the bottom, equal weight, one month, 0.20% cost a month, returns clipped at +/-50%.", "",
         "| universe | months | mean net spread % | 95% CI | p | 2010-15 | 2016-20 | 2021-26 | verdict |",
         "|---|---:|---:|---|---:|---:|---:|---:|---|"]
    done = {json.loads(l)["ticker"] for l in OUT.read_text(encoding="utf-8").splitlines() if '"ticker_done"' in l}
    for uni, path in (("mid", MID), ("main", MAIN)):
        want = [t for t, u in universe() if u == uni]
        if sum(t in done for t in want) < 0.95 * len(want):
            L.append(f"| {uni} | download incomplete ({sum(t in done for t in want)}/{len(want)} stocks): not scored | | | | | | | |")
            continue
        P = load_panel(path)
        P = P[P.date >= "2010-01-01"]
        s = sim[sim.universe == uni].sort_values("avail")
        rows = []
        for d in book_dates(P.assign(score=0.0, r=P["fwd_1m"], universe=uni), "2010-01-01", "2026-12-31", universe=uni):
            d = pd.Timestamp(d)
            g = P[P.date == d][["ticker", "fwd_1m"]].dropna()
            last = s[(s.avail <= d) & (s.avail > d - pd.Timedelta(days=100))].groupby("ticker").cos.last()
            g = g.merge(last.rename("cos"), left_on="ticker", right_index=True)
            if len(g) < 25:
                continue
            q = g.cos.rank(pct=True)
            r = g.fwd_1m.clip(-50, 50)
            rows.append({"date": d, "spread": float(r[q > 0.8].mean() - r[q <= 0.2].mean() - 0.20)})
        x = pd.DataFrame(rows)
        mean, lo, hi, p = boot_mean(x.spread.to_numpy())
        era = [x[(x.date >= a) & (x.date <= b)].spread.mean() for a, b in
               (("2010", "2015-12-31"), ("2016", "2020-12-31"), ("2021", "2026-12-31"))]
        ok = lo > 0 and all(e > 0 for e in era)
        L.append(f"| {uni} | {len(x)} | {mean:+.2f} | [{lo:+.2f}, {hi:+.2f}] | {p:.3f} | "
                 + " | ".join(f"{e:+.2f}" for e in era) + f" | {'PASS' if ok else 'FAIL'}{' (primary)' if uni == 'mid' else ''} |")
    out = REPO / "reports" / "edge_hunt" / "lazy_prices.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


def selfcheck() -> None:
    a = clean_words("<html><ix:header><x>hidden tags</x></ix:header><p>Risk &amp; growth risk</p><script>var x</script></html>")
    assert a == Counter({"risk": 2, "growth": 1}), a
    assert abs(cosine(Counter(a=1, b=1), Counter(a=1, b=1)) - 1) < 1e-12 and cosine(Counter(a=1), Counter(b=1)) == 0
    assert jaccard(Counter(a=1, b=2), Counter(b=1, c=1)) == 1 / 3
    fl = [{"form": "10-Q", "filed": "2020-05-01"}, {"form": "10-K", "filed": "2020-02-20"},
          {"form": "10-Q", "filed": "2020-08-01"}, {"form": "10-Q", "filed": "2021-05-03"}]
    assert prior_of(fl, 3) == 0 and prior_of(fl, 2) is None   # same quarter a year earlier, never a 3-month-old 10-Q
    print("selfcheck ok")


if __name__ == "__main__":
    if "--selfcheck" in sys.argv:
        selfcheck()
    if "--download" in sys.argv:
        download()
    if "--test" in sys.argv:
        test()
