# Unusual stock-specific moves: how many have a dated catalyst?

Generated 2026-12-07T06:02:40+00:00 · as of 2026-12-04 · tickers NVDA, TSLA, ORCL, KO · walk-forward β (fit 252 sessions, refit every 63) · event = |own z| ≥ 2.0, control = seeded sample of |own z| < 1.0 days, same size.

Zero LLM tokens. Produced by `scripts/explain_coverage.py`.

| ticker | sessions | unusual days | earnings ± 1 session (event / control) | company headline same session (event / control) | either (event / control) |
|---|---:|---:|---|---|---|
| NVDA | 503 | 46 | 3/46 (7%) / 1/46 (2%) | 37/38 (97%) / 17/17 (100%) | 37/38 (97%) / 17/17 (100%) |
| TSLA | 503 | 32 | 4/32 (12%) / 0/32 (0%) | 14/14 (100%) / 18/18 (100%) | 14/14 (100%) / 18/18 (100%) |
| ORCL | 503 | 36 | 6/36 (17%) / 2/36 (6%) | 12/12 (100%) / 18/18 (100%) | 12/12 (100%) / 18/18 (100%) |
| KO | 503 | 27 | 6/27 (22%) / 1/27 (4%) | 9/9 (100%) / 13/13 (100%) | 9/9 (100%) / 13/13 (100%) |

**Pooled**

- earnings: events 19/141 (13%), 95% CI 9%–20% · controls 4/141 (3%), 95% CI 1%–7%
- company headline: events 72/73 (99%), 95% CI 93%–100% · controls 66/66 (100%), 95% CI 94%–100%
- either (headline window only): events 72/73 (99%), 95% CI 93%–100% · controls 66/66 (100%), 95% CI 94%–100%

## Which kind of news separates unusual days from quiet ones?

News categories from `argos/data/news_categories.py` (rules v1, 0 tokens). AUC = probability that a random unusual day has more such headlines than a random quiet day (0.5 = no separation; 95% CI by bootstrap). Pre-open = published after the previous close and before 09:30 ET, so it cannot be a report of that day's move.

| signal (headlines per day) | n event / control | AUC [95% CI] | days with ≥1: event / control | median: event / control |
|---|---|---|---|---|
| all company headlines | 73 / 66 | **0.69** [0.60, 0.77] | 99% / 100% | 39 / 22.5 |
| event-tier headlines | 73 / 66 | **0.67** [0.58, 0.76] | 96% / 86% | 8 / 4 |
| noise-tier headlines (commentary, flows, other) | 73 / 66 | **0.65** [0.56, 0.74] | 99% / 98% | 22 / 15 |
| reaction headlines (validity check: should separate) | 73 / 66 | **0.68** [0.59, 0.77] | 88% / 77% | 5 / 2 |
| pre-open headlines, any | 73 / 66 | **0.67** [0.58, 0.75] | 99% / 100% | 25 / 16 |
| pre-open event-tier headlines | 73 / 66 | **0.66** [0.57, 0.74] | 92% / 80% | 5 / 2 |
| pre-open event-tier, earnings days excluded | 64 / 66 | **0.61** [0.51, 0.70] | 91% / 80% | 4.5 / 2 |

Per category (share of days with ≥1 such headline):

| category | session: event / control (lift) | pre-open: event / control (lift) |
|---|---|---|
| commentary | 92% / 91% (1.0×) | 86% / 82% (1.1×) |
| earnings | 63% / 48% (1.3×) | 53% / 39% (1.4×) |
| guidance | 42% / 29% (1.5×) | 34% / 20% (1.7×) |
| analyst | 48% / 30% (1.6×) | 37% / 23% (1.6×) |
| corporate_action | 41% / 44% (0.9×) | 32% / 38% (0.8×) |
| legal_regulatory | 33% / 29% (1.1×) | 26% / 27% (0.9×) |
| management | 12% / 4% (2.7×) | 10% / 2% (6.3×) |
| product_business | 74% / 62% (1.2×) | 66% / 55% (1.2×) |
| ownership_flows | 20% / 26% (0.8×) | 14% / 17% (0.8×) |
| reaction | 88% / 77% (1.1×) | 85% / 68% (1.2×) |
| macro | 59% / 36% (1.6×) | 53% / 29% (1.9×) |
| other | 99% / 98% (1.0×) | 97% / 92% (1.1×) |

Caveats:
- News categories are keyword rules, not ground truth; agreement with human labels is measured separately (scripts/news_label_agreement.py).
- Headline coverage uses only the last ~230 sessions (Finnhub free-tier history); earnings use the full period.
- A same-session headline can be a report *of* the move ("shares fall 6%") rather than its cause, so headline rates are an upper bound on explained moves.
- Company-name matching misses news about customers, suppliers or peers that moved the stock.
- Descriptive statistic, small n per ticker; read the pooled row and its interval, not single tickers.
