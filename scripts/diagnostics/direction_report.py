"""One HTML page: every direction-edge test we ran, its result and source, plus every journal and report in the repo.

Numbers in TESTS are copied from the cited report files; the appendix renders those files verbatim.
Usage: python scripts/diagnostics/direction_report.py  ->  reports/direction_edge_report.html
"""
import html
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "direction_edge_report.html"

# (technique, what it predicts / data, n, result, verdict, source)
TESTS = [
    ("Multi-agent LLM desk (analysts, bull/bear debate, judge, risk, PM)", "next-week direction, 8 stocks, 2024 + 2026",
     "316 decisions, 36 trades", "75.0% of trades right [58.9-86.2] vs 72.2% always-up on the same weeks", "FAIL", "reports/edge_hunt/protocol_compare.md"),
    ("Same desk, models released after the test period", "next-week direction, 2026", "104 decisions, 2 trades",
     "1 of 2 right", "FAIL", "reports/edge_hunt/protocol_compare.md"),
    ("Fresh run of the TradingAgents setup", "daily direction, AAPL Q1 2024", "64 decisions",
     "next-day direction 40.0% vs 40.0% always-up", "FAIL", "reports/edge_hunt/ta_replication.md"),
    ("Rule-based trader PM (T0) / LLM trader PM (T1)", "1-week 5-zone score", "see source",
     "33% / 46%; the LLM PM tracked 'always sell'", "FAIL", "docs/FINAL_RESULTS.md"),
    ("Kronos-base foundation model", "NVDA weekly direction, 2025-26", "92 weeks",
     "46.7% [36.9-56.9] vs 54.3% always-up; called UP in 8% of weeks", "FAIL", "reports/edge_hunt/kronos_nvda.md"),
    ("Kronos as a cross-sectional ranker (small / base)", "1-month rank, 184 mid-caps, 2026", "792 + 195 of 2,024 forecasts",
     "free Colab time ran out; no result computed", "NOT COMPLETED", "docs/FINAL_RESULTS.md"),
    ("LLM reads the week's news on top of the move-size forecast", "1-week up/flat/down probabilities", "81 rows",
     "Brier +0.0002 [+0.0000, +0.0005]; soft accuracy +0.0 points", "FAIL", "reports/experiments/event_forecast.md"),
    ("E1 market timing: buy fear", "SPY, 1 month / 1 week", "142 / 570 periods",
     "+0.509% [-0.823, +1.838] / +0.081% [-0.500, +0.701]", "FAIL", "reports/edge_hunt/summary.md"),
    ("E2 short-term reversal, beta-adjusted", "1-week long-short", "570 weeks", "-0.194% [-0.539, +0.139]",
     "FAIL", "reports/edge_hunt/summary.md"),
    ("E3 post-earnings drift", "vs SPY, 1 month / 1 week", "6,527 events",
     "-0.603% / -0.226% per period; hit 51.3% / 51.5%", "FAIL", "reports/edge_hunt/summary.md"),
    ("E4 analyst-rating drift", "vs SPY, 1 month / 1 week", "9,586 events",
     "-0.211% / -0.169% per period; hit 49.7%", "FAIL", "reports/edge_hunt/summary.md"),
    ("E5 ML ranker, weekly", "1-week long-short", "570 weeks", "+0.123% [-0.223, +0.445]", "FAIL",
     "reports/edge_hunt/summary.md"),
    ("LLM news review of the ranker's picks (C1)", "drop weak picks", "396 picks, 404k tokens",
     "kept +1.36% vs dropped +2.14%, p = 0.731", "FAIL", "reports/experiments/book_review.md"),
    ("Within-sector ranking (S1)", "1-month picks vs own sector", "140 months", "-0.2 pts [-1.5, +1.1] accuracy",
     "FAIL", "reports/edge_hunt/sector_pairs.md"),
    ("SEC insider buying/selling features (I1)", "added to the ranker", "132 months", "-0.9 pts [-2.1, +0.2] accuracy",
     "FAIL", "reports/edge_hunt/insider.md"),
    ("Turn-of-month (T1)", "SPY daily excess return", "2009-2026", "+0.050%/day [-0.011, +0.113]; ~0 since 2021",
     "FAIL", "reports/edge_hunt/strategies.md"),
    ("Cross-asset trend following (TF1)", "monthly excess return", "2016-2026", "+0.090%/month [-0.082, +0.264], Sharpe 0.22",
     "FAIL", "reports/edge_hunt/strategies.md"),
    ("Signal stacking (M1)", "Sharpe vs best single stream", "119 months", "+0.34 [-0.16, +0.84]", "FAIL",
     "reports/edge_hunt/strategies.md"),
    ("Lazy Prices: 10-K/10-Q wording change (L1)", "1-month long-short", "11,676 filings, 216 months",
     "-0.36%/month net [-0.62, -0.11]", "FAIL", "reports/edge_hunt/lazy_prices.md"),
]
EXCEPTION = ("E5 ML ranker, monthly (cross-sectional: which stocks beat others, not market direction)",
             "+1.21%/month [+0.03, +2.44] on 142 months; replicated on 184 unseen stocks: +1.31%/month [+0.55, +2.10], "
             "p = 0.003; picks right 53.0% over 140 months",
             "reports/edge_hunt/summary.md, reports/edge_hunt/replication.md, reports/edge_hunt/sector_pairs.md")


def inline(s: str) -> str:
    s = html.escape(s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    return re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)


def md_to_html(text: str) -> str:
    """Minimal markdown: headings, tables, lists, paragraphs, code fences."""
    out, i, lines = [], 0, text.splitlines()
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            out.append("<pre>" + html.escape("\n".join(lines[i + 1:j])) + "</pre>"); i = j + 1; continue
        if ln.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                    rows.append(cells)
                i += 1
            body = "".join("<tr>" + "".join(f"<{'th' if k == 0 else 'td'}>{inline(c)}</{'th' if k == 0 else 'td'}>"
                                            for c in r) + "</tr>" for k, r in enumerate(rows))
            out.append(f'<div class="scroll"><table>{body}</table></div>'); continue
        m = re.match(r"(#{1,4})\s+(.*)", ln)
        if m:
            lvl = min(len(m.group(1)) + 2, 6)
            out.append(f"<h{lvl}>{inline(m.group(2))}</h{lvl}>")
        elif re.match(r"\s*[-*]\s+", ln):
            items = []
            while i < len(lines) and re.match(r"\s*[-*]\s+", lines[i]):
                items.append("<li>" + inline(re.sub(r"^\s*[-*]\s+", "", lines[i])) + "</li>"); i += 1
            out.append("<ul>" + "".join(items) + "</ul>"); continue
        elif ln.strip():
            out.append("<p>" + inline(ln) + "</p>")
        i += 1
    return "\n".join(out)


def journal_counts() -> tuple[list[tuple[str, int, int]], int, int]:
    files, recs = Counter(), Counter()
    for f in (ROOT / "logs" / "decisions").rglob("*.jsonl"):
        rel = f.relative_to(ROOT / "logs" / "decisions").parts
        if rel[0] == "_aborted" or f.stem.endswith("_combined"):  # misconfigured runs / duplicates of other files
            continue
        group = rel[0] if len(rel) > 1 else "(top level: early single runs)"
        files[group] += 1
        recs[group] += sum(1 for line in f.open(encoding="utf-8", errors="ignore") if line.strip())
    rows = sorted(((g, files[g], recs[g]) for g in files), key=lambda r: -r[2])
    return rows, sum(files.values()), sum(recs.values())


def _lines(path: Path) -> int:
    return sum(1 for ln in path.open(encoding="utf-8", errors="ignore") if ln.strip()) if path.exists() else 0


def _pkl(path: Path):
    import pickle
    return pickle.loads(path.read_bytes()) if path.exists() else None


def data_volume(nrecs: int) -> list[tuple[str, int, str]]:
    """(what, count, used by) counted from the cached test data on disk."""
    c, sp, mid, exp = ROOT / "data" / "cache", ROOT / "data" / "cache" / "signal_panel", \
        ROOT / "data" / "cache" / "signal_panel_mid", ROOT / "logs" / "experiments"
    rank = _pkl(sp / "rank_oos.pkl") or {}
    ml = _pkl(sp / "ml_oos.pkl") or {}
    bars = sum(len(v) for f in (sp / "prices.pkl", mid / "prices.pkl") for v in (_pkl(f) or {}).values())
    panel = sum(len(_pkl(f)) for f in (sp / "panel.pkl", mid / "panel.pkl") if f.exists())
    kronos = sum(_lines(exp / f) for f in ("kronos_rank.jsonl", "kronos_rank_base.jsonl", "kronos_nvda_base.jsonl"))
    llm_exp = sum(_lines(f) for f in exp.glob("*.jsonl") if not f.name.startswith("kronos"))
    return [
        ("Daily price bars (about 430 US stocks, 2009-2026)", bars, "every test"),
        ("Stock-week rows of features and future returns", panel, "E1-E5, ranker, insider"),
        ("Out-of-sample ranker predictions (stock x date)", sum(len(v) for v in rank.values()), "E5, R1, S1, I1, C1"),
        ("Out-of-sample ML direction predictions (1w + 1m)", sum(len(v) for v in ml.values()), "E5"),
        ("Earnings events (post-earnings drift)", 6527, "E3 (reports/edge_hunt/summary.md)"),
        ("Analyst rating changes", 9586, "E4 (reports/edge_hunt/summary.md)"),
        ("10-K/10-Q filing comparisons", _lines(c / "lazy_prices" / "similarity.jsonl"), "L1 Lazy Prices"),
        ("Kronos forecasts", kronos, "N1, K1, K1b"),
        ("LLM experiment calls journalled (debate replays, book review, news)", llm_exp, "A/C/D arms, C1, N0/N1"),
        ("Full multi-agent desk decisions", nrecs, "desk, P1, P2"),
    ]


def main() -> None:
    rows, nfiles, nrecs = journal_counts()
    reports = sorted((ROOT / "reports" / "edge_hunt").glob("*.md")) + sorted((ROOT / "reports" / "experiments").glob("*.md")) \
        + sorted((ROOT / "reports" / "autopsy").rglob("*.md"))
    fails = sum(t[4] == "FAIL" for t in TESTS)
    vol = data_volume(nrecs)
    vrows = "".join(f"<tr><td>{inline(w)}</td><td>{k:,}</td><td>{inline(u)}</td></tr>" for w, k, u in vol)
    test_rows = "".join(
        f"<tr><td>{inline(a)}</td><td>{inline(b)}</td><td>{inline(n)}</td><td>{inline(r)}</td>"
        f'<td><span class="v {v.split()[0].lower()}">{v}</span></td><td><code>{s}</code></td></tr>'
        for a, b, n, r, v, s in TESTS)
    jrows = "".join(f"<tr><td><code>{html.escape(g)}</code></td><td>{f}</td><td>{r}</td></tr>" for g, f, r in rows)
    toc = "".join(f'<li><a href="#r{k}">{html.escape(str(p.relative_to(ROOT)))}</a></li>' for k, p in enumerate(reports))
    appendix = "".join(f'<section id="r{k}"><h2>{html.escape(str(p.relative_to(ROOT)))}</h2>'
                       f'{md_to_html(p.read_text(encoding="utf-8", errors="ignore"))}</section>' for k, p in enumerate(reports))
    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Argos: the search for a direction edge</title>
<style>
body{{font-family:Calibri,"Segoe UI",Arial,sans-serif;color:#1C1C28;background:#fff;margin:0;line-height:1.5}}
main{{max-width:1100px;margin:0 auto;padding:40px 28px 80px}}
h1,h2,h3{{font-family:Cambria,Georgia,serif;color:#1E2761}} h1{{font-size:34px;margin:0 0 6px}}
h2{{font-size:24px;margin-top:44px;border-bottom:1px solid #E5E7EB;padding-bottom:6px}} h3,h4,h5,h6{{font-family:Cambria,Georgia,serif}}
.lead{{font-size:19px;color:#374151}} .stats{{display:flex;gap:16px;flex-wrap:wrap;margin:24px 0}}
.stat{{background:#F3F4F8;border-radius:10px;padding:14px 18px;min-width:150px}}
.stat b{{display:block;font-family:Cambria,Georgia,serif;font-size:32px;color:#1E2761}} .stat span{{font-size:14px;color:#6B7280}}
table{{border-collapse:collapse;width:100%;font-size:14px;margin:10px 0}} th,td{{border-bottom:1px solid #E5E7EB;padding:6px 8px;text-align:left;vertical-align:top}}
tr:first-child th,tr:first-child td{{background:#1E2761;color:#fff}} .scroll{{overflow-x:auto}}
.v{{font-weight:700;padding:2px 8px;border-radius:10px;font-size:12px;white-space:nowrap}}
.fail{{background:#FDE2E3;color:#B42318}} .not{{background:#FEF3C7;color:#92400E}} .pass{{background:#DCFCE7;color:#166534}}
code{{font-family:Consolas,monospace;font-size:12px;background:#F3F4F8;padding:1px 4px;border-radius:4px}}
pre{{background:#F3F4F8;padding:10px;overflow-x:auto;font-size:12px}} section{{margin-top:30px}} .note{{color:#6B7280;font-size:14px}}
</style></head><body><main>
<h1>The search for a direction edge</h1>
<p class="lead">Argos tested almost every common technique for predicting whether a stock goes up or down: AI agents,
a foundation forecasting model, news, earnings, analyst ratings, insiders, filings, calendar effects, trend and
signal stacking. None of them predicted direction better than simple baselines once costs and fair comparisons
were applied.</p>
<div class="stats">
<div class="stat"><b>{len(TESTS)}</b><span>direction tests run</span></div>
<div class="stat"><b>{fails}</b><span>failed their pass line</span></div>
<div class="stat"><b>{vol[0][1]:,}</b><span>daily price bars tested</span></div>
<div class="stat"><b>{vol[2][1]:,}</b><span>out-of-sample ranker predictions</span></div>
<div class="stat"><b>{nrecs:,}</b><span>full agent-desk decisions</span></div>
<div class="stat"><b>{len(reports)}</b><span>result reports (appendix)</span></div>
</div>
<p class="note">Each test's pass rule was written in <code>docs/plan/edge_hunt.md</code> before it ran. Returns are net
of costs (0.10% per trade). Brackets are 95% intervals. Generated {date.today().isoformat()} by
<code>scripts/diagnostics/direction_report.py</code>.</p>

<h2>The data behind these tests</h2>
<div class="scroll"><table><tr><th>Data</th><th>Count</th><th>Used by</th></tr>{vrows}</table></div>
<p class="note">Counted from the cached data and journals on disk when this page was built.</p>

<h2>Every direction test</h2>
<div class="scroll"><table><tr><th>Technique</th><th>Predicts / data</th><th>n</th><th>Result</th><th>Verdict</th><th>Source</th></tr>
{test_rows}</table></div>

<h2>The one exception</h2>
<p><b>{inline(EXCEPTION[0])}.</b> {inline(EXCEPTION[1])}. <span class="note">Source: <code>{EXCEPTION[2]}</code></span></p>
<p>It ranks stocks against each other; it does not say whether the market or a single stock will go up.</p>

<h2>All decision journals</h2>
<p>{nfiles} journal files, {nrecs:,} decisions. Each record stores every agent's full prompt, answer and confidence.</p>
<div class="scroll"><table><tr><th>Run folder (<code>logs/decisions/</code>)</th><th>files</th><th>decisions</th></tr>{jrows}</table></div>

<h2>What this means</h2>
<ul><li>Single-stock direction calls were about 50% right overall, and every higher figure matched "always up" on the same days.</li>
<li>Argos therefore no longer decides trades: the agents research, argue both sides and size risk, and the trader decides.</li></ul>

<h2>Appendix: every report</h2><ul>{toc}</ul>
{appendix}
</main></body></html>"""
    OUT.write_text(page, encoding="utf-8")
    print(f"wrote {OUT}  ({len(TESTS)} tests, {nfiles} journal files, {nrecs} decisions, {len(reports)} reports)")


if __name__ == "__main__":
    main()
