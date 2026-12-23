# Edge hunt: where is there a direction edge? (pre-registered 2026-12-12, before any E-test number was computed)

## Question
The desk's one-week direction calls are near coin-flip on data the LLMs cannot remember
(`reports/replay_decision/trader_kbase4/summary.md`), and a LightGBM on 55 features reaches direction
AUC 0.52 (`reports/signal_census/ml.md`). On 126k out-of-sample stock-weeks, the model's top-10% weeks rose
59.5% vs 53.4% overall, but the picks beat that week's average stock by only +0.01%. So the measured signal
is *when the market rises*, not *which stock*. This plan tests, at zero tokens, the documented forms of
short-horizon predictability, each with a fixed pass line, so that a "found edge" is not a search artefact.

## Data and protocol (all tests)
- Panel `data/cache/signal_panel/panel.pkl`: 244 liquid US stocks, weekly as-of closes 2010-2026, every feature
  causal (events after 16:00 ET count from the next close). **Survivorship bias:** the universe is today's
  survivors, which flatters long-only returns; long-short tests (E2, E5) and market-relative tests (E3, E4) are
  less affected.
- Test period 2016-01-01..2026-12-07. Thresholds, percentiles and models use only earlier data.
- Horizons: 1w (5 sessions, every weekly date) and 1m (21 sessions, every 4th weekly date, so no overlap).
- Costs: 0.10% per position per period (full turnover assumed); a long-short spread pays 0.20%.
- Uncertainty: moving-block bootstrap over periods (blocks of 8), 2,000 draws, 95% intervals.
- **Pass line, fixed now:** the test's mean net return per period is > 0 with the 95% interval excluding 0,
  AND the point estimate is positive in each era 2016-19, 2020-23, 2024-26. Nine tests are run; Holm-adjusted
  p-values are reported next to the raw ones. A test that fails is reported as a failure.

## Tests
| id | name | rows | position | per-period return |
|---|---|---|---|---|
| E1 | market timing, "buy fear" | weeks | long SPY when the fear score is in its past-only top fifth | SPY return in signal periods minus SPY return in other periods (cost charged per signal period) |
| E2 | short-term reversal, beta-adjusted | stock-weeks | within each week, long the decile with the lowest (1w return - beta x SPY 1w return), short the highest | long-minus-short raw return - 0.20% |
| E3 | post-earnings drift | stock-weeks within 5 sessions after an earnings reaction of at least 2% | in the direction of the earnings-day reaction | sign(reaction) x return minus SPY - 0.10%, averaged per period |
| E4 | analyst rating drift | stock-weeks with a net rating change in the last 5 sessions | with the rating change | sign(net change) x return minus SPY - 0.10%, averaged per period |
| E5 | cross-sectional ML ranker | stock-weeks | LightGBM regressor on the within-week rank of (return minus SPY), walk-forward by year with a gap; long top decile, short bottom decile | long-minus-short raw return - 0.20% |

E1 fear score = mean of three past-only percentiles (>= 104 earlier weeks): VIX level, minus SPY distance from its
200-day average, minus SPY 1-month return. E1, E3, E4, E5 run at 1w and 1m; E2 at 1w only (9 tests).

## What a pass means for the desk
A passing test becomes a measured input the desk uses, with its own hit rate and interval shown to the PM and the
user: E1 decides *when* the desk leans long; E2/E5 decide *which* stocks to prefer against others (a hedged book);
E3/E4 turn the earnings and analyst agents into event triggers. A test that fails is dropped from the desk.

## Next (tokens, not run without a go-ahead)
E6: the LLM reads headlines published after the close and calls the next session's move, the horizon at which
news-reading has been documented to work. Pre-registered separately once the source review
(`docs/research/direction_edge_sources.md`) is in.

Script: `scripts/diagnostics/edge_hunt.py`. Report: `reports/edge_hunt/summary.md`.

## Results (2026-12-12, `reports/edge_hunt/summary.md`)
- 8 of 9 tests fail the pass line. E1 (buy fear), E2 (reversal), E3 (post-earnings drift) and E4 (rating drift)
  are not positive net of costs; E4 at 1w is significantly negative (Holm p = 0.027), mostly the 0.10% cost.
- E5 at 1m passes the raw line: long-short +1.21% per month net [+0.03, +2.44], positive in all three eras
  (+0.96 / +0.19 / +3.03), rank IC 0.043 (t = 2.8). It does NOT survive the multiple-testing correction
  (Holm p = 0.35), so it is a lead, not a finding, until it is replicated on stocks outside this panel.
- E5 at 1w: rank IC 0.034 (t = 4.7), the most reliable ordering signal measured here, but the top-minus-bottom
  decile spread (+0.32% gross per week) does not clear the 0.20% weekly cost (net +0.12 [-0.22, +0.45]).

## R1: out-of-universe replication of E5 (pre-registered 2026-12-12, before the new data was downloaded)
- **Universe:** ~200 S&P MidCap 400-type names, none of them in the 244-stock panel (list in
  `scripts/diagnostics/edge_replicate.py`). Written from memory, so they are also survivors-by-recognition;
  names that no longer trade simply drop out. Same Yahoo sources and the same causal feature code
  (`signal_panel_build.py`), written to `data/cache/signal_panel_mid/`.
- **Frozen model:** for each test year 2016-2026, the E5 LightGBM (same features, settings and gap) is trained
  only on the ORIGINAL 244-stock panel's earlier years, then scores the mid-cap stocks; long the top decile,
  short the bottom decile of the mid-caps each period.
- **Primary test (the only one with a pass line):** 1m horizon, same pass line as above: mean net return per
  month > 0 with the 95% interval above 0 and positive in all three eras. Costs 0.20% per spread per month.
- **Secondary, reported without a pass line:** 1w; and a walk-forward model trained on the mid-caps themselves.
- If R1 fails, E5 is reported as a lead that did not replicate, and the desk does not adopt it.

## R1 result (2026-12-12, `reports/edge_hunt/replication.md`)
PASS. Frozen ranker on 184 unseen mid-caps, 1m: +1.31% per month net [+0.55, +2.10], p = 0.003, positive in all
three eras (+1.53 / +1.07 / +1.35), rank IC 0.037 (t = 3.2). Holds without GME, with returns clipped at +/-50%, and
with decile medians (+1.00 [+0.30, +1.73]). The 1w version does not pay after costs. Data error found: CHRD 2020.

## Ranked book in Argos (2026-12-12)
`argos/learn/ranker.py` + `scripts/diagnostics/rank_table.py` (scores) + `scripts/run_ranked_book.py` (book, journal
`logs/books/`, history). Monthly books 2016-2026 net of 0.20%, months taken 28+ days apart from 2016-01-04:
mid +1.00%/month (57% of months positive), main +0.90% (58%), one ranking across both +0.39% (53%), so the
book ranks within one universe (default mid). The mid figure differs from R1's +1.31% only by which week of
each month is used, so the result moves by about 0.3 points with the rebalance day.

## C1: does an LLM review of the ranked book add value? (pre-registered 2026-12-12, before any call)
- **Books:** the mid-cap book (top and bottom 10% of 184, so 18 long + 18 short) on each monthly date in 2026 with a
  known 1-month outcome (months 28+ days apart from 2026-01-05). 2026 only: the recall probe found the pinned model
  claims no memory of 2026 weeks (0 of 81) but does remember 2024 and part of 2025.
- **Reviewer:** one LLM call per pick (`event_reader`, pinned, cache off), shown the side, the rank, the earnings
  calendar, recent returns and the company's headlines from the 14 days to the 16:00 ET close. It answers KEEP or
  DROP with a confidence, a reason and the headline ids it relied on. It is told the ranker already uses price,
  volume, earnings-reaction and rating-change data, so only information outside those is a reason to drop.
  A pick whose news fetch fails is journalled as an error and not reviewed.
- **Outcome per pick:** side x (1-month return minus the average of all 184 mid-caps that week), i.e. how much the
  pick helped the book relative to the universe.
- **Primary test (pass line):** mean outcome of KEPT picks minus mean outcome of DROPPED picks > 0, with a
  permutation p < 0.05 (drop labels shuffled within each book, same number of drops). Also reported: the book's
  net spread with the drops removed vs the full book, month by month.
- **Not enough drops:** if fewer than 20 picks are dropped in total, the result is "inconclusive", not a pass.
- n is about 11 books / ~400 picks: preliminary whatever the result. If C1 passes, the full committee
  (analysts, debate, judge) is tested next on the same picks; if it fails, the book runs without an LLM.

## C1 result (2026-12-12, `reports/experiments/book_review.md`)
FAIL. 396 picks, 0 errors, 404,187 tokens. The reviewer dropped 75; dropped picks did better than kept ones
(+2.14% vs +1.36% relative to the universe; difference -0.78 pts, permutation p = 0.73). Book net spread
+2.82%/month as ranked vs +2.57% after the reviewer's drops (11 books). Per the pre-registration, the book runs
without an LLM review and the full-committee test is not run. The ranked book itself: +2.82%/month net over the
11 2026 books (preliminary, n = 11).

## S1: rank within sectors (pre-registered 2026-12-12, before the sector labels were fetched)
- Same ranker scores (`rank_oos.pkl`, unchanged). Each stock's score is turned into a percentile within its own
  sector that week (Yahoo sector, today's label; sectors with < 5 stocks that week are pooled as "Other").
  The book is long the top 10% and short the bottom 10% of those within-sector percentiles.
- A pick is right if it beats (long) or trails (short) its own sector's average 1-month return.
- Compared with the current book (picks judged against the whole universe), same monthly dates 2016-2026.
- **Pass (primary, mid-caps):** pick accuracy higher than the current book's, with a 95% interval for the
  difference (bootstrap over months) above 0. Net spread per month reported for both. Main universe secondary.

## S1 result (2026-12-12, `reports/edge_hunt/sector_pairs.md`)
FAIL. Mid-caps: within-sector pick accuracy 52.7% vs 53.0% for the current book (difference -0.2 pts
[-1.5, +1.1]); main: 52.9% vs 53.3%. The mid within-sector spread (+17.57%/month) is the CHRD 2020 Yahoo data
error landing in a long leg, not a result; accuracy is unaffected by it.

## I1: insider trading as new ranker inputs (pre-registered 2026-12-12, before any insider data was downloaded)
- **Data:** SEC "Insider Transactions Data Sets" (quarterly Form 3/4/5 extracts, 2009Q1 onward), non-derivative
  transactions. Open-market purchases (code P) and sales (code S) by the issuer's own insiders, matched to our 428
  tickers by the issuer trading symbol. A filing counts only from the session AFTER its filing date (causal).
- **Features per stock-week:** distinct insiders buying in the last 30 and 90 days; distinct insiders selling in the
  last 90 days; net purchase value over 90 days divided by the stock's 63-day dollar volume; an officer (CEO/CFO
  or other officer) buying in the last 90 days.
- **Primary test:** the E5 ranker retrained with these features added (everything else unchanged), walk-forward on
  the 244-stock panel, frozen and applied to the 184 mid-caps, 1m. Pass = mid-cap pick accuracy above the current
  ranker's on the same months, with a 95% bootstrap-over-months interval for the difference above 0.
- **Also reported (no pass line):** the stand-alone signal: stock-months with 2+ insiders buying in the last 30
  days, their next-month return minus the universe average and hit rate; and the same comparison on the
  244-stock panel.
- Change before any I1 result was computed: the SEC data sets are published only through 2026Q1, so both rankers are
  scored on books 2016-01..2026-03 (not 2016-2026); later books would see a false "no insider activity".

## I1 result (2026-12-12, `reports/edge_hunt/insider.md`)
FAIL. Adding the insider features lowered mid-cap pick accuracy from 52.7% to 51.8% (-0.9 pts [-2.1, +0.2]);
main 53.1% -> 52.5%. Stand-alone, stock-months with 2+ insiders buying in 30 days beat the universe average
49.3% (main, n = 274) and 46.5% (mid, n = 314) of the time: no edge in these large and mid caps.

## K1: Kronos as a cross-sectional ranker (pre-registered 2026-12-12, before any K1 forecast)
- **Rows:** the 184 mid-caps on each 2026 monthly book date (11 dates, 2026-01-05..2026-10-19), ~2,024 forecasts.
  2026 only, because Kronos's pre-training cutoff is not confirmed and later dates are the least likely to be in it.
- **Forecast:** Kronos-small (`/forecast_paths`, 10 seeded paths, seed 0, 21 business days), context = the last 400
  daily bars up to the as-of close, split/dividend-adjusted. Kronos score = mean predicted 21-day return over paths.
  A failed call is journalled and retried later in the same run; no forecast is ever stubbed.
- **Measures:** per-date rank IC of the Kronos score with the realized 1-month return, next to the ranker's on the
  same dates; pick accuracy of three books: ranker, Kronos alone, and combined (average of the two within-date ranks).
- **Pass (primary):** combined pick accuracy above the ranker's, with the 95% bootstrap-over-months interval of the
  difference above 0. With 11 months this is preliminary whatever the result.

## T1, TF1, M1, L1: pre-registered 2026-12-12, before any of their results (designs from docs/research/strategy_survey.md)
Risk-free = Yahoo ^IRX (13-week T-bill) / 252 per day. Costs 0.10% per one-way trade. Bootstraps are 5,000 draws,
block length 6 months, over months. Sharpe ratios are annualized from monthly excess returns.

**T1 turn of month (SPY, 2009-01..2026-11).** T = last trading day of the month. Window = the 4 last trading days
of a month and the first 3 of the next (returns of T-3..T+3). Primary: mean daily SPY excess return inside the window
minus outside; PASS if the bootstrap 95% CI is above 0 and the sign is positive in 2009-15, 2016-20 and 2021-26.
Secondary: the timing strategy (SPY inside the window, T-bills outside, 2 switches a month) net Sharpe next to SPY
buy-and-hold. Descriptive only: before and after the US move to T+1 settlement (2024-05-28).

**TF1 cross-asset trend (ETFs SPY EFA EEM IEF TLT GLD DBC UUP VNQ, 2009-01..2026-11).** At each month-end: sign of
the trailing 12-month excess return; weight = sign x (10% / trailing 63-day annualized vol) / 9 per asset, capped at
2 per asset; held one month; cost on the change in weights. Control: the same vol-scaled weights, always long.
PASS if net mean monthly excess return > 0 with bootstrap 95% CI above 0.

**M1 strategy stack.** Monthly return streams: mid ranked book, main ranked book (both net, returns clipped at
+/-50% for Yahoo data errors), T1 timing (excess), TF1 (net excess). Each stream is scaled to 10% annual vol using
only its own trailing 36 months (first 12 months: no position); the stack is their average. PASS if the stack's
Sharpe beats the best single stream's Sharpe over the same months with the bootstrap 95% CI of the difference above
0. Caveat recorded now: the ranked books were chosen after seeing their results.

**L1 Lazy Prices (pre-registered here, run after the filings download).** For each 10-K and 10-Q of the 184 mid-caps
(primary) and 244 main names (secondary), 2009 onward, primary document only: cosine similarity of word counts with the
same firm's same form filed 300-430 days earlier (10-Q compared with the same quarter a year before). A filing counts
from the first monthly book date after its EDGAR acceptance date. At each monthly book date, rank stocks on the latest
similarity filed in the past 100 days; long the top quintile (unchanged text), short the bottom (changed text), equal
weight, held one month, 0.20% cost a month. PASS (primary, mid): mean net spread > 0 with bootstrap 95% CI above 0
and positive in the eras 2010-15, 2016-20, 2021-26. LLM labelling of what changed comes only if L1 passes.

## T1 / TF1 / M1 results (2026-12-12, `reports/edge_hunt/strategies.md`)
- T1 FAIL: inside minus outside +0.050%/day [-0.011, +0.113]; 2021-26 only +0.006; after T+1 settlement +0.007
  (30 months). Timing strategy net Sharpe 0.55 vs buy-and-hold 0.94.
- TF1 FAIL: +0.090%/month [-0.082, +0.264], Sharpe 0.22; long-only control Sharpe 0.68; correlation with SPY 0.00.
- M1 FAIL on the pre-registered bar: stack Sharpe 1.15 vs best single (mid book) 0.80, difference +0.34
  [-0.16, +0.84] over 119 months. Streams are nearly uncorrelated (books +0.43 with each other, all else within
  +/-0.11), and 1.15 is what the textbook sqrt(N) arithmetic predicts; 10 years is too short to confirm it.

## K1b: Kronos-base arm (added 2026-12-15, before any K1 result was computed; user decision)
Same design as K1 with `NeoQuasar/Kronos-base` (journal `logs/experiments/kronos_rank_base.jsonl`), run date by date
until the Colab session (~30 min) ends, 3 concurrent requests (paths not bit-reproducible; marked `workers` per row).
Reported: Kronos-base, Kronos-small and the ranker on the monthly books where both Kronos arms are complete.
Fewer than 11 months -> descriptive and preliminary; the K1 pass line is applied only to complete runs.

## N1: Kronos-base on NVDA weekly direction (pre-registered 2026-12-15, before running)
The user's hypothesis: Kronos-base calls NVDA's direction. Every Monday 2025-01-06..2026-11-30 (~100 calls), context
= the last 400 daily bars up to that Monday's close, 10 seeded paths, the next 5 sessions; call UP if the mean predicted 5-day
return > 0. Scored against the realized return from that close to 5 sessions later. PASS if accuracy beats the always-up base rate over the same
weeks with the Wilson 95% interval of accuracy above that base rate. n ~ 100: preliminary whatever the result.
Journal: `logs/experiments/kronos_nvda_base.jsonl`.

## N1 result (2026-12-15, `reports/edge_hunt/kronos_nvda.md`)
FAIL. Kronos-base called NVDA's weekly direction right 46.7% of the time (43/92, Wilson 95% 36.9-56.9%) against 54.3%
for always-up. It called UP in only 8% of weeks: a strong bearish lean on a stock that rose in most weeks.
Stronger half of forecasts: 52.2% (24/46). Preliminary (n = 92).

## K1 / K1b status (2026-12-15): not completed
Colab time ran out: Kronos-small 792/2,024, Kronos-base 195/2,024 forecasts, 0 errors. No partial score computed.

## L1 result (2026-12-16, `reports/edge_hunt/lazy_prices.md`)
FAIL. 11,676 filings, 184 mid-caps, 216 monthly books 2010-2026: net spread -0.36%/month [-0.62, -0.11]; eras
-0.07 / -0.32 / -0.70. Before the 0.20% monthly cost the spread is -0.16% (CI about [-0.42, +0.09]): no Lazy Prices
effect in these mid-caps, and the reverse is not profitable after costs either. Main universe not downloaded (1/244).

## P1 (2026-12-16, descriptive re-scoring, not pre-registered): `reports/edge_hunt/protocol_compare.md`
316 journalled agent-desk decisions. Papers' protocol: NVDA 2024 82% on trades, Q1-2024 Sharpe 4.53 (B&H 5.83 same
quarter). Rigorous: 75.0% on 36 trades [58.9, 86.2] vs 72.2% always-up; net +0.18%/week [-0.01, +0.38] vs +0.54 always-long.

## P2: fresh replication of the TradingAgents protocol (pre-registered 2026-12-16, before the run)
Setup copied from TradingAgents (arXiv 2412.20138, Sec. 5.1-5.2, Table 1): AAPL, GOOGL, AMZN; every trading day
2024-01-02..2024-03-29; GPT-4o (`LLM_ROUTE=openai OPENAI_MODEL=gpt-4o OPENAI_REASONING_EFFORT=none
EXPERIMENT_PIN_MODELS=1`, every agent on one model; TradingAgents mixed gpt-4o-mini / gpt-4o / o1-preview). Our full
current desk with default switches, no Kronos (`--allow-kronos-stub`; TradingAgents has no time-series model).
Journal root `logs/decisions/ta_replication/`.
- **Papers' protocol (as Table 1):** signal BUY -> long, SELL -> short, HOLD -> keep the previous position; daily
  close-to-close returns, no costs; cumulative return, annualized return, Sharpe, max drawdown per ticker vs buy-and-hold.
- **Rigorous protocol:** pooled over the 3 tickers: daily direction accuracy of the held position against the
  always-up base rate on the same days (Wilson 95%); returns net of 0.10% per one-way trade with a bootstrap 95%
  interval; difference against buy-and-hold. n ~ 180 decisions: preliminary.
- Reported whichever way it comes out; no re-run with other settings.
- **Amendment before any P2 decision was made (2026-12-16):** the OpenAI key had expired (8 attempted decisions all
  failed with 401, moved to `logs/decisions/_aborted/`). P2 runs on the desk's own Gemini route instead
  (`LLM_ROUTE=gemini EXPERIMENT_PIN_MODELS=1 DOTENV_OVERRIDE=0`: gemini-3.5-flash / flash-lite per agent, no drift to
  other providers). Caveat recorded now: Gemini 3.5 was trained after Q1 2024, so the models may remember how
  AAPL/GOOGL/AMZN moved. That biases the run *toward* the agents: a FAIL is conservative, a PASS is not evidence of skill.
- **Amendment 2 (2026-12-16, after seeing only that the first days were skipped, before any outcome was scored):** the
  desk's rule pre-gate was skipping quiet days without convening the agents; TradingAgents convenes every day, so P2
  runs with `PREGATE_ENABLED=0`. The partial pre-gate-on run is in `logs/decisions/_aborted/`.
- **P2 status (2026-12-16): stopped, not completed.** The Gemini keys are free tier (20 requests/day/project/model);
  quota ran out after ~10 decisions. Journals kept in `logs/decisions/ta_replication/`; no result scored.
- **Amendment 3 (2026-12-16, before any outcome was scored):** free-tier keys only, no spend allowed. P2 restarts as
  `GEMINI_MODEL_OVERRIDE=gemini-3.5-flash-lite` (every agent, rotating over all Gemini keys), AAPL first, every
  trading day from 2024-01-02, run until the free daily quota is exhausted; then GOOGL, AMZN if quota remains. The 10
  gemini-3.5-flash decisions are set aside (different model). Whatever completes is reported as a partial,
  preliminary P2; decisions with a failed agent call are excluded and listed.
- **Amendment 4 (2026-12-16):** a second, separate arm on Groq's free tier: `LLM_ROUTE=groq GROQ_MODEL=openai/gpt-oss-20b`
  (one model, no fallback), AMZN then GOOGL, journal root `logs/decisions/ta_replication_groq/`, run until its free
  quota is exhausted. Scored and reported separately from the Gemini Flash-Lite arm (never pooled across models).
