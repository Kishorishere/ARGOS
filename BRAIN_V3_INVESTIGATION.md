# Brain v3 investigation: where the forward information is, and how the desk should use it

**Date:** 2026-12-11 · **Branch:** `lean-research` · **LLM tokens spent:** 0 · **Pipeline code changed:** the investigation itself changed none; later the same day the seven changes of section 0 were implemented behind switches whose defaults keep the earlier behaviour (section 4.0). Nothing is committed.

**Question.** With fundamentals and news switched off at one week, what do the bull and the bear argue about? Is there any measurable hint about the future in evidence the desk can get? What should change so that decisions improve?

---

## 0. The short answer

There is a hint about the future. Most of it is about **how much** a stock will move, not **which way**. A rule built on a forecast of move size, with no LLM and no Kronos, already beats always-HOLD on the desk metric out of sample: by about 1 point over all stocks, and by 3 to 4 points at one month on the desk's volatile names. The one direction lead the project had, the Kronos forecast, failed its pre-registered test today (rank correlation -0.05 [-0.15, +0.05] on 936 new forecasts). On the desk's own 325 journalled decisions the same rule scores 64.6% where the desk scored 58.2% (+6.5 points [+0.0, +13.3]; an illustration, since the rule was designed after those journals). The desk currently gives its debaters the one evidence family that carries neither size nor direction.

| # | Finding | Number | n | Source |
|---|---|---|---:|---|
| 1 | The bull and bear argue about technical indicators, and those describe last week | technical indicators are the "strongest evidence" in 50-87% of debates; base rates, ownership and the earnings calendar in 0% | 143 debates | `reports/signal_census/debate_evidence_audit.md` |
| 2 | The technical analyst's verdict says nothing about next week | rank correlation with the past week +0.17, with the next week -0.016 [-0.042, +0.013]; its bullish calls rose 52.9% of the time against a 53.7% base rate | 13,901 stock-weeks | `reports/signal_census/tech_score.md` |
| 3 | A defect muted every technical signal in every weekly backtest | 970 of 970 fired signals were multiplied by 0.15 or 0.25; removing the defect changes the technical verdict in 34 of 143 decisions | 143 | audit, `freshness_effect_rows.csv` |
| 4 | The desk metric pays for knowing the SIZE of the move more than its sign | a forecaster who knows every sign and always trades scores 55%; always-HOLD scores 79% | 183,158 | `reports/signal_census/census.md` section A |
| 5 | Move size is predictable, and a zero-token rule built on it beats always-HOLD out of sample | AUC 0.79 for "moves more than 5% next week" (top tenth of predicted size: 62% big moves; bottom tenth: 3%). Rule minus always-HOLD: +0.7 points at 1 week [+0.2, +1.3], +1.1 at 1 month [+0.6, +1.6]; +3 to +4 at 1 month on the desk's volatile names | 126,226 | `reports/signal_census/ml.md`, `gate_path_check.md` |
| 6 | Direction is barely predictable from prices, volume, earnings and analyst changes | out-of-sample AUC 0.52; the most confident tenth of calls was right 58.8% against 59% for always-up on the same rows | 126,226 | `reports/signal_census/ml.md` |
| 7 | The desk never acts on move size, and the one size reading it has is a third too wide | the legacy desk abstained through all 61 big moves in its window; Brain v2 traded half its weeks and placed those trades no better than chance (4 big moves caught, 4.2 expected); the forecast band printed for the PM holds 90% of outcomes against a nominal 80% | 104 and 39 (preliminary); 183,158 for the band | journals, sections 2.5 and 2.7 |
| 8 | The one direction lead, Kronos, did not replicate | exploratory rank correlation +0.24 [+0.08, +0.38] on 286 forecasts; pre-registered test on 936 new forecasts (24 tickers, a rising market): **-0.05 [-0.15, +0.05], negative**; -0.03 [-0.16, +0.10] on 13 unseen tickers in the lead's own window | 286 / 936 / 338 | `reports/signal_census/kronos_ic.md`, `reports/kronos_rank/summary.md` |
| 9 | P/E works at three months against the stock's own history, not at one week and not across stocks | cheap against own past: +2.3 points over the next 3 months [+0.5, +3.9] | 180,613 | `reports/signal_census/valuation.md` |

Brackets are 95% intervals with whole dates resampled. AUC is the chance that the model ranks a random big-move week above a random quiet week (0.5 = coin flip, 1.0 = perfect).

**What to change, in order** (details in section 4, predicted effects in section 5):

1. Fix the freshness defect so journals stop depending on run order.
2. Report a decision scorecard next to soft accuracy: trade precision, signed return per trade, abstention quality, and four fixed baselines on the same rows.
3. Add a move-size forecast as a first-class input. Use it to decide when the committee convenes, to set the starting zone probabilities for the PM, and to label two kinds of HOLD.
4. Replace the raw indicator dump in the debate prompt with an evidence card of measured base rates ("the last N times this happened").
5. Demote Kronos to a low-weight hint. Its confirmatory test was negative (section 2.8), and today it is the main driver of the desk's own one-week forecast.
6. Route slow evidence to slow horizons: valuation and ownership to 1-month and 3-month decisions only.
7. Change the debate's job from "which way?" to "is there a cited reason to override the measured prior?", and require every claim to cite an evidence line.

None of the LLM-side changes (4, 7) has been tested. Zero tokens were spent. Their effects are predictions and each needs a paired ablation before any claim.

**Status, later on 2026-12-11:** all seven are implemented and unit-tested, each behind a switch that defaults to the earlier behaviour, and checked on real data with zero tokens. No LLM run has been made with them. Section 4.0 lists the switches, the checks and what is still open. The first LLM measurement (8 replayed debates per arm, section 4.0b) found that the new job moved the debaters off raw indicators but made the bear concede every time and let the judge rule on single lines that sit within noise. Section 4.0b lists the fixes. Two of them (a 95% margin on every line, and a judge that rules only on lines that count) were then built and run (section 4.0c): the judge stopped ruling on noise, and the debate then left the measured starting point unchanged in 7 of 8 new debates. Part N (section 6b) then asked whether the LLM improves the forecast by reading the week's news, on 2026 weeks it cannot remember. After 3 of 24 tickers (81 weeks) it had changed the forecast in 5 weeks, each time slightly and on real company news, changed no decision, and made no measurable difference to accuracy (preliminary).

---

## 1. What was measured

| Item | Value |
|---|---|
| Panel | 183,402 stock-weeks, 244 liquid US stocks (today's S&P 100 plus large Nasdaq and volatile names), 882 weekly as-of dates, 2010-01-15 to 2026-12-07 |
| Features | about 55 per stock-week: returns over 1 day to 1 year, RSI, Bollinger, moving-average distances, MACD, stochastic, ATR, ADX, 52-week high/low, volume and volatility measures, beta, earnings calendar and reaction, EPS surprise, analyst rating changes and target revisions, SPY and VIX state |
| Targets | return over the next 5, 21 and 63 sessions, raw and minus SPY |
| Desk metric | `argos/eval/desk_metric.py`, profile `default_swing`: 1 week = HOLD band 2%, critical 5%; 1 month = 4% and 10%. Soft scoring: HOLD is correct inside the critical level, BUY only on a rise of at least the band, SELL only on a fall of at least the band |
| Journals re-read | 104 legacy decisions (SMCI, RKLB, CRWD, AMZN), 39 Brain v2 decisions (CRWD, AMZN), 182 Kronos-rule decisions (7 megacaps), all weekly 2026-06-01 to 2026-11-23 |
| Kronos forecasts | 286 already journalled, plus 936 new ones for the pre-registered Part L test and 338 more on unseen tickers (secondary) |
| Literature | 15 signal families checked against primary sources: `docs/research/2026-12-11_signal_literature.md` |

Three kinds of evidence appear below and are labelled each time:
- **Confirmatory**: the test and its success line were written before the data were looked at (Part L).
- **Out of sample**: a model predicted years it never saw (the walk-forward results).
- **Exploratory**: found by looking. A lead, not a result.

---

## 2. Findings

### 2.1 What the bull and the bear argue about today

Source: `reports/signal_census/debate_evidence_audit.md` (104 legacy + 39 Brain v2 debates, gpt-6-luna).

Share of debates whose `strongest_evidence` names each family:

| Evidence family | legacy bull | legacy bear | Brain v2 bull | Brain v2 bear | In the prompt today? |
|---|---:|---:|---:|---:|---|
| technical indicators | 50% | 85% | 79% | 87% | yes, about 45% of the 6-7k character evidence block |
| Kronos forecast | 26% | 64% | 33% | 36% | yes |
| fundamentals | 55% | 6% | 5% | 0% | legacy only; gated off at 1 week in Brain v2 |
| news / sentiment | 12% | 5% | 0% | 0% | headlines and the analyst's take |
| valuation (P/E) | 14% | 0% | 0% | 0% | one bare P/E number, legacy only |
| ownership / insiders | 0% | 0% | 0% | 0% | no |
| base rates / history | 0% | 0% | 0% | 0% | no |
| earnings calendar | 0% | 0% | 0% | 0% | no |
| macro / sector | 2% | 1% | 3% | 5% | one volatility-regime word |

So in Brain v2 the two sides argue almost only about the technical snapshot and Kronos. The user's list (P/E, who owns it, insiders, "the last time this happened", the earnings date) is not in the prompt.

What the debate's own outputs track (Spearman rank correlation, legacy arm, n = 104):

| Quantity | with the PAST week's return | with the NEXT week's return |
|---|---:|---:|
| technical indicator net | +0.24 | -0.14 |
| sentiment analyst signal | +0.46 | -0.23 |
| bull minus bear confidence gap | +0.28 | +0.03 |
| judge's side | +0.34 | +0.05 |
| Kronos forecast | -0.27 | +0.26 |

The debate summarises what already happened. Kronos is the only input that points the other way from the past week and the only one that correlates with the next in this window. That correlation did not hold on new dates (section 2.8).

The judge returned a tie in 56 of 104 legacy debates (bear 42, bull 6) and in 27 of 39 Brain v2 debates (bear 8, bull 4). When the technical analyst had a direction, the judge sided with it only 34% (legacy) and 29% (Brain v2) of the time.

### 2.2 The technical verdict describes last week, not next week

Source: `reports/signal_census/tech_score.md`. The desk's own rule engine (`compute_snapshot`, `compute_multi_timeframe`, the 0.65 / 0.35 formula of `argos/nodes/technicals_rules.py`) was run on 45 tickers, weekly from 2021, with the freshness defect switched off.

| Component | rank correlation with the past week | with the next week [95% CI] | with the next month [95% CI] |
|---|---:|---|---|
| final technical score | +0.171 | -0.016 [-0.042, +0.013] | -0.012 [-0.057, +0.028] |
| indicator net | +0.157 | -0.015 [-0.039, +0.012] | -0.012 [-0.056, +0.028] |
| multi-timeframe agreement | +0.179 | -0.016 [-0.046, +0.014] | -0.008 [-0.056, +0.033] |

At the desk's own +/-0.15 threshold:

| Call | n | went the called way | base rate for that direction | mean return after | all weeks |
|---|---:|---:|---:|---:|---:|
| bullish, next week | 5,946 | 52.9% [50, 55] | 53.7% | +0.35% | +0.41% |
| bearish, next week | 3,881 | 45.3% [42, 48] | 46.2% | +0.47% | +0.41% |
| bullish, next month | 5,911 | 55.9% [52, 59] | 55.9% | +1.72% | +1.79% |
| bearish, next month | 3,821 | 43.9% [39, 49] | 44.1% | +1.99% | +1.79% |

A bullish technical verdict was followed by a rise slightly less often than a random week. Stocks rose more after bearish verdicts than after bullish ones. This is a negative result for the component that supplies most of the debate's evidence.

The literature agrees: no technical rule survives out of sample once data snooping and costs are controlled (Sullivan, Timmermann & White 1999; Bajgrowicz & Scaillet 2012), and no published one-week single-stock test of RSI, MACD or Bollinger bands was found.

### 2.3 A defect: every technical signal in the backtests was muted

`argos/indicators/freshness.py` keeps one global file, `data/signal_freshness.json`, and multiplies each fired signal by `exp(-age/5)` (floor 0.15), where age is the number of calendar days since that signal was last recorded **by any earlier run**. `argos/indicators/engine.py:782` applies it on every snapshot.

- In a weekly backtest every repeated signal is 7 or more days old, so it gets 0.25 or 0.15. Across the 143 journalled decisions, 970 of 970 fired signals carry one of those two multipliers. None is at full weight.
- The result depends on run order, and the multi-timeframe snapshots write to the same ticker key.
- Recomputing the 143 technical verdicts without the state file changes 34 of them (24%): 21 bearish become neutral, 2 bullish become neutral, 6 neutral become bearish, 5 neutral become bullish. No verdict flips sign. Rows: `reports/signal_census/freshness_effect_rows.csv`.

This makes journals irreproducible. It does not explain the lack of predictive power: the clean score in 2.2 has none either.

### 2.4 Why "nothing beats always-HOLD": the metric pays for move size

Source: `reports/signal_census/census.md` section A. Share of stock-weeks each fixed policy scores as correct, 1-week horizon:

| Group | always-HOLD | always-BUY | always-SELL | knows every sign, always trades |
|---|---:|---:|---:|---:|
| all 244 stocks (n = 183,158) | 79% | 31% | 24% | 55% |
| calm third by volatility | 91% | 25% | 18% | 43% |
| volatile third | 63% | 37% | 32% | 69% |
| 7 megacaps of the Kronos-rule test | 80% | 33% | 23% | 57% |
| 11 desk tickers, all years | 75% | 35% | 25% | 60% |
| 11 desk tickers, 2026-06 to 2026-11 | 63% | 32% | 38% | 70% |

A forecaster with **perfect** knowledge of direction who trades every week loses to always-HOLD by 24 points on the full panel. Most weekly moves are too small to count for a trade (under 2%) and small enough to count for HOLD (under 5%). The four earlier tests that "failed to beat always-HOLD" could not have registered a realistic direction signal on megacaps. On the volatile third the order reverses: there, direction is worth 6 points over HOLD even before any skill at sizing.

The mirror image makes the point. A forecaster who knows only **which** weeks will move more than 5%, and flips a coin for the direction in those weeks, scores about 90% on the full panel (the 79% of quiet weeks held correctly, plus half of the other 21%). Knowing the size with no idea of direction is worth about 10 points over always-HOLD. Knowing the direction with no idea of size is worth minus 24.

Two consequences:
- Soft accuracy over all weeks has little headroom. HOLD is already right about four weeks in five.
- The headroom is in knowing **which weeks matter** and in the quality of the trades taken in those weeks.

### 2.5 What the desk actually did: it abstained through the big moves, and its trades were not placed in the weeks that moved

Scorecard recomputed from the journals (1 week, soft scoring, gross returns; `reports/signal_census/desk_scorecard.md`):

| Arm | decisions | BUY / SELL / HOLD | soft accuracy | always-HOLD, same rows | direction right on trades | mean signed return per trade | weeks that moved more than 5% |
|---|---:|---|---:|---:|---|---:|---:|
| Legacy desk, 4 volatile tickers | 104 | 2 / 0 / 102 | 41.3% | 41.3% | 1 of 2 | n/a | 59% |
| Brain v2, CRWD and AMZN | 39 | 4 / 15 / 20 | 48.7% | 59.0% | 12 of 19 (63%, [41, 81]) | +1.80% | 41% |
| Kronos-tier rule, 7 megacaps | 182 | 21 / 18 / 143 | 69.8% | 75.8% | 22 of 39 (56%, [41, 71]) | +1.23% | 24% |

All three are preliminary (few trades).

The same journals through the metric's other columns (`argos/eval/desk_metric.py` already computes them; the reports have led with soft accuracy alone). "Shuffled" = the arm's own calls dealt at random across its own weeks, 5,000 times: it asks whether the calls were placed better than chance.

| Arm | weeks that moved more than 5% | caught with the right trade | caught by the same calls shuffled | macro-F1 | macro-F1, shuffled | always-HOLD macro-F1 |
|---|---:|---:|---|---:|---|---:|
| Legacy desk | 61 | 0 | n/a (2 trades) | 0.125 | n/a | 0.124 |
| Brain v2 | 16 | 4 | 4.2 (p = 0.66) | 0.334 | 0.316 (p = 0.41) | 0.193 |
| Kronos-tier rule | 44 | 9 | 4.7 (p = 0.03) | 0.412 | 0.319 (p = 0.02) | 0.252 |

- **The legacy desk abstained on 102 of 104 decisions in a window where 59% of weeks moved more than 5%.** Its abstention was scored wrong 59% of the time and it caught none of the 61 big moves. On these names HOLD was not the safe choice: always-SELL scored 46% on the same rows, always-BUY 37%, the desk 41%. Abstention is a valid output only when the expected move is small.
- **The Kronos-tier rule placed its trades better than chance** (9 big moves caught against 4.7 expected, p = 0.03) and still lost 6 points to always-HOLD on soft accuracy. Same window as the exploratory Kronos lead, so this is the same evidence seen from another side, not a second result, and the lead did not replicate on new dates (section 2.8).
- **Brain v2's trades went the right way 12 times in 19, but the same calls shuffled do as well on every column** (p = 0.41 to 0.66). No evidence of skill at n = 19. **It lost 10 points to always-HOLD because it traded half its weeks without regard to size.** 13 of its 19 trade weeks (68%) stayed inside +/-5%, where HOLD would have scored, against 10 of its 20 HOLD weeks (50%): if anything it traded the quieter weeks, though that gap is within chance at this n (Fisher p = 0.33). The move-size probability of section 2.7 was the same on its trade weeks and its HOLD weeks (0.35 and 0.36).
- Keeping only the journalled trades that fall inside the move-size gate of section 4.3 would have scored 64.1% for Brain v2 (always-HOLD 59.0%, 3 trades left) and 76.4% for the megacap rule (always-HOLD 75.8%, 1 trade left). Small n, and the gate was designed after these journals existed: an illustration, not a test.

### 2.6 Direction: what a wide search finds

Three passes, from loosest to strictest.

**(a) Every signal against the forward return** (`census.md` sections B-C). For each of 57 signals, two questions: "when?" (within one stock through time) and "which stock?" (across stocks in one week).

- "When?": 107 of 171 signal-horizon pairs survive a false-discovery correction, and **every one is contrarian**. After a stock has fallen far below its averages, or when the VIX is high, the next week and month are better than usual. Examples at 1 week: SPY distance from its 200-day average -0.073, VIX level +0.061, 3-month return -0.056, distance from the 200-day average -0.054, RSI(14) -0.043. Same sign in all three eras; the size halves after 2020 (mean |IC| 0.044 to 0.022).
- "Which stock?": only 4 of 153 survive (EPS surprise +0.015, sessions to earnings -0.013, dollar volume twice).
- The desk's hand-set weights lean the other way: they treat "above the 200-day average", "MACD positive", "new 20-day high" as bullish.

**(b) The same contrarian readings, ranked against the stock's own past only** (`contrarian_causal.md`). The first pass ranks each reading over the stock's whole history, which uses future data and flatters any price-level signal. With past-only ranking, buying when a reading is in the stock's lowest fifth so far and selling in its highest fifth:

| Reading (1 week) | BUY signals: rose | all weeks | SELL signals: fell | all weeks | mean signed return per trade [95% CI] |
|---|---:|---:|---:|---:|---|
| 3-month return | 57.0% | 54.8% | 47.1% | 45.2% | +0.24% [+0.03, +0.47] |
| distance from 52-week high | 56.1% | 54.8% | 45.9% | 45.2% | +0.24% [+0.03, +0.46] |
| distance from 200-day average | 56.3% | 54.8% | 46.6% | 45.2% | +0.18% [-0.00, +0.42] |
| RSI(14) | 56.2% | 54.8% | 45.8% | 45.2% | +0.15% [-0.04, +0.37] |
| 1-week return | 56.0% | 54.8% | 45.2% | 45.2% | +0.07% [-0.15, +0.28] |
| VIX level (high = buy) | 57.9% | 54.8% | 46.3% | 45.2% | +0.27% [-0.03, +0.57] |

The sign survives; the size is one to three points on the hit rate. The sell side does not pay: stocks still rose on average after every "sell" reading (+0.06% to +0.44% the next week). At one month the same rule earns +0.2% to +0.9% per trade and five of ten intervals clear zero.

**(c) A model given everything at once, predicting years it never saw** (`ml.md`). LightGBM, fixed settings, 55 features, one model per test year 2016-2026:

| Out-of-sample set (1 week) | n | direction AUC | accuracy, all rows | always-up | most confident 10% vs always-up on the same rows |
|---|---:|---:|---:|---:|---|
| all 244 stocks, 2016-2026 | 126,226 | 0.519 | 52.7% | 54.2% | 58.8% vs 59% |
| 2024-2026 | 36,877 | 0.551 | 53.7% | 52.3% | 65.8% vs 62% |
| 11 desk tickers, 2016-2026 | 5,730 | 0.528 | 53.2% | 56.1% | 61.1% vs 58% |
| 24 Part L tickers, 2025-09 to 2026-11 | 1,536 | 0.499 | 50.3% | 50.2% | 45.5% vs 53% |

Its confident calls are right about as often as "always up" on the same rows. Its score has no stock-picking value (weekly rank IC +0.003; top tenth minus bottom tenth -0.42% per week).

**Named setups as base rates** (`census.md` section D, 40 stock setups and 4 market setups, discovery 2010-2019 against holdout 2020-2026). No setup shows an edge of the same sign with |t| of 2 or more in both halves.

| Setup | rose next week, 2010-19 (base 56%) | rose next week, 2020-26 (base 53%) |
|---|---:|---:|
| RSI(14) below 30 | 64% | 56% |
| Close below lower Bollinger band | 62% | 53% |
| Down 10% or more in the last week | 63% | 51% |
| Golden-cross state | 56% | 52% |
| MACD histogram positive | 55% | 53% |
| New 20-day high | 55% | 53% |
| SPY down 5% or more in the last week | 83% | 60% |

The classic oversold setups worked before 2020 and have mostly faded since. The classic bullish setups never differed from the base rate. This matches the published record: weekly reversal was 0.86% to 1.24% per week for losers in 1962-1986, had fallen to 0.04% per day in the largest stocks by 1995, and is about zero at one month in the low-turnover half of the 500 largest stocks (Lehmann 1990; Khandani & Lo 2007; Medhat & Schmeling 2022).

The repo's own analog engine ("find the 30 most similar past windows") gave the same answer earlier: pooled rank IC +0.031 [-0.011, +0.075] on 2,052 weekly forecasts, and its strong signals were right 48.8% of the time against 55.4% for always-up (`reports/analog/summary.md`).

**Reading.** From price, volume, earnings and analyst data alone, next-week direction in liquid large caps carries a small contrarian tilt (one to three points of hit rate, long side only) and nothing else that survives a holdout.

### 2.7 Move size is predictable, and the desk does not act on it

Same walk-forward model, other targets (`ml.md`):

| Out-of-sample set | big-move AUC, 1 week | big moves in the top / bottom tenth of predicted size | base rate | big-move AUC, 1 month |
|---|---:|---|---:|---:|
| all 244 stocks, 2016-2026 | 0.786 | 62% / 3% | 23% | 0.765 |
| 2016-2019 | 0.787 | 50% / 2% | 16% | 0.767 |
| 2020-2023 | 0.761 | 61% / 4% | 27% | 0.742 |
| 2024-2026 | 0.784 | 65% / 3% | 28% | 0.754 |
| 11 desk tickers, 2016-2026 | 0.759 | 58% / 4% | 26% | 0.736 |

It holds in every era. On the desk's own journalled rows, all predicted by a model trained through 2025, the AUC is 0.66 (legacy), 0.76 (Brain v2) and 0.74 (megacap rule).

Simple readings carry much of it (`census.md` sections D-E, share of weeks moving more than 5%, 2020-2026, base 27%):

| Condition | big move next week |
|---|---:|
| down 20% or more in the last month | 62% |
| down 10% or more in the last week | 56% |
| earnings due within 5 sessions | 49% |
| 30% or more below the 52-week high | 50% |
| VIX above 30 | 43% |
| within 2% of the 52-week high | 14% |

Over the whole sample, earnings weeks see a move beyond 5% in 41% of cases against 20% otherwise. The earnings date is not in the debate prompt.

**What a size forecast is worth on the desk metric.** A trade beats HOLD in expectation when (direction accuracy) x P(move reaches the band) exceeds 1 - P(big move). Using the model's probabilities with an assumed direction accuracy of 0.55 gives a gate (out of sample, 2016-2026):

| Group (1 week) | gate open | HOLD right, gate closed | HOLD right, gate open | weeks moving at least 2%, gate open |
|---|---:|---:|---:|---:|
| all 244 stocks | 9.7% of weeks | 80.6% | 38.9% | 83.7% |
| 7 megacaps | 5.0% | 81.7% | 45.7% | 78.4% |
| SMCI, RKLB, CRWD, AMZN | 24.6% | 66.2% | 41.8% | 80.4% |
| 11 desk tickers, 2024-2026 | 17.4% | 75.3% | 37.5% | 82.8% |

For megacaps the gate opens on about one week in twenty: under flat 2% and 5% bands a one-week megacap decision is HOLD almost by construction, and the debate spent on it cannot change the score.

Inside the gate HOLD is right under 40% of the time and four weeks in five move by 2% or more. The direction accuracy needed there to beat HOLD is about 46%. Outside the gate HOLD is right four times in five and a trade needs to be right about the direction **and** lucky about the size.

**Where the size skill comes from** (`desk_scorecard.md` section 5). One AUC hides two questions: which stocks move, and which weeks of one stock move.

| Predictor (1 week, out of sample) | pooled AUC | within one stock through time | across stocks in one week |
|---|---:|---:|---:|
| model | 0.786 | 0.694 | 0.792 |
| ATR% | 0.764 | 0.649 | 0.759 |
| 60-session sd of weekly returns | 0.743 | 0.611 | 0.749 |
| the stock's own past big-move rate (no timing by construction) | 0.716 | 0.497 | 0.743 |

Knowing only that a stock is a volatile one already gives 0.72. The model adds timing inside one stock worth 0.69 (0.65 at one month). So the gate is partly a statement about the ticker and partly about the week.

**The gate on the desk's own window** (`desk_scorecard.md` section 6; 2026-06-01 to 2026-11-30, model trained through 2025):

| Rows | n | gate open | HOLD right, gate closed | HOLD right, gate open | model's mean chance of a move beyond 5% | realised |
|---|---:|---:|---:|---:|---:|---:|
| all 244 stocks | 6,588 | 14% | 74% | 38% | 31% | 31% |
| SMCI, RKLB, CRWD, AMZN | 108 | 51% | 53% | 35% | 51% | 56% |
| SMCI | 27 | 89% | 33% | 29% | 64% | 70% |
| RKLB | 27 | 89% | 33% | 46% | 64% | 56% |
| CRWD | 27 | 26% | 25% | 14% | 51% | 78% |
| AMZN | 27 | 0% | 78% | n/a | 25% | 22% |

- Over the whole universe the gate held up in a year the model had not seen.
- **On the desk's four tickers it was much weaker, and one stock is the reason.** CRWD moved more than 5% in 78% of its weeks. The model expected 51%, the largest miss of all 244 tickers, and kept the gate closed on 20 of 27 weeks. A gate fitted on the whole universe can be wrong about one stock for half a year: per ticker over 27 weeks the predicted big-move rate misses by 8.5 points (one standard deviation), and 4 of 244 tickers were under-predicted by 20 points or more (CRWD, NVDA, PANW, ADBE).
- **The committee convened every week, the gate would not have.** Brain v2 spent 372,266 tokens on 26 AMZN decisions and made 12 trades; the gate was open on none of those weeks, and the arm scored 54% there against 77% for always-HOLD. Of all journalled tokens, 48% (legacy, 1.64M) and 88% (Brain v2, 0.56M) went to weeks the gate would have closed. On CRWD's gate-closed weeks neither the desk nor always-HOLD scored (21-25%).

**What the desk believes about size today** (`desk_scorecard.md` sections 3 and 3b). The pipeline has one size reading. `argos/nodes/forecast.py` gives the PM a p10-p90 band: expected return plus or minus 1.2 x ATR% x sqrt(sessions). Nothing decides on it: the debaters never see it, and the edge gate that reads it is an LLM prompt that was off in these runs. It is also about a third too wide. On the whole panel it holds 90% of one-week and one-month outcomes against a nominal 80% (a multiplier of about 0.9 would hold 80%), so it implies a 33% chance of a move beyond 5% where 21% happened. For AMZN in the journals it implied 47% and 23% happened (n = 26, preliminary); at one month it held 96% of the journalled outcomes.

The PM's own zone probabilities sit between that band and the truth (Brain v2 journals carry them; n = 35, preliminary). For AMZN the PM put the chance of a move beyond 5% at 36% on average. It happened in 21% of those weeks; the model said 23%. The PM gave "stays inside 2%" a 26% chance; it happened 42% of the time (model 39%). Across both tickers the PM's size probabilities rank the big-move weeks with AUC 0.65 against the model's 0.74, and a Brier score of 0.222 against 0.196 (a constant base rate scores 0.233). The PM overstates how much a megacap moves, in the same direction as the band it is shown, and `zone_bayes` then acts on those numbers.

**How much of this needs a model?** For ranking weeks by size, little. For acting on the ranking, the model is what makes the difference (`gate_path_check.md`, last two tables).

| Gate (1 week, out of sample) | gate open | HOLD right, gate closed | HOLD right, gate open | rule minus always-HOLD, with the model's direction inside the gate [95% CI] |
|---|---:|---:|---:|---|
| the model's gate | 9.7% | 80.6% | 38.9% | +0.72 points [+0.19, +1.31] |
| sd-only gate, no model (the stock's typical weekly move is above about 8.4%) | 12.0% | 81.1% | 43.6% | -0.09 [-0.66, +0.44] |
| sd-only gate, or earnings due within 5 sessions | 18.9% | 83.0% | 48.9% | -1.40 [-1.97, -0.81] |
| earnings due within 5 sessions only | 7.7% | 78.4% | 55.2% | -1.15 [-1.40, -0.87] |

- ATR% alone reaches AUC 0.764 and the 60-session standard deviation 0.743, against the model's 0.786. The gap looks small and is not. Inside the sd-only gate HOLD is still right 43.6% of the time, the direction accuracy needed to beat it rises from 46% to 54%, and no fixed direction rule gets there.
- **An earnings week is not a reason to trade.** It doubles the chance of a move beyond 5% (45% against 22%), but HOLD is still right 55% of the time and the direction is a coin flip. Trading every earnings week loses 1.2 points to always-HOLD at one week and about 10 at one month.
- The no-model gate is still a sound committee gate: on the weeks it keeps closed, HOLD is right 81-83% of the time. It says when not to convene. It does not say when a blind trade pays.
- Inside the model's gate the direction rule matters less than the gate itself: "against the 3-month move" scores +0.68 [+0.24, +1.27] and always-BUY +0.48 [-0.02, +1.07] at one week (+1.05 and +0.84 at one month), against +0.72 and +1.07 for the model's own direction.

**Inside the gate, abstaining is the costly choice** (`reports/signal_census/gate_direction.md`, gated weeks only, out of sample 2016-2026, six fixed direction rules):

| Direction rule on gated weeks | 1 week (12,190 weeks; HOLD right 38.9%): direction right | scored correct minus HOLD | 1 month (11,232 weeks; HOLD right 34.6%): direction right | scored correct minus HOLD |
|---|---:|---|---:|---|
| always BUY | 51.9% | +5.0 points [-0.6, +10.6] | 51.2% | +9.4 [+3.9, +15.6] |
| always SELL | 47.7% | +0.9 [-4.5, +6.8] | 48.6% | +6.5 [+0.1, +11.8] |
| reversal: against last week's move | 51.2% | +4.3 [-0.2, +9.6] | 51.2% | +9.0 [+5.9, +12.3] |
| momentum: with last month's move | 47.2% | +0.3 [-4.8, +5.5] | 48.4% | +6.1 [+1.8, +10.1] |
| trend: BUY above the 200-day average | 46.2% | -0.4 [-4.8, +4.7] | 47.7% | +5.8 [+0.8, +10.1] |
| the model's own direction | 54.6% | +7.5 [+1.8, +13.6] | 54.4% | +11.9 [+7.0, +17.2] |

- At one month every rule beats HOLD inside the gate, even always-SELL: when a move beyond 10% is likely, sitting out is scored wrong two times in three.
- The walk-forward model's own direction call is right about 54.5% of the time on gated weeks and beats HOLD there by 7.5 points at one week and 11.9 at one month. By era at one week: +12.6 (2016-19), +2.0 (2020-23), +13.7 (2024-26).
- Trend-following and momentum are the worst rules inside the gate at one week. The desk's technical weights are of that kind.
- **With the desk's stops the advantage shrinks** (`gate_path_check.md`; the path label counts a stop touched before the target as a failed trade). On gated weeks a long hits the 3% stop before the 5% target 58% of the time, a short 67%. The model's direction then beats HOLD by +4.6 points at one week [-1.0, +9.9] instead of +7.4, and by +6.3 at one month [+2.6, +10.6] instead of +11.9 (this script labels on the unadjusted close, hence +7.4 here against +7.5 in the table). Always-SELL falls to -7.1 at one week. A fixed 3% stop is inside one day's noise for a stock whose weekly standard deviation is above 8%.
- Money and the metric disagree: always-BUY has the best mean signed return inside the gate (+1.26% a week [+0.05, +2.33], flattered by the survivor universe) while the model's direction earns +0.59% [-0.47, +1.58]. Its SELL calls are right more often than not and still lose on average, because the misses are large rallies.

**The zero-token rule this adds up to** (`reports/signal_census/gate_path_check.md`): HOLD outside the gate; inside it, trade the larger of the model's own up and down probabilities. No LLM, no Kronos. Rule minus always-HOLD over all weeks, out of sample:

| Out-of-sample set | trades | direction right on trades (1w / 1m) | 1 week, close label | 1 week, with the desk's stops | 1 month, close label | 1 month, with the desk's stops |
|---|---:|---:|---|---|---|---|
| all 244 stocks, 2016-2026 | 10% of weeks | 54.6% / 54.4% | +0.7 points [+0.2, +1.3] | +0.4 [-0.1, +1.0] | +1.1 [+0.6, +1.6] | +0.6 [+0.2, +1.0] |
| 11 desk tickers, 2016-2026 | 11% | 56.0% / 57.6% | +0.2 [-0.8, +1.1] | +0.0 [-0.9, +0.9] | +1.2 [+0.3, +2.1] | +0.6 [-0.1, +1.4] |
| 11 desk tickers, 2024-2026 | 17% | 58.8% / 58.3% | +2.2 [+0.2, +4.4] | +0.5 [-1.3, +2.6] | +3.3 [+1.2, +5.7] | +1.6 [-0.2, +3.6] |
| SMCI, RKLB, CRWD, AMZN, 2016-2026 | 25% | 53.7% / 58.1% | +0.3 [-1.5, +2.1] | -0.2 [-1.9, +1.5] | +4.2 [+1.4, +6.7] | +2.3 [+0.1, +4.5] |
| 24 Part L tickers, 2025-09 onward | 12% | 55.8% / 59.0% | +0.6 [-1.7, +2.6] | +0.3 [-1.6, +2.0] | +1.8 [-0.1, +4.1] | +0.3 [-1.3, +2.3] |

- This is the first policy in the project that beats always-HOLD on the desk metric out of sample with an interval clear of zero: about +0.7 points at one week and +1.1 at one month on the full panel, and +3 to +4 at one month on the desk's own volatile names.
- It is small, and the desk's flat stops take away about half of it. At one week on the desk's tickers it is not distinguishable from always-HOLD over the full period.
- By test year it is ahead of always-HOLD in 10 of 11 years at one week (2022: -2.1 points, when it bought into a falling market) and in all 11 at one month (+0.1 to +2.4).
- The 0.55 in the gate is not a tuned number. With 0.45 to 0.60 in its place the result stays between +0.6 and +0.7 points at one week and between +0.9 and +1.1 at one month, every interval clear of zero; at 0.65 and 0.70 the one-week interval reaches zero.
- The literature expects this shape: volatility is forecastable where direction is not (Cont 2001; Andersen & Bollerslev 1998).

**Against what the desk actually did, on the same rows** (`desk_scorecard.md` section 2; the 2026 predictions come from a model trained through 2025):

| Rows | n | the desk as journalled | the zero-token rule | always-HOLD | rule minus the desk, points [95% CI] | rule's trades that went the right way |
|---|---:|---:|---:|---:|---|---|
| Legacy desk (SMCI, RKLB, CRWD, AMZN) | 104 | 41.3% | 49.0% | 41.3% | +7.7 [-4.8, +20.2] | 31 of 55 |
| Brain v2 (CRWD, AMZN) | 39 | 48.7% | 59.0% | 59.0% | +10.3 [-7.9, +28.6] | 1 of 5 |
| Kronos-tier rule (7 megacaps) | 182 | 69.8% | 74.7% | 75.8% | +4.9 [-2.7, +12.1] | 1 of 6 |
| all 325 journalled decisions | 325 | 58.2% | 64.6% | | +6.5 [+0.0, +13.3] | |

Every point estimate favours the rule and no single arm's interval clears zero. On the megacap and Brain v2 rows the whole gain comes from holding; on the legacy rows it comes from trading. The gate was designed after these journals existed, so this is an illustration and not a test (preliminary).

### 2.8 Kronos: the one direction lead did not survive its confirmatory test

**Exploratory lead** (`reports/signal_census/kronos_ic.md`, 286 forecasts, 11 tickers, weekly 2026-06-01 to 2026-11-23, found after the Kronos-tier rule had failed on the desk metric):

- Rank correlation between the forecast and the realised next-week return: +0.238 [+0.081, +0.377]. Positive in 10 of 11 tickers; +0.227 after removing ticker and date means.
- Most bullish fifth of forecasts: mean next week +2.71%, 63% rose. The other four fifths: -0.23% to -2.83%.
- Kronos is mostly a mean-reversion reader (rank correlation with RSI(14) -0.60), yet it keeps a partial correlation of +0.188 after RSI, the 20-day z-score, the distance from the 64-bar mean and the 5-day return are removed. Those four add nothing once Kronos is known.
- On the desk metric the same forecasts still lose to HOLD (57% against 63%), for the reason in 2.4.

Two warnings fixed before the test: the lead comes from one 26-week window in which these tickers fell 10.8%, and the Kronos paper itself reports a rank IC of only 0.05 to 0.06 on NASDAQ stocks and no hit rate or US backtest (Shi et al. 2025, Table 16). The one independent test found, on index futures, saw nothing beyond a no-change forecast.

**Confirmatory test, Part L** (pre-registered in `docs/plan/2026-12-08_decision_autopsy_plan.md` before any forecast was made): 24 tickers (the 11 above plus 13 never run, taken by rule from the S&P 100 list) on 39 new weekly dates, 2025-09-01 to 2026-05-25, a rising market. Primary statistic: the same pooled rank correlation, 95% CI from 2,000 date resamples. Success = lower bound above 0.

**Result: negative** (`reports/kronos_rank/summary.md`; 936 forecasts, 24 tickers, 39 weekly dates, mean next-week return +0.63%; zero tokens).

| Statistic on the new dates | Value [95% CI] |
|---|---|
| **Primary: pooled rank correlation, forecast against next-week return** | **-0.051 [-0.147, +0.052]. Success (lower bound above 0): not met** |
| the 11 tickers of the exploratory set, new dates | +0.001 [-0.140, +0.135] |
| the 13 new tickers | -0.097 [-0.204, +0.008] |
| ranking stocks within one week (mean per-date rank IC) | -0.027 (t = -0.64; positive on 41% of 39 dates) |
| after removing ticker and date means | +0.012 [-0.083, +0.107] |
| most bullish fifth minus most bearish fifth, next-week return | -0.56 points [-2.48, +1.17] |
| fixed rule (long if z >= +0.5, short if z <= -0.5): direction right | 246 of 469 = 52.5% [47.6, 57.1]; mean signed return -0.26% per trade [-1.15, +0.53] |
| against the next-month return | +0.024 [-0.071, +0.121] |
| after removing RSI, the 20-day z-score, the distance from the 64-bar mean and the 5-day return | -0.053 |
| desk metric: the fixed rule against always-HOLD | 51% against 72% |

- **The lead did not replicate.** On the same 11 tickers, new dates give a rank correlation of zero.
- Kronos was bearish on 59% of its forecasts in a window where SPY rose 19.5%, and its most bearish fifth had the best next week (+1.14%). It still reads like a mean-reversion indicator (rank correlation with an oversold RSI +0.68), and mean reversion did not pay in this window.
- 8 of the 936 forecasts (12 of all 1,274) were built from 2 to 4 samples because the tunnel dropped calls. Without those 8 the result is -0.050 [-0.147, +0.052].
- **Kronos as the direction inside the gate (addendum G, exploratory): null.** The gate opened on 89 of the 936 rows. Kronos's sign was right on 47% of those trades and the policy scored +0.3 points over always-HOLD [-1.8, +2.5]. On the same 89 rows the walk-forward model's own direction was right on 58% (+0.6 [-1.4, +2.7]) and always-BUY on 55% (+0.5 [-1.5, +2.7]). Kronos beat none of its three controls.
- **The lead's own window, unseen tickers (W1-new, secondary): nothing.** On the 13 new tickers over June-November 2026 (338 forecasts) the rank correlation is -0.027 [-0.162, +0.098], and the fixed rule was right on 81 of 183 trades (44%). So the +0.24 belonged to those 11 tickers in that window, not to the window. Addendum G there: +0.0 points over always-HOLD [-3.3, +3.3] on 42 trades.

**Reading, as fixed before the test.** The June-November 2026 result was specific to that window (and, by the W1-new check, to those 11 tickers). This is a negative result. Kronos stays a low-weight hint and the desk is not rebuilt around it.

**Sampling noise.** Each forecast is the mean of 5 sampled paths. From the journalled spread across paths, at most 18% of the forecast's variance is sampling noise (reliability 0.82). Twenty samples would raise that to 0.95 and the attainable rank correlation by a factor of about 1.07. A modest gain for 4 times the calls, and not worth buying for a signal that did not replicate.

### 2.9 P/E, earnings and analyst changes

**P/E** (`valuation.md`; trailing-twelve-month EPS known at the as-of close, 180,613 stock-weeks). The debaters see one bare P/E number. Two different questions give two different answers:

| Question | 3 months | 12 months |
|---|---|---|
| Do cheaper stocks beat dearer stocks? (cross-section IC) | -0.034 (t = -1.4) | -0.078 (t = -1.6); negative 2010-2020, positive 2021-2026 |
| Does a stock do better when it is cheap against its own past? (past-only ranking, cheapest fifth minus dearest fifth) | +2.3 points [+0.5, +3.9]; +2.1 in both halves | +4.2 [-2.8, +10.3]; +7.1 then +0.4 |

A low P/E against other stocks said nothing in this universe. A low P/E against the stock's own history was followed by a better three months, in both halves of the sample, with a lower hit rate (61% rose against 63%) and a higher mean (+6.8% against +4.5%). It is a slow signal with no one-week reading. EPS growth year on year shows nothing at either horizon.

**Earnings** (`census.md` section E). The date matters for size (2.7). Direction after the report does not persist: stocks with the best earnings-day reaction against the worst differ by -0.05 points the next week [-0.32, +0.20] in 2010-2019 and -0.03 [-0.61, +0.59] in 2020-2026. Published work agrees that post-earnings drift is gone for all but microcaps since 2006 (Martineau 2022).

**Analyst changes** (Yahoo history, mostly 2020 onward). Upgrades minus downgrades over the next week: -0.14 points [-0.32, +0.07]. Targets raised against cut: -0.23 [-0.51, +0.08]. Nothing. Published work: revision drift is not different from zero in 2003-2010 (Altinkilic, Hansen & Ye 2016).

### 2.10 Ownership: insiders, large holders, politicians

Not testable on this panel: free point-in-time history is not available from Yahoo. What Yahoo returns today, checked for three desk tickers:

| Ticker | insider rows available | period covered | open-market purchases | sales |
|---|---:|---|---:|---:|
| AMZN | 150 | 2025-05 to 2026-12 | 0 | 81 |
| CRWD | 150 | 2026-04 to 2026-12 | 0 | 132 |
| SMCI | 133 | 2025-02 to 2026-11 | 1 | 19 |

Holders: the top 10 institutions at the latest quarter only, no history.

What the primary sources say (`docs/research/2026-12-11_signal_literature.md`):

| Evidence | Published effect | Horizon and lag | Reading for a 1-week desk |
|---|---|---|---|
| Insider purchases (SEC Form 4) | opportunistic buys minus sells 82 basis points per month value-weighted, 1986-2007; routine trades zero; sales carry no information (Cohen, Malloy & Pomorski 2012; Jeng et al. 2003) | about one sixth of the effect in the first 5 days, three quarters within 6 months; filed within 2 days | real but slow, and no evidence after 2007 was found. On megacaps the event almost never happens (table above) |
| Famous holders (Form 13F) | a Berkshire copy formed after disclosure beat the S&P 500 by 10.75% a year, 1976-2006; a hedge-fund copy by 3.8% a year, 2004-2019 | quarters to years; disclosed up to 45 days after quarter end | "Buffett bought it" is months old by the time it is public. Context for a 3-month view, not a 1-week signal |
| Congressional trades | purchases beat the market by 55-85 basis points a month before 2002 | disclosed up to 45 days late | did not repeat: no outperformance in 2004-2008 or 2012-2020, and House purchases lagged by 26 basis points at 6 months (Eggers & Hainmueller 2013; Belmont et al. 2022) |

### 2.11 News

- In the journals the sentiment analyst's signal tracks the past week (+0.46) and is negatively related to the next (-0.23, p = 0.02, n = 104).
- Published work: large stocks absorb news within one day (Ke, Kelly & Xiu 2019). A GPT-4 headline strategy has a value-weighted Sharpe ratio of 0.56 before costs and -0.40 at 5 basis points, and its Sharpe ratio fell from 6.5 in late 2021 to 1.2 in early 2024 (Lopez-Lira & Tang).
- A weekly desk that reads headlines is reading information already in the price. What news can still supply is the **calendar of known events** (earnings date, product event, court ruling), which feeds the size forecast, not the direction.

---

## 3. Root causes, ranked by how much they cost

1. **Nothing in the pipeline decides on move size.** The metric, the PM's zone probabilities and the abstention decision all turn on size. The desk asks only "which way?", and the one size reading it has (the band printed for the PM) is a third too wide. Result: 102 HOLDs in a window where 59% of weeks moved more than 5%; Brain v2 trading half its weeks with trades placed no better than chance.
2. **The main evidence family has no forward information.** Technical indicators are named as strongest evidence in 50-87% of debates and their verdict has a rank correlation of -0.016 with the next week.
3. **The hand-set technical weights point the wrong way.** Whatever small tilt exists is contrarian; the weights are trend-following.
4. **The debaters are never shown a base rate.** Nothing in the prompt says how often a setup was followed by a rise. An LLM cannot know that "MACD positive" means 53% against a base of 53%.
5. **Evidence is not routed by horizon.** P/E against own history has a three-month reading and none at one week. Ownership acts over months. Both are either absent or shown as a bare number.
6. **Soft accuracy over all weeks hides trade quality.** Brain v2's 12-of-19 on direction was invisible under a headline of 48.7% against 59.0%.
7. **Stops are fixed while the names worth trading are the volatile ones.** On gated weeks a long is stopped out before its target 58% of the time. The profile declares a `vol_scaled` block, but no code reads it: every run uses the flat stops.
8. **The freshness defect.** Costs reproducibility, not accuracy.
9. **Kronos is trusted as a direction signal.** It is the largest term in the desk's own one-week forecast (`argos/nodes/forecast.py:164`, 0.6 log-odds per forecast point), the centre of the band the PM sees, and the trigger of the tier rule. Its rank information did not replicate on 936 new forecasts.

---

## 4. Proposed changes

Sections 4.1 to 4.8 are the design as written before any code. Section 4.0 records what was built from it.

### 4.0 Implementation status (2026-12-11)

Every switch defaults to the earlier behaviour. With none of them set, the debater, judge and PM prompts are byte-identical to before (frozen by hash in `tests/test_debate_protocol.py` and checked against 36 journalled PM prompts). The exceptions are two fixes that are always on: the freshness fix (4.1) and the EDGAR fix below. Test suite: 309 passed; the two tests in `tests/test_integrity.py` that depend on the model routing in `.env` fail as they did before any of this work.

| Change | Switch (default first) | Main code | Tests | Zero-token check on real data |
|---|---|---|---|---|
| 4.1 Freshness | none, a fix (always on) | `argos/indicators/freshness.py`, `engine.py` | `test_signal_freshness.py` | 4,601 stock-weeks, 15 desk tickers, 2021-2026: the verdict differs from the freshness-off score on 1,840 (40.0%). Neither predicts the next week: rank correlation -0.005 [-0.036, +0.025] fixed, +0.000 [-0.042, +0.042] off; bullish calls rose 53% against 53% for all weeks (`reports/signal_census/freshness_fix.md`) |
| 4.2 Scorecard | none, reporting | `argos/eval/desk_metric.py` (`scorecard`, `scorecard_md`); `desk_scorecard.py`, `replay_decision.py` | `test_desk_metric.py` | reproduces the hand-computed numbers of section 2.5 for the three journalled arms (asserted in the script) |
| 4.3 Move size | `COMMITTEE_GATE=legacy\|move_size`, `PM_ZONE_PRIOR=none\|move_size`, `FORECAST_BAND=legacy\|calibrated` | `argos/learn/move_size.py`; `nodes/pregate.py`, `portfolio_manager.py`, `forecast.py`; `journal.py` | `test_move_size.py`, `test_desk_arms.py` | the desk's look-up gives the same forecast and gate as the reports for every journalled decision and all 126,226 rows (asserted in `desk_scorecard.py` and `gate_path_check.py`; both reports byte-identical). The forecast and `hold_kind` (calm or no_view) are journalled on every decision whatever the switches say |
| 4.4 Evidence card | `DEBATE_EVIDENCE=legacy\|card` | `argos/learn/base_rates.py`; `nodes/debate.py` | `test_base_rates.py`, `test_debate_protocol.py` | same conditions and counts as the prototype (18 of 18 rows, SMCI 2026-06-15); the bull's prompt is 90% of the legacy length on 38 Brain v2 decisions |
| 4.5 Kronos as a hint | `BRAIN_KRONOS=legacy\|tier\|hint` | `desk_arms.py` (`read_kronos`, `kronos_logodds`, `kronos_text`); `forecast.py`, `ensemble/sources.py`, `technicals.py`, PM, debate | `test_brain_arms.py`, `test_desk_arms.py` | 38 journalled Brain v2 decisions with a Kronos tier: replaying the tier reproduces all 38 journalled one-week probabilities. Under the hint the centre of the PM's one-week band moves from 3.75% away from zero on average to 0; the one-week probability barely moves (mean distance from 0.5: 0.077 to 0.070) because the existing blend already shrinks it. By construction a STRONG reading alone can no longer flip the technical verdict or the one-week direction (unit-tested) |
| 4.6 Technical analyst | not implemented (optional); `DROP_ANALYST=technicals` already exists for its ablation | | | |
| 4.7 Slow evidence | inside `DEBATE_EVIDENCE=card`: lines V1 and I1, on 1-month decisions only | `base_rates.py` (`own_valuation`, `slow_evidence`); `argos/data/edgar.py` (`insider_activity`) | `test_base_rates.py`, `test_edgar_insiders.py` | the own-history rank equals the valuation study's on 27 of 27 real rows, and `valuation.md` is byte-identical through the shared function. Insider filings in the 90 days before 2026-07-13: no open-market purchases on AMZN, CRWD or SMCI; sales 37 (6 insiders), 1,223 transactions (8 insiders), none |
| 4.8 The debate's job | `DEBATE_PROMPT_SET=legacy\|symmetric\|override` | `prompts/advocate_override.md`; `schemas.py` (`CitedDebateArgument`); `debate.py`, `judge.py`; `base_rates.cited_support` | `test_debate_protocol.py` | override prompts built for real journalled decisions; each turn is journalled with `evidence_ids` and `support` (which ids exist, how far each cited line leans against its base rate, unsupported if none) |
| 4.3b Stop scaled to the stock | not implemented: needs your decision (it changes the path label) | | | |

What the code does, in plain terms:

- **Committee gate.** With `COMMITTEE_GATE=move_size` the pre-gate looks up the move-size forecast and, when a big move is unlikely, ends the run in a HOLD labelled `calm` before any analyst is called (zero tokens). No forecast for the stock, an open position or a forced run convenes the committee as before.
- **PM starting point.** With `PM_BANDS=default_swing` and `PM_ZONE_PRIOR=move_size`, the PM is shown the measured five-zone probabilities and told to move them only for evidence the model cannot see.
- **Evidence card.** The debaters get, in place of the indicator dump: the indicator values as one line describing today; what followed each condition that is true today, on this stock and on all stocks, next to the base rate (only outcomes known on the date); the move-size probabilities (M1); the next earnings date (D1); Kronos as a size against the stock's normal move, with only the parts of its record that were known on the date (K1). On 1-month decisions, valuation against the stock's own past (V1) and insider purchases from Form 4 with the published effect and its limits (I1).
- **Kronos as a hint.** A STRONG reading counts as a hint (score 0.5), Kronos adds at most 0.2 log-odds to any forecast probability (hand-tuned and ensemble alike), never sets the centre of a band, and the PM and the debaters see its record instead of "treat it as a primary directional input".
- **The debate's job.** Each side answers "is there a cited reason to move the measured probabilities toward my side?", lists the ids it relies on, and is told that a condition line counts only if it differs from its base rate. Each turn's cited lines are scored after the fact; the judge sees how far each side's cited lines lean and is told to prefer the side whose lines actually lean, or to call a tie.

Found and fixed on the way:

- **The EDGAR reader never read a Form 4 for most companies.** It asked every filing for `primary_doc.xml`; Amazon's filings (and most others) name the file `wk-form4_<n>.xml`, so every request failed with 404 and the reader returned nothing, silently. It now takes the file name from SEC's own filing index, and a filing that cannot be read is counted and shown instead of being taken as "no trade". This also changes the live Form 4 trigger (`argos/triggers/fundamental.py`), which had been silently empty for such filers and will now see their insider filings.

Prediction against outcome, for the one change measured end to end: section 5 predicted that the freshness fix would change the technical verdict in about a quarter of decisions with no change in accuracy. Against the freshness-off score it changed 40% of verdicts (the 34-of-143 figure compared the muted journals with clean scores, a different baseline), and accuracy did not change.

Consequences for earlier work:

- Journals written before the freshness fix are not comparable with new ones on the technical verdict.
- `reports/replay_decision/rklb_kbase/summary.md` was regenerated with the scorecard; its 1-month table moved from 23 to 24 decisions because one more outcome had matured. The 1-day and 1-week rows are unchanged.
- `scripts/diagnostics/signal_census.py` and `valuation_check.py` now use the desk's own setup and valuation functions; their reports are unchanged.

### 4.0b First LLM measurement: the card and the new job in replayed debates (C0, C3, C7)

**Question.** On the same 8 journalled debates, does the evidence card change what the bull and the bear argue from, and does the new job change how they and the judge behave?

**Setup.** `scripts/replay_debate.py --arm C0|C3|C7 --n-per-ticker 2`, run 2026-12-11: the A3 pilot's dates (NVDA, TSLA, ORCL, KO, two 2024 dates each), the journalled analyst outputs as evidence, one round, bull first, opponent's confidence shown, gpt-6-luna pinned for bull, bear and judge, LLM cache off. C0 is A3's protocol on gpt-6-luna (A3 itself was answered by gemini-3.5-flash). C3 is C0 plus `DEBATE_EVIDENCE=card`. C7 is C3 plus `DEBATE_PROMPT_SET=override`. 24 debates, 72 calls, no errors, 200,359 tokens (171,974 in, 28,385 out). **Preliminary: n = 8 per arm.**

| Per arm, 8 debates | C0 | C3 | C7 |
|---|---:|---:|---:|
| strongest evidence names a technical indicator (bull, bear) | 8, 6 | 6, 7 | 2, 0 |
| strongest evidence cites a card line or a measured rate (bull, bear) | 0, 0 | 5, 1 | 6, 1 |
| mean confidence (bull, bear) | 0.37, 0.30 | 0.32, 0.29 | 0.16, 0.12 |
| turns citing no valid line | | | 9 of 16 (all 8 bear turns) |
| judge: bull, bear, tie | 0, 2, 6 | 1, 2, 5 | 4, 0, 4 |

Paired on the same debates (bootstrap 95% intervals): with the card, bull confidence fell 0.054 [0.030, 0.074] and the judge picked the same side as C0 in 7 of 8. With the new job, bull confidence fell another 0.152 [0.095, 0.234] and bear confidence 0.165 [0.112, 0.220]; the judge picked the same side as C3 in 2 of 8. Sources: `reports/experiments/{C0,C3,C7}.md`, `C0_vs_C3.md`, `C3_vs_C7.md`, `evidence_C0_C3_C7.md`.

What it shows:

- **The model moved the debate more than either change did.** Same protocol, same 8 debates: bull confidence 0.63 on gemini-3.5-flash (A3) against 0.37 on gpt-6-luna (C0), a difference of 0.26 [0.20, 0.30]; the two judges picked the same side in 1 of 8 (`A3_vs_C0.md`). A protocol arm has to be read against a baseline on the same model.
- **With the card alone, only the bull used it.** The bull quoted a measured rate in 5 of 8 arguments (for example, on NVDA 60% of the 100 weeks with RSI above 70 rose, against 57% of all weeks). The bear did once, citing the move-size line; otherwise it argued from raw readings such as price below its 200-day average and a negative MACD, which the card's one-line description of today and the technical analyst's summary still show.
- **The new job moved both sides off raw indicators and halved their confidence, but the bear conceded every time.** All 8 bear turns cited nothing; the bull cited lines in 7 of 8. The judge then picked the bull 4 times, against 0 and 1 in C0 and C3.
- **The judge turned noise into verdicts.** The debaters cited only lines about the stock itself. On the eight cards, 3 of the 52 such lines lay two or more standard errors from their base rate, about what chance alone gives (2.4). Of the 22 the debaters cited, two lay about two standard errors out (2.1 on 80 cases, 2.0 on 194); they carried two of the bull picks. The other two picks rested on lines 0.9 and 0.7 standard errors out. The all-stock lines are the reverse: 26 of 52 clear two standard errors, at a median lean of 0.4 points, because they rest on tens of thousands of cases. On TSLA 2024-04-16 the bull's six cited lines leaned 1.2 points against it on average, and the judge still picked the bull, at 0.98 confidence, on its best single line. On that date the move-size line leaned 11 points toward a fall (fall past the band 44%, rise past it 33%); neither side cited it; the stock fell 7.9% over the next five sessions.
- On the three weeks where the move-size model put a big move at 40-52%, the stocks moved -6.8%, -7.9% and +5.1%; the C7 judge picked the bull on all three. Eight debates cannot measure accuracy; the weeks are shown so a reader can see them.

Prediction against outcome: change 4.4 was predicted to cut how often the strongest evidence is a technical indicator. With the card alone it did not (14 to 13 of 16 by the audit's patterns), though measured rates appeared in 6 of 16 arguments, 5 of them the bull's. With the new job it did (13 to 2 of 16). Whether confidence became better calibrated cannot be measured on 8 debates. Change 4.8 was "unknown"; it bought abstention by the debaters and a judge that rules on noise.

What to change before Part M (each behind a switch; none run):

1. **Mark noise on the card.** Print each line's lean against its base rate with a 95% interval, and flag a line whose interval includes zero or whose lean is too small to matter (the size to be fixed before the run). Tell the judge that a verdict resting only on flagged lines is a tie. If the judge followed that rule, the two bull picks resting on lines under one standard error would have been ties.
2. **Score the lean on what the desk is paid for, in both directions.** Use the share of weeks past the band up minus past the band down, against the base, instead of the share that rose, and print it signed for each side, so a bearish line reads as plainly as a bullish one. Treat the move-size line as the starting point, not as a line either side can cite for support.
3. **Find out whether the concession follows the order or the side.** C7 with the bear speaking first, same 8 debates: about 61k tokens. Then give the second speaker its own question before it checks the opponent's lines.
4. **Then rerun C0 and the revised C7 on 8 new debates** before any decision-level test, so the fixes are not tuned on the debates that motivated them.

### 4.0c Fixes 1 and 2 built; the order test and the new-debate test (C7B, D0, D8)

**Built (2026-12-11), behind `CARD_LEAN=rose|band` (default `rose`, the earlier behaviour):**

- Each card line carries the variance of its band lean (share of weeks past the band up minus past it down), computed with weeks as clusters because stocks move together within a week, and multiplied by 4 at one month because monthly outcomes of weekly rows overlap (`argos/learn/base_rates.py`: `band_lean`, `_clustered_var`).
- Under `band` the card prints, for each line, its lean for a buy and for a sell against the base-rate line of the same place, a 95% margin, and one of: counts, within noise, too small. A line counts only beyond its margin and at least 5 points. The 5 points were fixed before any band arm was run. The share that rose and the mean move are no longer shown.
- The move-size line M1 is marked as the starting point and is not scored as support. Rule 2 of the override prompt is replaced by one that says only a line marked "counts" is a reason (`LEAN_RULE` in `argos/nodes/debate.py`; the original text is kept for `rose`).
- The judge is shown, for each cited line, its lean, margin and whether it counts for or against the argument. It is told to rule only on lines that count, and to answer 'tie' when neither side has one (`argos/nodes/judge.py`).
- Tests: 11 written first and seen to fail (9 new, 2 updated); full suite 319 passed, with the same two `tests/test_integrity.py` failures as before. All 72 journalled prompts of C0, C3 and C7 rebuild byte-identical with the default switch.
- New replay arms: C7B is C7 with the bear speaking first, on C7's 8 debates. D0 (C0's set-up) and D8 (C7 plus `CARD_LEAN=band`) run on 8 new debates: the next two per ticker in the same seeded order, none of them among C0-C7's.

**Stated before any result was read:**

- C7B against C7: if the concession follows the speaking order, the bull (now second) cites nothing and the bear cites lines; if it follows the side, the bear still cites nothing.
- D8: the fix works if every side the judge picks rests on a line that counts for that side, and if the bear cites a line that counts for a sell where the card has one. With margins of 6 to 19 points on the stock's own lines, most D8 verdicts should be ties.

**Results** (run 2026-12-11; 24 debates, 72 calls, no errors, 192,855 tokens, every call answered by gpt-6-luna). **Preliminary: n = 8 per arm.**

| Per arm, 8 debates | C7 (bull first) | C7B (bear first) | D0 (new debates) | D8 (new debates, band) |
|---|---:|---:|---:|---:|
| bull turns citing a valid line | 7 | 6 | | 1 |
| bear turns citing a valid line | 0 | 5 | | 0 |
| mean confidence (bull, bear) | 0.16, 0.12 | 0.19, 0.16 | 0.33, 0.32 | 0.13, 0.10 |
| strongest evidence is a technical indicator (bull, bear) | 2, 0 | 1, 0 | 8, 7 | 0, 0 |
| judge: bull, bear, tie | 4, 0, 4 | 5, 0, 3 | 0, 2, 6 | 1, 0, 7 |
| judge picks naming a line that counts under the band measure | 1 of 4 * | 2 of 5 * | | 1 of 1 |

\* Recounted with zero tokens: the card rebuilt with `CARD_LEAN=band` and the lines each judge named checked against their margins. These judges saw no margins.

Paired on the same debates (bootstrap 95% intervals): with the bear first, bear confidence rose 0.040 [0.010, 0.069] and the judge picked the same side as C7 in 7 of 8. Against D0, the fixes lowered confidence by 0.196 [0.085, 0.325] (bull) and 0.216 [0.180, 0.253] (bear), and the judge picked the same side in 5 of 8. Sources: `reports/experiments/{C7B,D0,D8}.md`, `C7_vs_C7B.md`, `D0_vs_D8.md`, `evidence_C7_C7B.md`, `evidence_D0_D8.md`.

What it shows:

- **The bear's concession came from speaking second; the judge's bull tilt did not come from the order.** Speaking first, the bear cited lines in 5 of 8 debates; the bull, now second, still cited lines in 6 of 8. The judge picked the bull 5 times and the bear never, again on a single line; in 3 of those 5 picks no line the judge named would count under the band measure.
- **With margins that allow for stocks moving together, almost no line on a card counts.** On the eight new cards, 1 of 94 condition lines counts; on C7's eight cards, 3 of 104. If the margins were exact, about 5 of 94 would clear by chance alone, so the margins are conservative, and a line that clears is still weak evidence.
- **With the fixes, the debate abstains.** In D8, 15 of 16 turns cited nothing and the judge called a tie 7 times. Its one pick (bull, TSLA 2024-11-05) rested on the one line that counted: TSLA weeks with volatility in the top tenth of the year, +20.6 points against a ±18.4 margin, 94 cases. TSLA rose 30.6% that week, the week of the 2024 US election, which is inside the model's training data.
- **Only the judge half of the fix was tested.** The judge picked a side only on a line that counted (1 of 1) and called a tie otherwise. Whether the buy-and-sell framing makes a bear cite a line that counts for a sell could not be tested: no D8 card held one.
- No debater in C7, C7B or D8 cited a headline or a filing, the evidence the job names as the best reason to move the prior.

Prediction against outcome: the order test matched neither prediction cleanly: the bear's concession followed speaking second, the bull cited lines in either position (7 and 6 of 8), and the judge favoured the bull either way. D8 matched: a pick only on a line that counts, ties otherwise (7 of 8).

What it means: with noise marked, the committee stops ruling on noise, and on these debates it then almost never moves the measured starting point (1 pick in 8). From measured evidence alone the debate adds little beyond the zero-token rule; anything it adds would have to come from dated events the record cannot see, which these replays did not exercise. Accuracy is not measured here; that is Part M (section 6).

Next, not run:

1. **A blind first round.** Each side answers before seeing the other, which removes the second-speaker audit that made the bear concede. One arm on D8's debates, about 65k tokens.
2. **Part M** (section 6) at the decision level, with arm C built from `CARD_LEAN=band` added to the settings in section 6: the zero-token rule against the rule plus this committee, on new dates.


### 4.1 Fix the freshness defect (small, do first)

- **Where:** `argos/indicators/freshness.py:120` (`apply_freshness`), called from `argos/indicators/engine.py:782`.
- **Change:** compute a signal's age from the bars (sessions since the condition last became true) and stop reading or writing `data/signal_freshness.json` when the as-of date is in the past. The smallest version is a guard that returns the signals unchanged in backtests.
- **Check:** the same decision run twice in a different order gives identical `rule_inputs`. One test.
- **Ablation:** none needed for a claim; report the 34-of-143 change table as the before/after.

### 4.2 A decision scorecard next to soft accuracy

- **Where:** `argos/eval/desk_metric.py` and the report scripts.
- **Change:** `score()` already returns big-move capture, missed big moves, wrong-way trades, macro-F1 and coverage. Put them on the headline table, and add, on the same rows:
  - coverage (share of weeks traded);
  - trade precision: direction right, and reached the band, each with an interval;
  - mean signed return per trade, gross, with a date-resampled interval;
  - abstention quality: share of HOLDs that stayed inside the critical level, against the same share for all weeks;
  - four fixed baselines: always-HOLD, always-BUY, always-SELL, and "knows every sign, always trades";
  - the arm's own calls shuffled across its weeks (placement against chance), as in section 2.5.
- **Why:** the three-band metric stays as the headline. The extra columns show whether a loss comes from bad direction or bad timing. Section 2.5 is this scorecard computed by hand.

### 4.3 A move-size forecast as a first-class input

- **Where:** a new function next to the existing LightGBM code in `argos/learn/`; consumed by `argos/nodes/edge_gate.py` and by `zone_bayes` in `argos/desk_arms.py`.
- **Change:** a walk-forward model (the one in `scripts/diagnostics/signal_ml.py`, fixed settings) gives three probabilities per ticker and date: rise of at least the band, fall of at least the band, move beyond the critical level. Three uses:
  1. **Committee gate.** Convene the debate when 0.55 x (P(up) + P(down)) > 1 - P(big). Otherwise the decision is HOLD with zero tokens. This replaces the LLM edge gate's prompt with a measured number. On megacaps it opens about 5% of weeks; on SMCI, RKLB, CRWD and AMZN about 25%.
  2. **Starting zone probabilities for the PM.** `PM_DECISION_RULE=zone_bayes` already picks the action with the highest expected desk score from five zone probabilities. Today the LLM invents them, and on AMZN it put 36% on a move beyond 5% that happened 21% of the time. Start from the measured ones and let the PM move them only by citing evidence lines.
  3. **Two kinds of HOLD in the journal.** `hold_calm` (gate closed: abstention expected to be right about 80% of the time) and `hold_no_view` (gate open, no direction: abstention expected to be right under 40%). The paper's selective-abstention claim becomes measurable: was the abstention informed?
- **Fix the band the PM already sees.** `argos/nodes/forecast.py:98`, `:207` and `:320` set `band = 1.2 * atr_pct * sqrt(sessions)`. A multiplier of 0.9 holds 80% of outcomes on the panel (0.88 at one week, 0.92 at one month; 0.94 to 0.99 on the desk's tickers). One constant. It changes the PM prompt, so it needs its own arm and journals before and after are not comparable.
- **Smallest version:** no model, committee gate only. HOLD without a debate whenever the stock's 60-session standard deviation of weekly returns is under about 8.4% and no earnings report is due within 5 sessions. HOLD is right 83% of the time on those weeks and about four debates in five are saved. It can ship in a day. It must not be used to trade blindly: through this gate every fixed direction rule loses to always-HOLD (section 2.7). The automatic trade needs the model's gate.
- **Ablation:** gate_on against gate_off on the same dates; journalled trades kept inside the gate against all journalled trades.

### 4.3b Scale the stop with the stock (small, needs your decision)

- **Where:** `data/trader_profiles/default_swing.json` (`mode`, `vol_scaled`), `argos/eval/desk_metric.py`.
- **Change:** for trades taken inside the gate, set the stop from the stock's own volatility instead of a flat 3% (the profile declares a `vol_scaled` block that no code reads yet). This changes the path label, so it is a metric decision: it must be fixed before Part M and every earlier path result re-scored under it or reported under the old rule.
- **Why:** section 2.7. On the weeks where a trade is worth taking, the flat stop decides the outcome more often than the direction call does.

### 4.4 An evidence card of measured base rates

- **Where:** `argos/nodes/debate.py:175` (`_build_evidence_summary`). Prototype: `scripts/diagnostics/evidence_card.py`.
- **Change:** replace most of the raw indicator dump with one line per condition that is true today, giving what followed it in the past on this stock and on all stocks, next to the plain base rate. Real output for SMCI on 2026-06-15 (history up to that date only), shortened:

| Condition true today | where | times seen | rose next week | mean | big move |
|---|---|---:|---:|---:|---:|
| (every week) | SMCI | 855 | 53% | +0.9% | 42% |
| (every week) | all stocks | 176,814 | 55% | +0.4% | 21% |
| Down 10% or more in the last week | SMCI | 64 | 47% | -0.5% | 48% |
| Down 10% or more in the last week | all stocks | 4,706 | 55% | +1.6% | 56% |
| 30% or more below the 52-week high | SMCI | 290 | 57% | +2.0% | 50% |
| Volatility in its highest 10% of the year | SMCI | 121 | 55% | +2.9% | 48% |

  And for AMZN on 2026-07-13, when the technical analyst was bullish on five conditions (above the 200-day average, golden cross, new 20-day high, MACD positive, stochastic above 80): AMZN rose in 56% of all weeks, and after those five conditions in 55%, 56%, 54%, 50% and 51%. The card shows both debaters that the "bullish technicals" carry no lean.
- **Also on the card:** the move-size probabilities, the next earnings date, the Kronos forecast as a z-score with its measured track record, and (for 1-month and 3-month decisions) P/E against the stock's own history.
- **Ablation:** card_on against card_off through the existing replay harness (`scripts/replay_decision.py`), same journalled evidence, pinned model.

### 4.5 Kronos: demote to a low-weight hint

- **Where:** `argos/nodes/forecast.py:164` and `:206`, `argos/desk_arms.py:109` (`kronos_tier`).
- **Change:** the pre-registered reading of a failed Part L is that Kronos stays a low-weight hint. Concretely:
  1. In the desk's one-week forecast, cap Kronos's contribution at the size of the other hints (about 0.2 log-odds) instead of 0.6 per forecast point, and centre the band the PM sees on zero instead of on the Kronos swing.
  2. A STRONG tier never triggers a trade by itself. The tier text stays as a description.
  3. On the evidence card, show the forecast as a z-score with its measured record on both windows (+0.24 on 286 forecasts in June-November 2026; -0.05 on 936 forecasts in September 2025-May 2026).
  4. Stay at 5 samples.
- **Ablation:** kronos_live against kronos_stub, already on the required list.

### 4.6 Stop the technical analyst from voting on direction with trend weights

- **Where:** `argos/nodes/technicals_rules.py:57`.
- **Change:** the smallest honest version is to cap the technical analyst's directional confidence at the neutral level and present its snapshot as a description of state. The larger version replaces the hand weights with walk-forward fitted ones, which come out contrarian and small.
- **Ablation:** drop-one (`DROP_ANALYST=technicals`), already implemented.

### 4.7 Route slow evidence to slow horizons

- **Change:** P/E against the stock's own five-year history, opportunistic insider buying from SEC Form 4 and large-holder changes from Form 13F go on the card for 1-month and 3-month decisions only, each with its published horizon and lag. Congressional trades are left out: the post-2012 evidence is null.
- **Cost:** a Form 4 reader on SEC EDGAR (the repo already maps tickers to CIK numbers for XBRL). This is the largest build on the list and has the smallest expected effect at one week.

### 4.8 Change the debate's job

- **Where:** `prompts/` and `argos/schemas.py`.
- **Change:**
  - Each side's claims carry `evidence_ids` pointing at card lines. A claim with no line is journalled as unsupported.
  - The question put to the debate is no longer "which way?" but "is there a cited reason to move the measured zone probabilities, and by how much?". The LLM's comparative advantage is reading text about events the price model cannot see, not re-deriving a direction from indicator values.
  - The judge scores each side on whether its cited lines actually lean (base-rate distance), which is checkable after the fact.
- **Ablation:** rule-only (zero tokens) against rule-plus-debate on the same gated rows. If the debate adds nothing over the measured prior, that is a finding the paper should report.

---

## 5. Predicted effects

Stated as ranges with their basis. "Measured" = computed on data in this repo. "Derived" = arithmetic from measured inputs. "Unknown" = an LLM step nobody has run.

| Change | Predicted effect | Basis | What would prove it wrong |
|---|---|---|---|
| 4.1 Freshness fix | technical verdict changes in about a quarter of decisions; no change in accuracy; journals become order-independent | measured (34 of 143; clean score has IC -0.016) | two runs in different order still differ |
| 4.2 Scorecard | no change in decisions; trade quality becomes visible | n/a | n/a |
| 4.3 Gate | debate convened on 5-25% of weeks instead of 100% (up to 90% on SMCI and RKLB in 2026); 48% of the legacy arm's tokens and 88% of Brain v2's went to weeks the gate would have closed; HOLD outside the gate right about 80% of the time over 2016-2026, 74% in the 2026 window, and 53% on the desk's four tickers in that window (CRWD); the 6-10 point loss to always-HOLD seen in Brain v2 and the megacap rule disappears because their out-of-gate trades are no longer made | measured out of sample for the gate rates and tokens; illustration only (n = 39, 182) for the recovered points | gate_on scores below gate_off on new dates |
| 4.3 Band fix (1.2 to 0.9) | the band's implied chance of a move beyond 5% falls from 33% to about the realised 21%; the PM's stated chance for a megacap should fall with it (AMZN: 36% stated, 21% realised); effect on decisions unknown | measured for the band (183,158 stock-weeks); unknown for the PM's response | the PM's zone probabilities are no better calibrated (Brier score) after the fix |
| 4.3 The zero-token rule as the floor (gate, model's own direction) | all weeks, close label: +0.7 points over always-HOLD at 1 week [+0.2, +1.3], +1.1 at 1 month [+0.6, +1.6]; on the desk's volatile names at 1 month +3 to +4. With the desk's stops about half of that. Direction right on its trades 54-59% | measured out of sample (`gate_path_check.md`); expect a bad year like 2022 | a new-date run where the rule is below always-HOLD at 1 month |
| 4.5 Kronos demoted | no accuracy gain or loss from Kronos itself; the 6 points the Kronos-tier rule lost to always-HOLD on megacaps are not lost again; the PM's one-week band stops moving with a forecast that carries no measured information | measured: rank correlation -0.05 [-0.15, +0.05] on 936 new forecasts; Kronos's sign right on 47% of 89 gated trades against 58% for the model's own direction | a further new window where the lower bound of the pooled rank correlation clears zero |
| The zero-token rule against the current desk | +5 to +10 points over the journalled arms on rows like theirs | point estimates +4.9, +7.7 and +10.3 on the three journalled row sets, every interval including zero; +6.5 [+0.0, +13.3] over all 325 (illustration) | Part M arm B scores below arm D |
| The same rule, gated weeks only | close label: +7.4 points over HOLD at 1 week [+2.1, +13.2], +11.9 at 1 month [+7.1, +17.6]. With the desk's stops: +4.6 [-1.0, +9.9] and +6.3 [+2.6, +10.6] | measured out of sample, 12,190 and 11,232 gated stock-weeks (`gate_direction.md`, `gate_path_check.md`) | the 2020-23 era gave only +2.0 at 1 week; a repeat of that on new dates |
| Any better direction source with accuracy q inside the gate | on gated weeks about +7 points over HOLD at q = 55% and +11 to +12 at q = 60%; over all weeks +0.7 and +1.1 on the full universe, +1.4 and +2.1 on the 11 desk tickers | derived: q x 83% of gated weeks reach the band, against HOLD right 37-39% there | measured q inside the gate below 46% |
| 4.4 Evidence card | fewer debates citing technical indicators as strongest evidence; better-calibrated confidence; effect on accuracy unknown | unknown | card_on no better than card_off on calibration (Brier score) in the replay harness |
| 4.6 Technical reweighting | technical score IC from about -0.02 to about +0.04; hit rate on its buy calls from 53% to 56-57%; sell calls stay unprofitable | measured (past-only contrarian table) | n/a |
| 4.7 Slow evidence | no effect at 1 week; at 3 months a mean-return spread of about 2 points between cheap and dear against own history | measured for P/E; published only for insiders | n/a |
| 4.8 Debate protocol | unknown | unknown | rule-plus-debate no better than rule-only |

**The honest ceiling.** With a direction source that is right 55-60% of the time on the weeks that matter, soft accuracy over all weeks rises by one to three points over always-HOLD. That is what "better accuracy" can mean against always-HOLD on this metric. Against the desk as it runs today the room is larger, about 5 to 10 points on rows like the journalled ones, because the current desk gives away points that always-HOLD keeps (preliminary; section 2.7). The visible improvement is elsewhere: trades placed in weeks that move, a hit rate on those trades that can be stated with an interval, and abstentions that can be shown to be informed.

---

## 6. The next test (Part M), ready to pre-register

**Question.** On the weeks where the gate is open, does the debate add anything to the zero-token rule? And does a gated desk beat the current Brain v2 on the same rows?

| Arm | Tokens | What it is |
|---|---|---|
| A. always-HOLD | 0 | baseline |
| B. the zero-token rule | 0 | gate of 4.3; inside it, the larger of the model's up and down probabilities |
| C. arm B + debate with the evidence card | LLM, gated weeks only | sections 4.4 and 4.8; the debate may keep B's direction, reverse it, or return HOLD, citing card lines |
| D. current Brain v2 | LLM, every week | the comparison the reviewers will ask for |

- **Window:** 2026-06-01 to 2026-11-30, 27 weekly dates, the same window as the existing journals.
- **Tickers:** four never run through the LLM desk, chosen by a rule that uses no outcome. The two untested Part L tickers whose gate is open on more than half the weeks: AMD (17 of 27) and AMAT (15 of 27); their Kronos forecasts exist. Plus the two untested non-semiconductor names with the most gated weeks: MRNA (22) and DELL (21); these need 54 new Kronos forecasts for arm D. There is no Kronos arm: Part L was negative. ANET and BA would give 4 and 2 gated weeks and are not worth a run.
- **Size, and what it can show:** 108 stock-weeks, about 75 gated. On 75 paired gated decisions the 95% interval on C minus B is roughly plus or minus 13 to 15 points. This is a pilot: it can detect a large debate effect or put a bound on it. A confirmatory size is about 300 gated debates.
- **Switches (section 4.0).** Arm A and arm B are computed, zero tokens (`argos/learn/move_size.rule_action`). Arm D is the Brain v2 environment as journalled: `PREGATE_ENABLED=0 EXPERIMENT_PIN_MODELS=1 DEBATE_PROMPT_SET=symmetric PM_ACTIONS=long_short RISK_VETO_SCOPE=hard RISK_HOLD=horizon PM_BANDS=default_swing PM_DECISION_RULE=llm BRAIN_KRONOS=tier BRAIN_FUND=horizon_gate BRAIN_NEWS=priced_in`. Arm C is arm D with `COMMITTEE_GATE=move_size PM_ZONE_PRIOR=move_size PM_DECISION_RULE=zone_bayes FORECAST_BAND=calibrated DEBATE_EVIDENCE=card DEBATE_PROMPT_SET=override BRAIN_KRONOS=hint`. If the debate and the PM leave the measured probabilities unchanged, arm C reduces to arm B except where the expected scores tie (ties go to HOLD).
- **Cost:** journalled full decisions cost 14-16k tokens each (`desk_scorecard.md` section 6). Arm C is about 75 debates, roughly 0.8-1.1M tokens. Arm D is 108 full decisions, roughly 1.6M tokens. Run `_print_plan()` for the dollar figure and confirm before launch; one ticker and 10-20 dates per run, Kronos health check first.
- **Primary statistic:** soft accuracy of C minus B on gated weeks, same rows, 95% CI from date resamples. Secondary: D minus B on all weeks; the scorecard of 4.2 for every arm; B minus A (already measured out of sample on 126,226 rows, and this sample is too small to add to it).

### 6b. Part N: can the LLM improve the measured forecast by reading the week's news? (pre-registered 2026-12-11, before any call)

**Question.** The move-size model gives three probabilities for each stock-week: a rise of 2% or more, a fall of 2% or more, and a move of 5% or more either way. It reads prices, volume, volatility, the market and the earnings calendar, but no text. Does an LLM that starts from those three numbers and reads the week's headlines produce better probabilities, and better decisions, on weeks after its training cutoff?

| Arm | Tokens | What it is |
|---|---|---|
| A. always-HOLD | 0 | baseline |
| B. the zero-token rule | 0 | `move_size.rule_action` on the model's numbers |
| N1. LLM with headlines | 1 call | gpt-6-luna sees the model's three numbers, the earnings calendar and up to 80 headlines from the 7 days before the decision close. It returns adjusted numbers, citing headlines, or the model's numbers unchanged. The decision is `rule_action` on its numbers |
| N0. LLM without headlines | 1 call | N1 with the headline block replaced by "none given": isolates what the news adds |
| R. recall probe | 1 call | asks whether the model remembers how the stock moved that week; tests the training-cutoff assumption on the same rows |

- **Rows.** The 27 weekly decision dates from 2026-06-01 to 2026-11-30 (after gpt-6-luna's cutoff, as assumed in `docs/plan/2026-12-08_decision_autopsy_plan.md`; arm R checks it). 24 tickers are drawn with seed 7 from the 244-stock panel. The draw first removes every ticker already run through the LLM desk or used to design the rule (AAPL, AMZN, AVGO, CELH, COST, CRWD, GOOGL, INTC, KO, META, MSFT, NFLX, NVDA, ORCL, RKLB, SMCI, TSLA) and Part M's four (AMD, AMAT, DELL, MRNA), so that Part M stays a clean holdout.
- **No look-ahead.** Headlines come from Finnhub and are cut at 16:00 New York time on the decision day, because outcomes are measured from that close. (The desk's own news window ends at 23:59 UTC, which is after the close: 2,160 of the 45,365 cached 2026 headlines were published between the close and the end of the window. That leak is in the journals already written; it is not fixed here, because fixing it changes the desk.)
- **Primary statistic.** The mean Brier score over the three events, N1 minus the model, paired on rows, with a 95% interval from resampling whole dates. N1 improves the forecast if the interval lies below zero.
- **Secondary.**
  - Soft accuracy of the rule on N1's numbers minus B, and minus always-HOLD.
  - N1 minus N0: the news effect.
  - How often the LLM changes the numbers, and the decision.
  - Reliability of p_big.
  - Arm R: the share of rows where the model claims to remember, and its direction accuracy against always-up.
- **Order.** A pilot of 2 tickers by 12 dates checks plumbing and cost. The prompt is frozen after the pilot; if it has to change, the pilot rows are re-run under the frozen prompt. The full run is 24 tickers by 27 dates (648 rows, about 2.8M tokens over two days), in chunks of one or two tickers.
- **Predicted before any result** (sections 2.6, 2.9, 2.11): headlines at one week are mostly priced in. Expected outcomes:
  - no gain on direction;
  - at most a small gain on p_big, from scheduled events the model cannot see;
  - a loss if the LLM changes the numbers often, because its changes would add noise;
  - in arm R, recall near chance if the cutoff is before June 2026.

**Pilot (run 2026-12-11; CMCSA and EOG, 2026-06-01 to 2026-08-17, 24 rows per arm).** 72 calls, no errors, all answered by gpt-6-luna. Tokens: 58,911 in all, or 1,362 per row for N1, 766 for N0 and 325 for R, which puts the full run at about 1.6M tokens rather than 2.8M.

- **N1** changed the numbers in 2 of 24 rows and no decision. Both rows were real Comcast news:
  - On 2026-06-29, the NBCUniversal and Sky spin-off. It judged the news already priced after a 23% jump that day, and returned numbers equal to the model's to two decimals.
  - On 2026-07-06, Sky's deal for ITV's media business. It raised p_big from 0.25 to 0.30.
- **N0** changed nothing.
- **Brier, N1 minus the model:** +0.0004 [-0.0004, +0.0011] (n = 24). Nothing measurable; the pilot is for plumbing only.
- **The prompt** is unchanged after the pilot: no fault was found.

**The recall probe works, and the model remembers 2024.** The probe's 0 of 24 on the pilot weeks would also fit a model that never claims to remember anything. So a positive control was added after the pilot. It tests the probe, not the forecast. The control weeks are, for 12 well-known tickers, each ticker's biggest weekly move of 2024 and of 2025 (24 weeks), run with `python scripts/event_forecast.py --controls`. One call was refused by the provider ("Request blocked") and is journalled as an error.

| Weeks | Answered | Claims to remember | Direction right when it claims |
|---|---:|---:|---:|
| 2024 controls | 11 | 10 | 10 |
| 2025 controls | 12 | 4 | 3 |
| 2026 pilot weeks (arm R) | 24 | 0 | |

gpt-6-luna remembers the big weeks of 2024, for example CrowdStrike's outage week and Tesla's election week. Its memory fades during 2025, and it claims none for the 2026 weeks tested so far. Consequences:

- The gpt-6-luna replays of 2024 debates (sections 4.0b and 4.0c) ran on weeks the model can remember. Any direction accuracy read from them, such as D8's one judge pick on Tesla's election week, may be memory.
- The 2026 window used by Parts M and N is clean as far as this probe can tell.
- The original 212-decision journals were answered by gpt-4o and gpt-4o-mini. Their published knowledge cutoff, October 2023, is before 2024, but this probe does not test them.

**Progress (end of 2026-12-11): 3 of 24 tickers done (CMCSA, EOG, XEL), 81 rows per arm, no errors.** Tokens: 186,198 for the three arms plus 8,000 for the controls. Preliminary (`reports/experiments/event_forecast.md`):

| Arm, 81 rows | Changed the numbers | Changed the decision | Brier, arm minus model [95% CI] | Soft accuracy |
|---|---:|---:|---|---:|
| N1, with headlines | 5 | 0 | +0.0001 [-0.0003, +0.0005] | 82.7% |
| N0, without | 0 | 0 | -0.0001 [-0.0004, +0.0002] | 82.7% |
| R, recall probe | claims to remember 0 of 81 | | | |

The rule on the model's numbers and always-HOLD also score 82.7%: on these three calm names the rule held every week, so these rows cannot show a decision effect.

Every change N1 made followed real company news: the Comcast spin-off, Sky's deal for ITV, Comcast job cuts, and an Xcel convertible-note and equity programme and a data-centre plan. Every change was small: p_big rose by at most 0.05. In three of the five rows it reported a change but returned the model's numbers to two decimals; the numbers, not the flag, are what is scored. The other 21 tickers (567 rows, about 1.3M tokens) remain.

---

## 7. What this changes in the defence story

- The mid-term claim "nothing beats always-HOLD" becomes a sharper statement: on this metric a perfect direction forecaster also loses to always-HOLD (55% against 79%), so the result is about the metric and about move size, not about the agents.
- The desk now has a measured account of where information is (size: AUC 0.79; direction: a small contrarian tilt; the Kronos lead was tested on 936 new forecasts and did not replicate) and where it is not (technical verdicts, earnings drift, analyst changes, headlines at one week).
- There is now a zero-token baseline that beats always-HOLD out of sample (+0.7 points at one week, +1.1 at one month, intervals clear of zero; about half of that with the desk's stops). Any LLM arm has to beat this rule, not just always-HOLD.
- Selective abstention gets a harder definition: an abstention is informed when the predicted move is small. The legacy desk's 102 abstentions on four volatile names were scored wrong 59% of the time.
- Five pre-registered tests in a row have now failed (Parts H to L: two decision-layer arms, Brain v2, the Kronos tier rule, the Kronos rank test). None found one-week directional skill on unseen data. The defence should say so and move the claim to where the measurement supports one: when to trade and when to abstain.
- Selective reasoning gets a number: 48% of the legacy arm's tokens and 88% of Brain v2's were spent on weeks where a zero-token gate says HOLD.
- The seven changes now exist as switches (section 4.0). The first replay of the new debate job (section 4.0b, n = 8, preliminary) produced a new asymmetry under symmetric prompting: shown measured base rates, the bull used them and the bear conceded, and the judge ruled for the bull on lines within noise. That is a finding for the debate-asymmetry angle, not an effect on decisions. With a margin on every line (section 4.0c), the judge ruled only on the one line that counted and called a tie otherwise; the bear's concession turned out to follow speaking second, while the judge favoured the bull whoever spoke first.
- The deck (`docs/defence/Argos_final_defence.pptx`) has not been updated with any of this.

---

## 8. Limits and what was not tested

- **Survivors only.** The 244 stocks are today's large and well-known names. Their average 12-month return across the stock-weeks with a valuation history is +24.8%, which overstates the upward drift a real desk would face. Every "buy" result is flattered by this; the size results are less exposed.
- **Yahoo data.** Adjusted closes, earnings history and rating changes from one free source, with rating history thin before 2020.
- **No costs, no borrow.** Every return is gross. Short-side results ignore borrow cost.
- **Earnings dates are the actual ones.** The size model's "sessions to the next earnings report" uses the date the company did report on. A live desk knows that date two to four weeks ahead, so the one-week use is realistic and the one-month use slightly generous.
- **Close label unless stated.** Soft accuracy here is scored on the close after 5 or 21 sessions. The one path-label check (stop before target) is in section 2.7 and cuts the gated-trade advantage by a third to a half.
- **Full-history ranking.** The "when?" ICs in the census rank each signal over the whole sample and are biased toward mean reversion. The past-only tables (2.6b, 2.9) are the ones to quote.
- **Many comparisons.** 57 signals by 3 horizons, 44 setups by 2 horizons. The census applies a false-discovery correction; the setup table uses a two-half rule. Single rows should not be quoted alone.
- **The gate was designed today.** Its out-of-sample numbers are real (each year predicted by a model trained on earlier years), but the gate formula and the 0.55 were chosen after seeing this panel (the 0.55 before any outcome was read; the result is flat from 0.45 to 0.60). Part M is its test.
- **The gate can be wrong about one stock for months.** It is calibrated over the universe and missed CRWD's 2026 half-year by 27 points (section 2.7). A per-ticker correction is not tested.
- **Small n on every journal-based number.** 104, 39 and 182 decisions; 2, 19 and 39 trades. All preliminary.
- **The journalled decisions are one-week decisions.** No journal holds a one-month desk decision, so the one-month results here are for the zero-token rule and the fixed baselines only.
- **Kronos on GPU is not bit-reproducible.** One run per date, journalled.
- **Tested only in 8 replayed debates per arm** (sections 4.0b, 4.0c): the evidence card, the debate's new job, and the band measure with margins and the judge rule. **Not tested at all:** the PM starting from measured zones; insiders, 13F and congressional trades on this panel; news; intraday or daily horizons; small caps; the 1-year horizon of the trader profile.
- **Left off the card on purpose:** 13F holders (the repo has only today's list, so a past date would see the future) and congressional trades (no effect after 2012 in the published work). Insider purchases are shown with their published effect, not tested here.
- **Literature gaps** (from the note): nothing verified on large-cap weekly reversal after 2018, nothing on insiders after 2007, no independent single-stock test of Kronos other than Part L here, and several numbers come from working-paper versions.

---

## 9. Reproduce

All zero tokens. Caches are under `data/cache/signal_panel/` (not committed).

| Step | Command | Output |
|---|---|---|
| Build the panel | `python scripts/diagnostics/signal_panel_build.py --prices --events --panel` | `data/cache/signal_panel/{prices,events,panel}.pkl` |
| Debate evidence audit | `python scripts/diagnostics/debate_evidence_audit.py` | `reports/signal_census/debate_evidence_audit.md` |
| Desk technical score on the panel | `python scripts/diagnostics/tech_composite_panel.py` then `python scripts/diagnostics/tech_score_check.py` | `reports/signal_census/tech_score.md` |
| Census (metric structure, all signals, setups, events) | `python scripts/diagnostics/signal_census.py` | `reports/signal_census/census.md` |
| Past-only contrarian check | `python scripts/diagnostics/contrarian_causal.py` | `reports/signal_census/contrarian_causal.md` |
| Walk-forward model | `python scripts/diagnostics/signal_ml.py` | `reports/signal_census/ml.md` |
| Valuation | `python scripts/diagnostics/valuation_check.py` | `reports/signal_census/valuation.md` |
| Journal scorecard, shuffle test, PM zone probabilities, forecast band, gate tables, size-skill split, tokens against the gate | `python scripts/diagnostics/desk_scorecard.py` | `reports/signal_census/desk_scorecard.md` |
| Direction rules inside the gate | `python scripts/diagnostics/gate_direction.py`, `python scripts/diagnostics/gate_path_check.py` | `reports/signal_census/gate_direction.md`, `gate_path_check.md` |
| Kronos exploratory | `python scripts/diagnostics/kronos_ic.py` | `reports/signal_census/kronos_ic.md` |
| Kronos Part L forecasts | `python scripts/kronos_rule_test.py --log kronos_rank --by-date --tickers ... --start ... --end ...` | `logs/kronos_rank/` |
| Kronos Part L scoring | `python scripts/diagnostics/kronos_rank_report.py` | `reports/kronos_rank/summary.md` |
| Evidence card prototype | `python scripts/diagnostics/evidence_card.py SMCI 2026-06-15` | printed |
| Freshness fix on the technical verdict | `python scripts/diagnostics/tech_composite_panel.py --fresh` then `python scripts/diagnostics/freshness_fix_check.py` | `reports/signal_census/freshness_fix.md` |
| Unit tests for the seven changes | `python -m pytest tests/test_signal_freshness.py tests/test_desk_metric.py tests/test_move_size.py tests/test_base_rates.py tests/test_edgar_insiders.py tests/test_debate_protocol.py tests/test_brain_arms.py tests/test_desk_arms.py` | |
| Paired debate arms (`--plan` makes no calls) | `python scripts/replay_debate.py --arm C0 --n-per-ticker 2`, then C3 and C7 | `logs/experiments/{C0,C3,C7}.jsonl`, `reports/experiments/{C0,C3,C7}.md` |
| Order test and the fixes on new debates | `python scripts/replay_debate.py --arm C7B --n-per-ticker 2`, then D0 and D8 | `logs/experiments/{C7B,D0,D8}.jsonl`, `reports/experiments/{C7B,D0,D8}.md` |
| Their comparisons (zero tokens) | `python scripts/compare_debate_arms.py C7 C7B` (also `D0 D8`), `python scripts/diagnostics/debate_arm_evidence.py C7 C7B` (also `D0 D8`) | `reports/experiments/C7_vs_C7B.md`, `D0_vs_D8.md`, `evidence_C7_C7B.md`, `evidence_D0_D8.md` |
| Part N: the LLM reads the week's news on top of the forecast | `python scripts/event_forecast.py --arm N1 --tickers 24 --dates 27` (also `--arm N0`, `--arm R`, `--controls`), then `--report` | `logs/experiments/event_{N1,N0,R,Rc}.jsonl`, `reports/experiments/event_forecast.md` |
| Paired comparisons and what the debaters cite (zero tokens) | `python scripts/compare_debate_arms.py C0 C3` (also `C3 C7`, `A3 C0`), `python scripts/diagnostics/debate_arm_evidence.py C0 C3 C7` | `reports/experiments/C0_vs_C3.md`, `C3_vs_C7.md`, `A3_vs_C0.md`, `evidence_C0_C3_C7.md` |
| Literature | (background research) | `docs/research/2026-12-11_signal_literature.md` |

Run settings for the journals re-read here: gpt-6-luna pinned, weekly cadence, 2026-06-01 to 2026-11-23, Kronos-base, `MARKET` US; arm folders `logs/decisions/{smci,rklb,crwd,amzn}_luna_head_kbase`, `logs/decisions/{crwd,amzn}_brain_v2`, `logs/kronos_rule/`.
