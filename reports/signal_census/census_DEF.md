# Signal census (zero tokens)

Panel: 183,402 stock-weeks, 244 liquid US stocks (today's S&P 100 plus large Nasdaq and volatile names: survivors), 882 weekly as-of dates 2010-01-15 to 2026-12-07. Source: Yahoo daily bars, earnings history and rating changes. Every feature uses only data available at the as-of close.

## D. Named setups as base rates: "the last N times this happened"

For each setup: how often the stock was up over the next week / month against the base rate of all stock-weeks in the same period, and the mean return minus the other stocks that same week (edge). **t** tests the edge with dates as the unit (market-wide setups compare weeks instead of stocks). Discovery = 2010-2019, holdout = 2020-2026. A setup counts as evidence only if its edge has the same sign and |t| >= 2 in BOTH halves.

### Next 1w

| Setup | n (2010-26) | up-rate vs base, 2010-19 | edge % (t), 2010-19 | up-rate vs base, 2020-26 | edge % (t), 2020-26 | move beyond critical vs base, 2020-26 | holds up? |
|---|---:|---|---|---|---|---:|---|
| RSI(14) below 30 (oversold) | 5,579 | 64% vs 56% | +0.65 (+1.5) | 56% vs 53% | +0.46 (+2.0) | 39% vs 27% | same sign, weak |
| RSI(14) above 70 (overbought) | 14,946 | 54% vs 56% | -0.07 (-0.8) | 52% vs 53% | +0.13 (+0.8) | 22% vs 27% | no (sign flips) |
| RSI(2) below 10 | 20,114 | 58% vs 56% | +0.13 (+0.9) | 53% vs 53% | +0.20 (+1.3) | 31% vs 27% | same sign, weak |
| RSI(2) above 90 | 28,967 | 55% vs 56% | -0.13 (-1.6) | 51% vs 53% | -0.12 (-0.9) | 24% vs 27% | same sign, weak |
| Close below lower Bollinger band | 8,324 | 62% vs 56% | +0.05 (+0.3) | 53% vs 53% | +0.06 (+0.4) | 34% vs 27% | same sign, weak |
| Close above upper Bollinger band | 11,063 | 55% vs 56% | -0.08 (-0.8) | 53% vs 53% | +0.15 (+0.8) | 27% vs 27% | no (sign flips) |
| 2 sd below 20-day mean | 8,324 | 62% vs 56% | +0.05 (+0.3) | 53% vs 53% | +0.06 (+0.4) | 34% vs 27% | same sign, weak |
| 2 sd above 20-day mean | 11,063 | 55% vs 56% | -0.08 (-0.8) | 53% vs 53% | +0.15 (+0.8) | 27% vs 27% | no (sign flips) |
| Oversold in an uptrend (RSI<35, above 200d) | 2,703 | 60% vs 56% | -0.07 (-0.5) | 54% vs 53% | -0.14 (-0.6) | 27% vs 27% | same sign, weak |
| Overbought in a downtrend (RSI>65, below 200d) | 1,417 | 51% vs 56% | -0.33 (-1.2) | 49% vs 53% | +0.92 (+1.9) | 38% vs 27% | no (sign flips) |
| Down 10%+ in the last week | 5,017 | 63% vs 56% | +0.69 (+1.1) | 51% vs 53% | +0.40 (+1.0) | 56% vs 27% | same sign, weak |
| Up 10%+ in the last week | 5,980 | 45% vs 56% | -0.20 (-0.6) | 51% vs 53% | +0.76 (+2.0) | 48% vs 27% | no (sign flips) |
| Down 20%+ in the last month | 4,236 | 59% vs 56% | +0.87 (+1.5) | 54% vs 53% | -0.09 (-0.2) | 62% vs 27% | no (sign flips) |
| Up 20%+ in the last month | 7,089 | 51% vs 56% | +0.36 (+1.0) | 53% vs 53% | +1.02 (+3.4) | 48% vs 27% | same sign, weak |
| Above 200-day average | 125,322 | 56% vs 56% | -0.11 (-1.6) | 53% vs 53% | +0.06 (+0.5) | 23% vs 27% | no (sign flips) |
| Below 200-day average | 57,836 | 57% vs 56% | +0.11 (+1.6) | 53% vs 53% | -0.06 (-0.5) | 34% vs 27% | no (sign flips) |
| Golden-cross state (50d above 200d) | 126,090 | 56% vs 56% | -0.11 (-1.8) | 52% vs 53% | -0.00 (-0.0) | 24% vs 27% | same sign, weak |
| Death-cross state (50d below 200d) | 57,068 | 56% vs 56% | +0.10 (+1.6) | 54% vs 53% | +0.00 (+0.0) | 32% vs 27% | same sign, weak |
| New 20-day high today | 29,164 | 55% vs 56% | -0.11 (-1.3) | 53% vs 53% | +0.01 (+0.1) | 24% vs 27% | no (sign flips) |
| New 20-day low today | 17,764 | 60% vs 56% | +0.22 (+1.4) | 53% vs 53% | +0.04 (+0.2) | 33% vs 27% | same sign, weak |
| Within 2% of 52-week high | 29,084 | 55% vs 56% | -0.08 (-1.4) | 53% vs 53% | -0.21 (-1.5) | 14% vs 27% | same sign, weak |
| 30%+ below 52-week high | 23,070 | 54% vs 56% | +0.35 (+1.9) | 52% vs 53% | +0.23 (+0.9) | 50% vs 27% | same sign, weak |
| MACD histogram positive | 92,994 | 55% vs 56% | -0.08 (-1.6) | 53% vs 53% | +0.13 (+1.2) | 27% vs 27% | no (sign flips) |
| Stochastic above 80 | 53,412 | 55% vs 56% | -0.15 (-2.7) | 54% vs 53% | +0.01 (+0.1) | 24% vs 27% | no (sign flips) |
| Stochastic below 20 | 32,552 | 59% vs 56% | +0.20 (+2.0) | 53% vs 53% | -0.02 (-0.1) | 32% vs 27% | no (sign flips) |
| Volume spike (z>2) on an up day | 2,247 | 52% vs 56% | -0.06 (-0.2) | 55% vs 53% | +1.03 (+2.7) | 39% vs 27% | no (sign flips) |
| Volume spike (z>2) on a down day | 2,495 | 63% vs 56% | +0.26 (+1.3) | 54% vs 53% | +0.09 (+0.4) | 36% vs 27% | same sign, weak |
| Volatility in its lowest 10% of the year | 23,491 | 55% vs 56% | -0.15 (-1.7) | 53% vs 53% | +0.05 (+0.4) | 21% vs 27% | no (sign flips) |
| Volatility in its highest 10% of the year | 22,069 | 58% vs 56% | -0.17 (-1.6) | 54% vs 53% | +0.48 (+1.8) | 37% vs 27% | no (sign flips) |
| Top 12-1 momentum fifth of the universe | 37,165 | 56% vs 56% | +0.14 (+2.1) | 53% vs 53% | +0.34 (+2.0) | 37% vs 27% | same sign, weak |
| Bottom 12-1 momentum fifth of the universe | 36,284 | 54% vs 56% | +0.03 (+0.4) | 52% vs 53% | +0.03 (+0.2) | 37% vs 27% | same sign, weak |
| Earnings due within 5 sessions | 14,053 | 55% vs 56% | +0.17 (+1.1) | 52% vs 53% | +0.13 (+0.6) | 49% vs 27% | same sign, weak |
| Earnings reaction +5% or more, last 5 sessions | 2,591 | 55% vs 56% | -0.09 (-0.6) | 53% vs 53% | +0.02 (+0.1) | 31% vs 27% | no (sign flips) |
| Earnings reaction -5% or worse, last 5 sessions | 2,120 | 53% vs 56% | -0.10 (-0.5) | 50% vs 53% | -0.02 (-0.1) | 34% vs 27% | same sign, weak |
| Positive EPS surprise, last 5 sessions | 11,746 | 56% vs 56% | +0.03 (+0.4) | 54% vs 53% | -0.18 (-1.3) | 24% vs 27% | no (sign flips) |
| Negative EPS surprise, last 5 sessions | 3,084 | 51% vs 56% | -0.24 (-1.6) | 53% vs 53% | -0.18 (-0.6) | 31% vs 27% | same sign, weak |
| Net analyst upgrade, last 5 sessions | 6,596 | 55% vs 56% | -0.05 (-0.6) | 53% vs 53% | -0.10 (-1.0) | 29% vs 27% | same sign, weak |
| Net analyst downgrade, last 5 sessions | 5,924 | 56% vs 56% | -0.04 (-0.5) | 54% vs 53% | +0.24 (+1.7) | 29% vs 27% | no (sign flips) |
| Price targets raised 5%+ on average, last 21 sessions | 40,273 | 57% vs 56% | -0.09 (-2.2) | 52% vs 53% | -0.08 (-0.9) | 27% vs 27% | same sign, weak |
| Price targets cut 5%+ on average, last 21 sessions | 18,968 | 58% vs 56% | +0.08 (+0.9) | 55% vs 53% | -0.10 (-0.8) | 38% vs 27% | no (sign flips) |
| VIX above 30 | 11,525 | 57% vs 56% | +0.92 (+0.8) | 61% vs 53% | +1.26 (+1.2) | 43% vs 27% | same sign, weak |
| VIX below 14 | 45,613 | 54% vs 56% | -0.35 (-1.9) | 51% vs 53% | -0.13 (-0.4) | 20% vs 27% | same sign, weak |
| SPY below its 200-day average | 29,444 | 61% vs 56% | +0.89 (+1.8) | 56% vs 53% | +0.51 (+0.8) | 38% vs 27% | same sign, weak |
| SPY down 5%+ in the last week | 3,964 | 83% vs 56% | +4.67 (+3.8) | 60% vs 53% | +0.74 (+0.3) | 55% vs 27% | same sign, weak |

### Next 1m

| Setup | n (2010-26) | up-rate vs base, 2010-19 | edge % (t), 2010-19 | up-rate vs base, 2020-26 | edge % (t), 2020-26 | move beyond critical vs base, 2020-26 | holds up? |
|---|---:|---|---|---|---|---:|---|
| RSI(14) below 30 (oversold) | 5,552 | 67% vs 61% | +0.44 (+0.5) | 60% vs 55% | +0.70 (+0.7) | 40% vs 30% | same sign, weak |
| RSI(14) above 70 (overbought) | 14,935 | 58% vs 61% | +0.04 (+0.1) | 56% vs 55% | +0.25 (+0.3) | 25% vs 30% | same sign, weak |
| RSI(2) below 10 | 20,049 | 63% vs 61% | +0.08 (+0.2) | 56% vs 55% | -0.11 (-0.2) | 34% vs 30% | no (sign flips) |
| RSI(2) above 90 | 28,892 | 60% vs 61% | -0.24 (-0.8) | 54% vs 55% | +0.17 (+0.3) | 29% vs 30% | no (sign flips) |
| Close below lower Bollinger band | 8,309 | 66% vs 61% | +0.23 (+0.4) | 60% vs 55% | +0.25 (+0.3) | 37% vs 30% | same sign, weak |
| Close above upper Bollinger band | 11,057 | 59% vs 61% | -0.26 (-0.7) | 55% vs 55% | +0.93 (+1.1) | 30% vs 30% | no (sign flips) |
| 2 sd below 20-day mean | 8,309 | 66% vs 61% | +0.23 (+0.4) | 60% vs 55% | +0.25 (+0.3) | 37% vs 30% | same sign, weak |
| 2 sd above 20-day mean | 11,057 | 59% vs 61% | -0.26 (-0.7) | 55% vs 55% | +0.93 (+1.1) | 30% vs 30% | no (sign flips) |
| Oversold in an uptrend (RSI<35, above 200d) | 2,693 | 65% vs 61% | -0.13 (-0.2) | 55% vs 55% | -0.46 (-0.4) | 29% vs 30% | same sign, weak |
| Overbought in a downtrend (RSI>65, below 200d) | 1,415 | 56% vs 61% | -1.34 (-1.3) | 46% vs 55% | +1.25 (+0.5) | 40% vs 30% | no (sign flips) |
| Down 10%+ in the last week | 4,965 | 63% vs 61% | +0.77 (+0.4) | 55% vs 55% | +2.86 (+1.2) | 56% vs 30% | same sign, weak |
| Up 10%+ in the last week | 5,912 | 54% vs 61% | +0.94 (+0.7) | 55% vs 55% | +2.78 (+1.8) | 54% vs 30% | same sign, weak |
| Down 20%+ in the last month | 4,146 | 59% vs 61% | +1.13 (+0.5) | 56% vs 55% | +0.70 (+0.4) | 62% vs 30% | same sign, weak |
| Up 20%+ in the last month | 7,069 | 52% vs 61% | +0.33 (+0.3) | 54% vs 55% | +2.67 (+2.0) | 51% vs 30% | same sign, weak |
| Above 200-day average | 124,935 | 60% vs 61% | -0.30 (-1.1) | 55% vs 55% | +0.30 (+0.6) | 26% vs 30% | no (sign flips) |
| Below 200-day average | 57,491 | 62% vs 61% | +0.30 (+1.1) | 56% vs 55% | -0.30 (-0.6) | 37% vs 30% | no (sign flips) |
| Golden-cross state (50d above 200d) | 125,704 | 60% vs 61% | -0.37 (-1.4) | 55% vs 55% | -0.03 (-0.1) | 27% vs 30% | same sign, weak |
| Death-cross state (50d below 200d) | 56,722 | 62% vs 61% | +0.35 (+1.4) | 56% vs 55% | +0.03 (+0.1) | 36% vs 30% | same sign, weak |
| New 20-day high today | 29,126 | 59% vs 61% | -0.32 (-1.3) | 55% vs 55% | +0.10 (+0.2) | 28% vs 30% | no (sign flips) |
| New 20-day low today | 17,715 | 65% vs 61% | +0.25 (+0.5) | 58% vs 55% | -0.12 (-0.2) | 35% vs 30% | no (sign flips) |
| Within 2% of 52-week high | 29,051 | 59% vs 61% | -0.39 (-1.6) | 56% vs 55% | -0.90 (-1.7) | 17% vs 30% | same sign, weak |
| 30%+ below 52-week high | 22,836 | 58% vs 61% | +0.98 (+1.3) | 54% vs 55% | +0.81 (+0.8) | 54% vs 30% | same sign, weak |
| MACD histogram positive | 92,751 | 59% vs 61% | -0.23 (-1.3) | 56% vs 55% | +0.53 (+1.2) | 30% vs 30% | no (sign flips) |
| Stochastic above 80 | 53,340 | 60% vs 61% | -0.25 (-1.1) | 56% vs 55% | -0.00 (-0.0) | 27% vs 30% | same sign, weak |
| Stochastic below 20 | 32,400 | 63% vs 61% | +0.19 (+0.6) | 56% vs 55% | -0.11 (-0.2) | 35% vs 30% | no (sign flips) |
| Volume spike (z>2) on an up day | 2,240 | 58% vs 61% | +0.22 (+0.2) | 58% vs 55% | +1.32 (+0.9) | 39% vs 30% | same sign, weak |
| Volume spike (z>2) on a down day | 2,480 | 66% vs 61% | +0.23 (+0.3) | 57% vs 55% | +0.20 (+0.2) | 32% vs 30% | same sign, weak |
| Volatility in its lowest 10% of the year | 23,489 | 60% vs 61% | +0.04 (+0.1) | 55% vs 55% | +0.20 (+0.3) | 25% vs 30% | same sign, weak |
| Volatility in its highest 10% of the year | 21,801 | 63% vs 61% | -0.44 (-1.2) | 56% vs 55% | +1.53 (+1.1) | 36% vs 30% | no (sign flips) |
| Top 12-1 momentum fifth of the universe | 37,018 | 60% vs 61% | +0.52 (+2.1) | 54% vs 55% | +1.30 (+1.9) | 39% vs 30% | same sign, weak |
| Bottom 12-1 momentum fifth of the universe | 36,140 | 58% vs 61% | +0.06 (+0.2) | 54% vs 55% | +0.27 (+0.4) | 41% vs 30% | same sign, weak |
| Earnings due within 5 sessions | 14,024 | 58% vs 61% | +0.10 (+0.2) | 56% vs 55% | +0.08 (+0.1) | 35% vs 30% | same sign, weak |
| Earnings reaction +5% or more, last 5 sessions | 2,580 | 62% vs 61% | +0.04 (+0.1) | 54% vs 55% | +0.11 (+0.1) | 32% vs 30% | same sign, weak |
| Earnings reaction -5% or worse, last 5 sessions | 2,111 | 58% vs 61% | -0.17 (-0.2) | 52% vs 55% | +0.64 (+0.5) | 35% vs 30% | no (sign flips) |
| Positive EPS surprise, last 5 sessions | 11,713 | 60% vs 61% | -0.29 (-1.0) | 56% vs 55% | -0.25 (-0.4) | 24% vs 30% | same sign, weak |
| Negative EPS surprise, last 5 sessions | 3,075 | 56% vs 61% | -0.52 (-0.8) | 50% vs 55% | -0.56 (-0.5) | 35% vs 30% | same sign, weak |
| Net analyst upgrade, last 5 sessions | 6,568 | 60% vs 61% | -0.27 (-0.9) | 59% vs 55% | +0.00 (+0.0) | 32% vs 30% | no (sign flips) |
| Net analyst downgrade, last 5 sessions | 5,901 | 61% vs 61% | -0.04 (-0.1) | 56% vs 55% | +0.09 (+0.2) | 32% vs 30% | no (sign flips) |
| Price targets raised 5%+ on average, last 21 sessions | 40,082 | 60% vs 61% | -0.42 (-2.2) | 54% vs 55% | -0.36 (-1.0) | 29% vs 30% | same sign, weak |
| Price targets cut 5%+ on average, last 21 sessions | 18,765 | 62% vs 61% | +0.03 (+0.1) | 57% vs 55% | -0.50 (-1.0) | 41% vs 30% | no (sign flips) |
| VIX above 30 | 11,525 | 68% vs 61% | +1.83 (+0.8) | 75% vs 55% | +7.28 (+2.6) | 45% vs 30% | same sign, weak |
| VIX below 14 | 45,613 | 57% vs 61% | -0.93 (-1.5) | 53% vs 55% | -1.38 (-0.7) | 25% vs 30% | same sign, weak |
| SPY below its 200-day average | 29,200 | 68% vs 61% | +2.21 (+1.7) | 60% vs 55% | +2.70 (+1.2) | 40% vs 30% | same sign, weak |
| SPY down 5%+ in the last week | 3,964 | 81% vs 61% | +5.55 (+1.8) | 68% vs 55% | +5.45 (+0.8) | 46% vs 30% | same sign, weak |

## E. Earnings and analyst events

### E1. Earnings weeks are where HOLD stops being safe

| Week type | n | share of moves beyond 5% | share beyond 2% | mean abs move % | mean return % |
|---|---:|---:|---:|---:|---:|
| earnings due within 5 sessions | 14,053 | 41% | 73% | 5.80 | +0.76 |
| no earnings due | 169,105 | 20% | 54% | 3.36 | +0.40 |

### E2. Post-earnings drift: does the stock keep going the way it reacted?

Stock-weeks whose earnings reaction landed in the previous 1-5 sessions (n = 14,192). Reaction = the close-to-close move on the first session after the report. Returns are minus SPY and measured from the as-of close, so the reaction day itself is NOT included.

| Period | reaction quintile | n | mean reaction % | next 1w | next 1m | next 3m |
|---|---|---:|---:|---:|---:|---:|
| 2010-19 | Q1 worst | 1,517 | -6.5 | +0.29 | +0.57 | +2.23 |
| 2010-19 | Q2 | 1,517 | -1.7 | -0.04 | +0.14 | +0.96 |
| 2010-19 | Q3 | 1,517 | +0.3 | +0.11 | +0.34 | +1.09 |
| 2010-19 | Q4 | 1,517 | +2.5 | +0.06 | +0.29 | +0.38 |
| 2010-19 | Q5 best | 1,517 | +7.8 | +0.24 | +0.93 | +2.50 |
| 2010-19 | **Q5 minus Q1** | | | **-0.05** [-0.32, +0.20] | **+0.36** [-0.19, +1.00] | **+0.27** [-1.07, +1.60] |
| 2020-26 | Q1 worst | 1,322 | -9.6 | -0.01 | +1.08 | +3.69 |
| 2020-26 | Q2 | 1,321 | -2.7 | +0.00 | +0.26 | +2.20 |
| 2020-26 | Q3 | 1,321 | +0.1 | +0.03 | +0.05 | +0.32 |
| 2020-26 | Q4 | 1,321 | +3.2 | -0.23 | +0.24 | +0.38 |
| 2020-26 | Q5 best | 1,322 | +11.1 | -0.05 | +0.78 | +3.38 |
| 2020-26 | **Q5 minus Q1** | | | **-0.03** [-0.61, +0.59] | **-0.27** [-1.66, +0.93] | **-0.22** [-2.58, +2.72] |

### E3. Analyst rating changes and price-target revisions (Yahoo history, mostly 2020 onward)

| Event in the last 5 sessions | n | next 1w minus SPY | next 1m minus SPY | up-rate next 1w |
|---|---:|---:|---:|---:|
| net upgrade | 6,609 | +0.10 | +0.56 | 54% |
| net downgrade | 5,939 | +0.24 | +0.67 | 55% |
| price targets raised 5%+ (avg) | 16,273 | +0.06 | +0.23 | 53% |
| price targets cut 5%+ (avg) | 8,373 | +0.29 | +1.12 | 56% |
| no rating or target event | 113,548 | +0.14 | +0.61 | 55% |
| **upgrade minus downgrade, next 1w** | | **-0.14** [-0.32, +0.07] | | |
| **targets raised minus cut, next 1w** | | **-0.23** [-0.51, +0.08] | | |

## F. Short-term reversal through time (context for the Kronos lead)

Kronos forecasts correlate about -0.5 with RSI(14) and the 20-day z-score: it is largely a mean-reversion forecaster. So how did the plain reversal signals behave in the two Kronos test windows compared with their own history? Cross-sectional IC of the NEGATED signal with the next-week return minus SPY (positive = reversal worked).

| Signal (negated) | universe | 2010-2026 mean (t) | 26-week windows: 10th / 50th / 90th pct | W2: 2025-09 to 2026-05 | W1: 2026-06 to 2026-11 | W1 percentile |
|---|---|---|---|---:|---:|---:|
| RSI(14) | all 244 | +0.003 (+0.4) | -0.035 / +0.003 / +0.044 | -0.024 | +0.024 | 76th |
| z-score vs 20d mean | all 244 | +0.004 (+0.7) | -0.033 / +0.005 / +0.039 | -0.004 | +0.007 | 53th |
| 1-week return | all 244 | +0.007 (+1.1) | -0.031 / +0.006 / +0.046 | -0.017 | +0.005 | 48th |
| 1-month return | all 244 | +0.009 (+1.4) | -0.028 / +0.010 / +0.045 | -0.022 | +0.030 | 77th |
| RSI(14) | desk 11 | +0.014 (+1.1) | -0.081 / +0.014 / +0.113 | +0.009 | +0.090 | 83th |
| z-score vs 20d mean | desk 11 | +0.022 (+1.8) | -0.070 / +0.016 / +0.131 | +0.017 | +0.082 | 75th |
| 1-week return | desk 11 | +0.041 (+3.3) | -0.050 / +0.048 / +0.136 | +0.041 | +0.086 | 72th |
| 1-month return | desk 11 | +0.021 (+1.6) | -0.073 / +0.019 / +0.109 | +0.033 | +0.081 | 83th |

Pooled rank correlation of the negated signal with the next-week raw return (the form in which Kronos showed +0.24):

| Signal (negated) | tickers | 2010-2026 | W2: 2025-09 to 2026-05 | W1: 2026-06 to 2026-11 |
|---|---|---:|---:|---:|
| RSI(14) | all 244 | +0.033 | -0.026 (n=9,248) | +0.039 (n=6,344) |
| z-score vs 20d mean | all 244 | +0.027 | -0.019 (n=9,248) | +0.017 (n=6,344) |
| 1-week return | all 244 | +0.022 | -0.034 (n=9,248) | +0.015 (n=6,344) |
| 1-month return | all 244 | +0.026 | -0.008 (n=9,248) | +0.053 (n=6,344) |
| RSI(14) | desk 11 | +0.043 | -0.015 (n=418) | +0.121 (n=286) |
| z-score vs 20d mean | desk 11 | +0.039 | -0.014 (n=418) | +0.094 (n=286) |
| 1-week return | desk 11 | +0.043 | -0.065 (n=418) | +0.113 (n=286) |
| 1-month return | desk 11 | +0.026 | +0.035 (n=418) | +0.106 (n=286) |

