# Argos: final results (2026-12-16)

**Research question.** Can a multi-agent LLM trading desk call stock direction, and where does a measurable,
out-of-sample edge actually come from?

**Answer in one line.** The agents (analysts, bull/bear debate, judge, Kronos) do not call next-week single-stock
direction better than chance. The one edge that survives every check is *cross-sectional*: ranking many stocks against
each other each month and trading the top against the bottom.

Every test below was pre-registered in `docs/plan/edge_hunt.md` before it was run, scored net of costs, and is
reported whether it passed or failed.

## 0. The agent desk under the papers' protocol vs ours (P1, `reports/edge_hunt/protocol_compare.md`)

The same 316 journalled decisions of the full agent desk, re-scored with no new LLM calls. The 2024 desk ran on
**GPT-4o / GPT-4o-mini, the models TradingAgents used**, and its best NVDA quarter is **Jan-Mar 2024, TradingAgents'
own test window**.

| Same decisions | Papers' protocol (per ticker, no costs, trades only, best quarter) | Rigorous protocol (pooled, base rate, costs, 95% intervals) |
|---|---|---|
| NVDA 2024 | **82% accuracy** (14/17); Q1 2024 **Sharpe 4.53, +45.5%** (TradingAgents reports AAPL Sharpe 8.21 in that quarter) | buy-and-hold NVDA in the same quarter: Sharpe **5.83**; over 2024 the desk made +84% vs +204% buy-and-hold |
| KO 2024 | 82% accuracy (9/11); best quarter Sharpe 4.37 | buy-and-hold, same quarter: Sharpe 4.76 |
| All 316 decisions | | traded 36 times (abstained 89%); right on **75.0%** of trades [58.9-86.2%] vs **72.2%** for always-up on the same weeks; net +0.18%/week [-0.01, +0.38] vs always-long +0.54 |
| 2026 desk (post-cutoff models) | | traded 2 times in 104 decisions; 1 of 2 right |

**Reading.** Scored the way the published papers score, our desk produces headline numbers of the same kind (82%
accuracy, quarterly Sharpe above 4). Scored rigorously, the same decisions do not beat "always up" or buy-and-hold: the
high numbers come from the protocol (bull-market window, buy-heavy calls, no base rate, no costs, best window shown),
not from forecasting skill. This is a re-scoring of existing journals, descriptive rather than pre-registered; the
protocols are taken from the papers (`docs/research/direction_edge_sources.md`).

### 0b. Fresh replication of TradingAgents' setup (P2, pre-registered, `reports/edge_hunt/ta_replication.md`)

New run, not old logs: our full desk (analysts, bull/bear debate, judge, risk, PM) decided **every trading day of
Q1 2024 on AAPL**, TradingAgents' window and headline stock, scored with their Table 1 metrics. Gemini 3.5 Flash-Lite
on every agent (free tier), no Kronos, 64 decisions, 0 failed calls.

| AAPL, Q1 2024 | Our desk (fresh) | Buy-and-hold | TradingAgents reported |
|---|---:|---:|---:|
| Cumulative return | -9.04% | -8.93% | +26.62% |
| Sharpe | -2.41 | -1.83 | 8.21 |
| Max drawdown | 10.75% | | 0.91% |

Rigorous scoring of the same decisions: next-day direction while in a position 40.0% (40 days) = always-up 40.0%;
BUY signals over 5 sessions 30% (10) = base rate; net of costs -0.10%/day vs buy-and-hold [-0.30, +0.08].
The desk bought 10 times and never sold, so under the papers' "HOLD keeps the position" rule it tracked AAPL.
**TradingAgents' headline does not reproduce** on the same stock, window and metrics, even with a model whose training
data may include Q1 2024. Preliminary: one stock, one quarter; our desk, not their code. GOOGL/AMZN: in progress.

## 1. What works

| Result | Evidence | n | Source |
|---|---|---|---|
| **Monthly ranked book (LightGBM ranker, top vs bottom 10%)** | picks right 53% vs ~50% random; +1.00%/month net, Sharpe 0.64 (mid-caps 2016-2026) | 140 months | `argos/learn/ranker.py`, `reports/edge_hunt/summary.md` |
| **Replication on 184 stocks the model never saw** | +1.31%/month [95% CI +0.55, +2.10], p = 0.003, positive in 2016-19, 2020-23, 2024-26; rank IC 0.037 (t 3.2) | 132 months | `reports/edge_hunt/replication.md` |
| Strategy stack (2 books + turn-of-month + trend) | Sharpe 1.15 vs best single 0.80; streams nearly uncorrelated. Not yet significant: +0.34 [-0.16, +0.84] | 119 months | `reports/edge_hunt/strategies.md` |
| Volatility-managed sizing | no Sharpe gain, but max drawdown -35% -> -20% | 2016-2026 | chat record, `docs/progress/2026-12-12_edge_hunt_status.md` |

An edge of 53% is small, but it is the size quant books run on, made worthwhile by many simultaneous bets.

## 2. What does not work (negative results are results)

| Tried | Result |
|---|---|
| Agents / debate / judge on single-stock next-week direction | ~50%; the old 82% NVDA figure was 17 calls in 2024, 97% BUY, while NVDA rose in 62% of weeks (base rate, not skill) |
| Rule-based "trader" PM (T0) / LLM trader PM (T1) | soft score 33% / 46%; the LLM PM tracked "always sell" |
| ML direction model, weekly (E1-E5) | 8 of 9 tests fail; best weekly rank IC 0.034 |
| LLM news review of the ranked book (C1, 404k tokens) | dropped picks did *better* than kept ones (p 0.73) |
| Within-sector ranking (S1) | 52.7% vs 53.0% |
| SEC insider buying/selling (I1, 69 quarters) | ranker got worse (52.7% -> 51.8%) |
| Turn-of-month SPY (T1) | +0.05%/day [-0.01, +0.11]; ~0 since 2021 |
| Cross-asset trend (TF1) | +0.09%/month, Sharpe 0.22 |
| Post-earnings drift, analyst-revision drift, weekly reversal | fail after costs in large/mid caps (consistent with the literature: `docs/research/direction_edge_sources.md`) |

## 3. Kronos (foundation time-series model)

**NVDA weekly direction, Kronos-base (N1, pre-registered, 92 Mondays 2025-01..2026-11):** right 46.7% (43/92,
95% 36.9-56.9%) vs 54.3% for always-up. FAIL. Kronos called UP in only 8% of weeks, a strong bearish lean on a stock
that mostly rose. Preliminary (n = 92). `reports/edge_hunt/kronos_nvda.md`

<!-- K1/K1b (Kronos as a ranker, small vs base) from reports/edge_hunt/kronos_rank.md -->
**Kronos as a cross-sectional ranker (K1 small / K1b base): not completed.** Free-Colab time ran out at
792 of 2,024 Kronos-small and 195 of 2,024 Kronos-base forecasts (0 errors). No partial result was computed; both
journals resume with `scripts/diagnostics/kronos_rank.py --run`. This is the open Kronos question: the literature's
best US result for Kronos is a ranking one (NASDAQ RankIC 0.060), not a direction one.

## 4. Lazy Prices (10-K/10-Q wording change, EDGAR)

**FAIL (L1, pre-registered).** 11,676 10-K/10-Q filings of the 184 mid-caps, 216 monthly books 2010-2026. Long
"unchanged wording", short "changed wording": -0.36%/month net [-0.62, -0.11]; -0.16% before costs (interval
includes 0). The published effect (34-58 bp/month, 1995-2014) is absent here, consistent with post-publication decay.
`reports/edge_hunt/lazy_prices.md`

## 5. What this means for the desk

- Use the agents for what they are measurably good at: auditable, journalled reasoning and **selective abstention**,
  not direction calls.
- Put capital decisions on the cross-sectional ranker; combine it with low-correlation strategies to raise Sharpe.
- Sharpe 3+ exists only in high-frequency market making (needs co-location and order-book data); realistic monthly
  equity strategies run 0.3-1.0 (`docs/research/strategy_survey.md`).

## Caveats

- Ranked-book components of the stack were chosen after seeing that they worked; its Sharpe is optimistic.
- Yahoo price data contains errors (e.g. CHRD Nov 2020); returns are clipped at +/-50% in all book tests.
- Kronos's pre-training cutoff is not confirmed; Kronos tests use 2025-2026 only.
