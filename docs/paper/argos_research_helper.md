# Argos: AI Agents as a Research Helper, Not a Decision Maker

**Kishor Timilsena** · Fuse-AI Fellowship, final report · December 2026

## Abstract

We built Argos, a desk of AI agents (technical, fundamental and news analysts, a time-series forecaster called Kronos,
a bull and a bear who debate, a judge, a risk manager and a portfolio manager) and asked one question: can it call
where a stock goes next? We tested it with rules written down before each test, on data the models had not been built
on, with trading costs, against simple baselines. The answer is no. Single-stock direction calls were about 50% right
overall. They looked as good as 82% on NVDA during its 2024 boom and as bad as 40% on AAPL in early 2024, in both
cases matching what "always say up" would have scored. A fresh run of the setup used by a well-known paper
(TradingAgents, 2024) did not reproduce its reported result. The one component that held up was a machine-learning
ranker that compares stocks with each other: 53% of picks right over 140 monthly books, +1.31% a month on stocks it
had never seen. We conclude that the market is too volatile for AI agents to make trading decisions, and we rebuilt
Argos as a research helper: the agents gather evidence, argue both sides and size risk, and the trader decides.

## 1. Question

Many recent papers report that multi-agent LLM systems trade profitably. Most test one short, rising window, ignore
costs and report no confidence intervals. We wanted to know whether the result survives careful testing.

## 2. The system we built first

For each stock and date, three analysts read prices and indicators (RSI, MACD, Bollinger bands), quarterly filings and
news. Kronos, a foundation model for price series, forecasts a range of future paths. A bull and a bear argue from this
evidence; a judge scores the debate with the sides hidden; a risk manager can veto; a portfolio manager outputs BUY,
SELL or HOLD with a size. Every agent's full prompt, answer and confidence is saved in a journal, so any decision can be
re-checked later.

## 3. How we tested

1. **Rules first.** Each test's hypothesis, dates and pass line were written in `docs/plan/edge_hunt.md` before it ran.
2. **Unseen data.** Test dates after the models' training data where possible, and stocks the ranker was not trained on.
3. **Costs.** 0.10% per trade (0.20% per monthly book turnover).
4. **Baselines.** Coin flip, "always up" on the same days, and buy-and-hold.
5. **Uncertainty.** Wilson intervals for hit rates; block bootstrap for returns.

## 4. Results

### 4.1 Direction accuracy swings with the stock and period

| Test | Accuracy | Baseline on the same days | n | Source |
|---|---:|---:|---:|---|
| Desk on NVDA, 2024 (boom year) | 82% | NVDA rose in 62% of weeks; desk said BUY 97% of the time | 17 calls | `reports/edge_hunt/protocol_compare.md` |
| Desk, all journalled decisions | 75.0% [58.9, 86.2] | always-up 72.2% | 36 trades in 316 decisions | same |
| Agents, one stock, next week | about 50% | 50% | see source | `docs/FINAL_RESULTS.md` |
| Kronos-base on NVDA, 2025-26 | 46.7% [36.9, 56.9] | always-up 54.3% | 92 weeks | `reports/edge_hunt/kronos_nvda.md` |
| Desk on AAPL, Q1 2024, fresh run | 40.0% | always-up 40.0% | 40 days | `reports/edge_hunt/ta_replication.md` |

Every "good" number matched what a constant "up" call scored on the same days. High accuracy appeared when the stock
was rising and the desk mostly said BUY; it was not skill.

### 4.2 The 82% case did not beat holding the stock

On NVDA in 2024 the desk's best quarter (Jan–Mar) had a Sharpe ratio of 4.53 and +45.5%, but buy-and-hold had 5.83 in
the same quarter. Over the year the desk made +84% against +204% for buy-and-hold.

### 4.3 A fresh run of the TradingAgents setup

TradingAgents reports AAPL +26.62%, Sharpe 8.21, max drawdown 0.91% for Jan–Mar 2024. We ran our full desk (Gemini 3.5
Flash-Lite on every agent) on every trading day of that window: 64 decisions, no failed calls.

| AAPL, Q1 2024 | Our desk | Buy-and-hold | TradingAgents reported |
|---|---:|---:|---:|
| Return | −9.04% | −8.93% | +26.62% |
| Sharpe | −2.41 | −1.83 | 8.21 |
| Max drawdown | 10.75% | — | 0.91% |

The desk bought on 10 days and never sold, so it tracked the stock down. This is our desk under their protocol, not
their code, and it covers one stock and one quarter, so it is preliminary. The model may have seen 2024 prices in
training, which should have helped it.

### 4.4 What held up: ranking stocks against each other

A LightGBM ranker that sorts mid-cap stocks each month (long the top 10%, short the bottom 10%) was right on 53.0% of
picks over 140 monthly books (2016–2026), +1.00% a month after costs, Sharpe 0.64. On 184 stocks it was never trained
on, it made +1.31% a month [95% CI +0.55, +2.10], p = 0.003, and was positive in 2016–19, 2020–23 and 2024–26
(`reports/edge_hunt/replication.md`). It says which stocks will do better than others, not where the market goes.

### 4.5 Ideas that failed

Insider buying, turn-of-month, trend following, stacking signals for a higher Sharpe, changes in 10-K wording
("Lazy Prices"), an LLM reviewer of the ranker's picks, and within-sector ranking all failed their pre-written pass
lines (`docs/FINAL_RESULTS.md`, section 2).

## 5. The new direction: a research helper

The measurements say the agents are useful for gathering and organising evidence and poor at calling direction. Argos
now uses them only for the first:

1. **Watchlist.** The trader keeps a list; earnings dates, filings, news and price events are tracked and flagged
   (`argos/brief.py`).
2. **Research on demand** (`python scripts/research.py TICKER --horizon N`):
   - price chart with Bollinger bands and RSI, and the key technical values;
   - a Kronos forecast range;
   - fundamentals and news analysis, only for horizons of about 3 months or longer;
   - a bull and a bear arguing both sides, shown side by side;
   - an LLM risk advisor that reads all of the above, lists the risks, and suggests a maximum % of the portfolio and a
     holding horizon.
3. **The trader decides.** The judge and the portfolio manager are removed (`argos/research.py`); nothing outputs
   BUY or SELL.
4. **Backtests remain available** so a trader can see how any signal would have done, with costs and baselines.

## 6. Limitations

- **Argos cannot reliably predict direction.** Single-stock calls were about 50% right overall.
- Accuracy swings between 40% and 82% by stock and period; a high number in a boom says little.
- Kronos called NVDA up in only 8% of weeks while NVDA mostly rose.
- Several tests are small (one stock, one quarter, under 30 trades) and are marked preliminary.
- LLMs released after 2024 may remember 2024 prices, which flatters any 2024 test.
- Free price data has errors; extreme monthly returns were capped at ±50%.
- The risk advisor's sizes have not yet been tested against outcomes.

## 7. Conclusion

A multi-agent LLM desk did not show skill at calling stock direction once it was tested with fixed rules, costs and
fair baselines. Its strong-looking results came from rising markets and favourable scoring. We therefore changed its
job: Argos helps a trader research faster, see both sides and size risk, and leaves the decision to the trader. Every
number in this report can be traced to a saved journal and a report file in the repository.
