# Unusual stock-specific moves: how many have a dated catalyst?

Generated 2026-12-07T05:26:46+00:00 · as of 2026-12-04 · tickers NVDA, TSLA, ORCL, KO · walk-forward β (fit 252 sessions, refit every 63) · event = |own z| ≥ 2.0, control = seeded sample of |own z| < 1.0 days, same size.

Zero LLM tokens. Produced by `scripts/explain_coverage.py`.

| ticker | sessions | unusual days | earnings ± 1 session (event / control) | company headline same session (event / control) | either (event / control) |
|---|---:|---:|---|---|---|
| NVDA | 503 | 46 | 3/46 (7%) / 1/46 (2%) | 36/37 (97%) / 17/17 (100%) | 36/37 (97%) / 17/17 (100%) |
| TSLA | 503 | 32 | 4/32 (12%) / 0/32 (0%) | 14/14 (100%) / 18/18 (100%) | 14/14 (100%) / 18/18 (100%) |
| ORCL | 503 | 36 | 6/36 (17%) / 2/36 (6%) | 12/12 (100%) / 18/18 (100%) | 12/12 (100%) / 18/18 (100%) |
| KO | 503 | 27 | 6/27 (22%) / 1/27 (4%) | 9/9 (100%) / 13/13 (100%) | 9/9 (100%) / 13/13 (100%) |

**Pooled**

- earnings: events 19/141 (13%), 95% CI 9%–20% · controls 4/141 (3%), 95% CI 1%–7%
- company headline: events 71/72 (99%), 95% CI 93%–100% · controls 66/66 (100%), 95% CI 94%–100%
- either (headline window only): events 71/72 (99%), 95% CI 93%–100% · controls 66/66 (100%), 95% CI 94%–100%

Caveats:
- Headline coverage uses only the last ~230 sessions (Finnhub free-tier history); earnings use the full period.
- A same-session headline can be a report *of* the move ("shares fall 6%") rather than its cause, so headline rates are an upper bound on explained moves.
- Company-name matching misses news about customers, suppliers or peers that moved the stock.
- Descriptive statistic, small n per ticker; read the pooled row and its interval, not single tickers.
