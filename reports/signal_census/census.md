# Signal census (zero tokens)

Panel: 183,402 stock-weeks, 244 liquid US stocks (today's S&P 100 plus large Nasdaq and volatile names: survivors), 882 weekly as-of dates 2010-01-15 to 2026-12-07. Source: Yahoo daily bars, earnings history and rating changes. Every feature uses only data available at the as-of close.

## A. What it takes to beat always-HOLD on the desk metric

Soft scoring: HOLD is correct whenever the move stays inside the critical level; a BUY is correct only when the move is at least the HOLD band in its direction. Shares below are of all stock-weeks in the group.

**1w: HOLD band 2%, critical 5%**

| Group | n | always-HOLD right | always-BUY right | always-SELL right | perfect-direction, always trades | precision a trade needs |
|---|---:|---:|---:|---:|---:|---:|
| all 244 stocks | 183,158 | 79% | 31% | 24% | 55% | > 79% |
| calm third (by 60d vol) | 60,780 | 91% | 25% | 18% | 43% | > 91% |
| volatile third (by 60d vol) | 61,343 | 63% | 37% | 32% | 69% | > 63% |
| Part K megacaps (7) | 5,963 | 80% | 33% | 23% | 57% | > 80% |
| desk tickers (11) | 8,325 | 75% | 35% | 25% | 60% | > 75% |
| desk tickers, 2026-06 to 2026-11 | 286 | 63% | 32% | 38% | 70% | > 63% |

**1m: HOLD band 4%, critical 10%**

| Group | n | always-HOLD right | always-BUY right | always-SELL right | perfect-direction, always trades | precision a trade needs |
|---|---:|---:|---:|---:|---:|---:|
| all 244 stocks | 182,426 | 77% | 36% | 23% | 59% | > 77% |
| calm third (by 60d vol) | 60,537 | 90% | 30% | 17% | 48% | > 90% |
| volatile third (by 60d vol) | 61,097 | 61% | 41% | 30% | 71% | > 61% |
| Part K megacaps (7) | 5,942 | 77% | 41% | 20% | 61% | > 77% |
| desk tickers (11) | 8,292 | 72% | 42% | 23% | 65% | > 72% |
| desk tickers, 2026-06 to 2026-11 | 264 | 64% | 31% | 36% | 67% | > 64% |

- *Perfect-direction, always trades* is a forecaster who knows the SIGN of every move and trades all of them. It still scores below always-HOLD, because most moves are too small to count for a trade and small enough to count for HOLD.
- *Precision a trade needs*: on the weeks it trades, the share of moves that reach the band in its direction must exceed the share that stay inside the critical level. The metric therefore rewards knowing the SIZE of the move at least as much as its sign.

## B. Every candidate signal against the forward return

Two different questions, both in rank-correlation units (IC):
- **when?** within-stock IC = for one stock through time, does a higher reading than usual precede a higher return than usual? Target: raw return. This is the desk's actual problem.
- **which stock?** cross-sectional IC = within one week, do stocks with a higher reading do better than the others? Target: return minus SPY.

Sign convention: a NEGATIVE IC means the signal works as a contrarian (reversal) indicator. `*` = survives Benjamini-Hochberg at 5% across all signals and horizons of that question.

### Horizon 1w

| Signal | when? within-stock IC [95% CI] | 2010-15 | 2016-20 | 2021-26 | which stock? cross-sec IC (t) | 2010-15 | 2016-20 | 2021-26 |
|---|---|---:|---:|---:|---|---:|---:|---:|
| SPY distance from 200d avg | -0.073* [-0.112, -0.032] | -0.090 | -0.099 | -0.049 | - | - | - | - |
| VIX level | +0.061* [+0.025, +0.100] | +0.096 | +0.048 | +0.047 | - | - | - | - |
| 3-month return | -0.056* [-0.079, -0.030] | -0.056 | -0.067 | -0.048 | -0.007 (-1.0) | -0.004 | -0.008 | -0.009 |
| distance from 200d avg | -0.054* [-0.080, -0.029] | -0.066 | -0.062 | -0.042 | +0.001 (+0.1) | -0.004 | +0.007 | +0.000 |
| VIX percentile (1y) | +0.053* [+0.011, +0.094] | +0.093 | +0.030 | +0.042 | - | - | - | - |
| distance from 52w high | -0.053* [-0.079, -0.028] | -0.064 | -0.062 | -0.040 | -0.001 (-0.2) | -0.003 | -0.010 | +0.008 |
| 6-month return | -0.050* [-0.075, -0.024] | -0.064 | -0.059 | -0.036 | +0.003 (+0.4) | -0.002 | +0.010 | +0.003 |
| distance from 50d avg | -0.048* [-0.075, -0.023] | -0.072 | -0.044 | -0.036 | -0.007 (-1.1) | -0.010 | -0.017 | +0.004 |
| SPY 1-month return | -0.044 [-0.085, -0.005] | -0.091 | -0.030 | -0.022 | - | - | - | - |
| ATR % | +0.044* [+0.012, +0.078] | +0.045 | +0.057 | +0.033 | +0.006 (+0.6) | +0.002 | +0.023 | -0.003 |
| RSI(14) | -0.043* [-0.071, -0.021] | -0.072 | -0.041 | -0.024 | -0.003 (-0.4) | -0.001 | -0.022 | +0.011 |
| +DI minus -DI | -0.039* [-0.066, -0.015] | -0.061 | -0.039 | -0.022 | -0.005 (-0.9) | -0.001 | -0.026 | +0.008 |
| Chaikin money flow | -0.037* [-0.059, -0.016] | -0.060 | -0.036 | -0.020 | -0.003 (-0.6) | -0.008 | -0.010 | +0.008 |
| 1-month return | -0.036* [-0.065, -0.009] | -0.073 | -0.030 | -0.015 | -0.009 (-1.4) | -0.014 | -0.018 | +0.004 |
| distance from 52w low | -0.035* [-0.060, -0.012] | -0.056 | -0.027 | -0.027 | +0.005 (+0.7) | +0.002 | +0.011 | +0.002 |
| 50d/200d avg ratio (golden cross) | -0.035* [-0.056, -0.011] | -0.032 | -0.050 | -0.028 | +0.007 (+0.9) | +0.003 | +0.019 | -0.000 |
| SPY 1-week return | -0.035 [-0.074, +0.007] | -0.068 | -0.016 | -0.023 | - | - | - | - |
| Stochastic %K | -0.035* [-0.060, -0.009] | -0.075 | -0.018 | -0.016 | -0.003 (-0.4) | -0.006 | -0.013 | +0.010 |
| avg price-target change, 21 sessions | -0.034* [-0.051, -0.016] | -0.016 | -0.044 | -0.035 | -0.002 (-0.3) | -0.003 | -0.000 | -0.002 |
| Bollinger %B | -0.033* [-0.060, -0.009] | -0.069 | -0.024 | -0.014 | -0.004 (-0.7) | -0.001 | -0.023 | +0.009 |
| z-score vs 20d mean | -0.033* [-0.060, -0.009] | -0.069 | -0.024 | -0.014 | -0.004 (-0.7) | -0.001 | -0.023 | +0.009 |
| RSI(2) | -0.033* [-0.059, -0.008] | -0.069 | -0.008 | -0.025 | -0.007 (-1.2) | -0.004 | -0.014 | -0.002 |
| realised vol 60d | +0.033* [+0.006, +0.061] | +0.027 | +0.051 | +0.024 | +0.006 (+0.6) | +0.004 | +0.017 | -0.002 |
| distance from 20d avg | -0.033* [-0.061, -0.005] | -0.073 | -0.016 | -0.016 | -0.007 (-1.2) | -0.011 | -0.016 | +0.004 |
| 12-month return | -0.032* [-0.054, -0.010] | -0.035 | -0.050 | -0.020 | +0.016 (+2.1) | +0.019 | +0.019 | +0.011 |
| realised vol 20d | +0.032* [+0.006, +0.062] | +0.032 | +0.044 | +0.023 | +0.004 (+0.5) | -0.001 | +0.018 | -0.003 |
| intraday return 21d | -0.031* [-0.054, -0.008] | -0.060 | -0.026 | -0.015 | -0.006 (-1.0) | -0.012 | -0.017 | +0.009 |
| intraday return 5d | -0.029* [-0.050, -0.003] | -0.061 | -0.020 | -0.012 | -0.005 (-0.8) | -0.004 | -0.020 | +0.008 |
| 1-week return | -0.029 [-0.057, -0.002] | -0.069 | -0.017 | -0.009 | -0.007 (-1.1) | -0.013 | -0.020 | +0.010 |
| Argos multi-timeframe confluence | -0.026 [-0.054, -0.000] | - | - | -0.026 | -0.002 (-0.2) | - | - | -0.002 |
| 1-day return | -0.026 [-0.054, +0.005] | -0.061 | +0.012 | -0.028 | -0.010 (-1.7) | -0.008 | -0.005 | -0.017 |
| vol percentile (1y) | +0.026 [-0.003, +0.058] | +0.029 | +0.033 | +0.019 | -0.001 (-0.2) | -0.009 | +0.005 | +0.003 |
| 2-week return | -0.024 [-0.052, +0.003] | -0.061 | -0.012 | -0.007 | -0.007 (-1.0) | -0.008 | -0.021 | +0.007 |
| avg price-target change, 5 sessions | -0.024* [-0.037, -0.010] | -0.008 | -0.037 | -0.023 | -0.004 (-0.9) | -0.004 | -0.008 | -0.000 |
| dollar volume (log) | -0.024 [-0.050, +0.004] | -0.021 | -0.010 | -0.032 | -0.010 (-2.6) | -0.014 | -0.014 | -0.003 |
| Argos rule-based technical score (no Kronos) | -0.023 [-0.048, +0.004] | - | - | -0.023 | +0.001 (+0.1) | - | - | +0.001 |
| sessions to next earnings | -0.022* [-0.042, -0.002] | -0.035 | -0.011 | -0.020 | -0.013 (-3.2) | -0.015 | -0.012 | -0.011 |
| Argos indicator skew (clean) | -0.021 [-0.045, +0.005] | - | - | -0.021 | -0.000 (-0.0) | - | - | -0.000 |
| VIX 1-week change | +0.021 [-0.023, +0.061] | +0.103 | -0.011 | -0.017 | - | - | - | - |
| Argos indicator skew (as fed in weekly backtests) | -0.020 [-0.045, +0.004] | - | - | -0.020 | +0.002 (+0.2) | - | - | +0.002 |
| sessions since earnings | +0.020 [-0.000, +0.038] | +0.037 | +0.010 | +0.015 | +0.007 (+1.8) | +0.012 | +0.005 | +0.003 |
| Argos composite net (clean) | -0.020 [-0.045, +0.004] | - | - | -0.020 | +0.002 (+0.2) | - | - | +0.002 |
| vol 5d / 60d | +0.017 [-0.007, +0.038] | +0.026 | +0.021 | +0.007 | +0.000 (+0.0) | -0.010 | +0.020 | -0.006 |
| 12-1 momentum | -0.016 [-0.038, +0.007] | -0.001 | -0.038 | -0.013 | +0.020 (+2.5) | +0.025 | +0.023 | +0.011 |
| overnight return 5d | -0.016 [-0.044, +0.012] | -0.033 | -0.031 | +0.006 | -0.006 (-1.1) | -0.010 | -0.006 | -0.002 |
| idiosyncratic vol 60d | +0.016 [-0.005, +0.036] | +0.005 | +0.049 | -0.001 | +0.004 (+0.6) | +0.007 | +0.017 | -0.009 |
| max daily gain, 21d | +0.015 [-0.006, +0.041] | -0.002 | +0.030 | +0.017 | +0.002 (+0.2) | +0.000 | +0.010 | -0.004 |
| 3m return minus SPY | -0.015* [-0.028, -0.003] | -0.006 | -0.018 | -0.019 | -0.007 (-1.0) | -0.004 | -0.008 | -0.009 |
| overnight return 21d | -0.014 [-0.046, +0.010] | -0.038 | -0.008 | -0.002 | -0.007 (-1.5) | -0.007 | -0.007 | -0.008 |
| EPS surprise (last 5 sessions only) | +0.012 [-0.007, +0.034] | +0.012 | +0.026 | +0.002 | +0.005 (+0.4) | -0.001 | +0.031 | -0.010 |
| MACD histogram | -0.011 [-0.037, +0.019] | -0.046 | -0.001 | +0.007 | -0.006 (-1.0) | -0.013 | -0.012 | +0.007 |
| 1m return minus SPY | -0.006 [-0.018, +0.004] | -0.010 | -0.015 | +0.001 | -0.009 (-1.4) | -0.014 | -0.018 | +0.004 |
| return skew 60d | -0.006 [-0.020, +0.007] | -0.008 | -0.009 | -0.003 | -0.003 (-0.8) | +0.006 | -0.015 | -0.002 |
| ADX (trend strength) | -0.005 [-0.020, +0.012] | -0.011 | -0.018 | +0.010 | +0.001 (+0.2) | -0.008 | -0.003 | +0.014 |
| last earnings-day reaction | -0.004 [-0.009, +0.002] | -0.002 | -0.004 | -0.005 | +0.006 (+1.8) | +0.010 | +0.003 | +0.003 |
| beta 60d | -0.003 [-0.016, +0.011] | +0.003 | -0.009 | -0.004 | +0.005 (+0.5) | -0.002 | +0.020 | +0.001 |
| last EPS surprise % | +0.003 [-0.006, +0.012] | -0.007 | +0.008 | +0.007 | +0.015* (+4.2) | +0.006 | +0.029 | +0.011 |
| net analyst upgrades, 21 sessions | +0.003 [-0.005, +0.009] | +0.003 | +0.002 | +0.003 | +0.002 (+0.7) | +0.003 | -0.002 | +0.004 |
| volume z-score | +0.002 [-0.020, +0.023] | +0.037 | -0.049 | +0.012 | +0.008 (+2.2) | +0.007 | +0.004 | +0.011 |
| net analyst upgrades, 5 sessions | -0.001 [-0.007, +0.005] | -0.003 | +0.001 | -0.002 | -0.001 (-0.5) | -0.001 | +0.001 | -0.004 |
| earnings reaction (last 5 sessions only) | +0.000 [-0.016, +0.019] | +0.004 | +0.004 | -0.005 | +0.025 (+1.9) | -0.008 | +0.049 | +0.031 |
| 1w return minus SPY | -0.000 [-0.011, +0.011] | -0.010 | -0.014 | +0.015 | -0.007 (-1.1) | -0.013 | -0.020 | +0.010 |

### Horizon 1m

| Signal | when? within-stock IC [95% CI] | 2010-15 | 2016-20 | 2021-26 | which stock? cross-sec IC (t) | 2010-15 | 2016-20 | 2021-26 |
|---|---|---:|---:|---:|---|---:|---:|---:|
| SPY distance from 200d avg | -0.098* [-0.156, -0.040] | -0.102 | -0.192 | -0.045 | - | - | - | - |
| VIX level | +0.094* [+0.042, +0.148] | +0.132 | +0.119 | +0.044 | - | - | - | - |
| distance from 200d avg | -0.084* [-0.120, -0.050] | -0.084 | -0.118 | -0.063 | +0.001 (+0.1) | -0.002 | +0.013 | -0.006 |
| distance from 52w high | -0.084* [-0.121, -0.051] | -0.090 | -0.120 | -0.056 | -0.010 (-0.7) | -0.010 | -0.033 | +0.010 |
| distance from 50d avg | -0.080* [-0.115, -0.052] | -0.084 | -0.084 | -0.076 | -0.011 (-0.9) | -0.008 | -0.016 | -0.008 |
| 6-month return | -0.080* [-0.113, -0.046] | -0.071 | -0.112 | -0.065 | +0.000 (+0.0) | -0.003 | +0.017 | -0.011 |
| 3-month return | -0.076* [-0.112, -0.037] | -0.051 | -0.104 | -0.075 | -0.006 (-0.5) | +0.000 | +0.007 | -0.024 |
| VIX percentile (1y) | +0.073* [+0.026, +0.125] | +0.103 | +0.078 | +0.049 | - | - | - | - |
| ATR % | +0.069* [+0.027, +0.113] | +0.080 | +0.122 | +0.021 | +0.024 (+1.4) | +0.020 | +0.067 | -0.008 |
| SPY 1-month return | -0.069* [-0.120, -0.026] | -0.109 | -0.035 | -0.065 | - | - | - | - |
| RSI(14) | -0.069* [-0.096, -0.042] | -0.080 | -0.081 | -0.052 | -0.006 (-0.5) | -0.004 | -0.023 | +0.007 |
| 1-month return | -0.065* [-0.096, -0.036] | -0.085 | -0.060 | -0.055 | -0.011 (-1.0) | -0.008 | -0.021 | -0.005 |
| +DI minus -DI | -0.064* [-0.094, -0.038] | -0.068 | -0.075 | -0.054 | -0.008 (-0.8) | -0.003 | -0.026 | +0.002 |
| 12-month return | -0.060* [-0.093, -0.026] | -0.048 | -0.120 | -0.029 | +0.016 (+1.2) | +0.028 | +0.015 | +0.005 |
| realised vol 60d | +0.059* [+0.017, +0.100] | +0.066 | +0.121 | +0.008 | +0.023 (+1.3) | +0.022 | +0.060 | -0.009 |
| distance from 20d avg | -0.056* [-0.083, -0.029] | -0.076 | -0.059 | -0.042 | -0.008 (-0.7) | -0.005 | -0.019 | -0.003 |
| dollar volume (log) | -0.055* [-0.093, -0.018] | -0.045 | -0.015 | -0.083 | -0.031* (-4.0) | -0.037 | -0.034 | -0.022 |
| 50d/200d avg ratio (golden cross) | -0.055* [-0.089, -0.020] | -0.050 | -0.091 | -0.035 | +0.003 (+0.2) | -0.000 | +0.022 | -0.009 |
| Bollinger %B | -0.055* [-0.080, -0.031] | -0.071 | -0.065 | -0.036 | -0.008 (-0.7) | -0.007 | -0.022 | +0.004 |
| z-score vs 20d mean | -0.055* [-0.080, -0.031] | -0.071 | -0.065 | -0.036 | -0.008 (-0.7) | -0.007 | -0.022 | +0.004 |
| avg price-target change, 21 sessions | -0.053* [-0.085, -0.025] | -0.023 | -0.073 | -0.052 | -0.011 (-1.2) | -0.010 | -0.014 | -0.010 |
| realised vol 20d | +0.050* [+0.014, +0.088] | +0.057 | +0.097 | +0.011 | +0.018 (+1.1) | +0.011 | +0.059 | -0.009 |
| Stochastic %K | -0.049* [-0.075, -0.028] | -0.071 | -0.058 | -0.028 | -0.005 (-0.5) | -0.008 | -0.019 | +0.010 |
| distance from 52w low | -0.048* [-0.083, -0.011] | -0.064 | -0.048 | -0.037 | +0.012 (+1.0) | +0.009 | +0.036 | -0.006 |
| 2-week return | -0.046* [-0.073, -0.022] | -0.064 | -0.051 | -0.032 | -0.008 (-0.7) | -0.005 | -0.019 | -0.002 |
| Chaikin money flow | -0.046* [-0.072, -0.022] | -0.056 | -0.045 | -0.040 | +0.001 (+0.1) | -0.003 | +0.000 | +0.007 |
| overnight return 21d | -0.042* [-0.078, -0.009] | -0.051 | -0.031 | -0.044 | -0.017 (-1.7) | -0.006 | -0.010 | -0.035 |
| sessions since earnings | +0.042* [+0.017, +0.067] | +0.052 | +0.027 | +0.045 | +0.006 (+0.8) | +0.009 | +0.009 | -0.001 |
| sessions to next earnings | -0.041* [-0.065, -0.017] | -0.047 | -0.026 | -0.048 | -0.014 (-1.8) | -0.015 | -0.013 | -0.013 |
| avg price-target change, 5 sessions | -0.040* [-0.067, -0.020] | -0.018 | -0.054 | -0.041 | -0.008 (-1.1) | -0.012 | -0.009 | -0.004 |
| SPY 1-week return | -0.040* [-0.076, -0.010] | -0.063 | -0.048 | -0.019 | - | - | - | - |
| intraday return 21d | -0.037* [-0.062, -0.012] | -0.062 | -0.040 | -0.019 | -0.001 (-0.1) | -0.008 | -0.014 | +0.019 |
| 1-week return | -0.035* [-0.058, -0.015] | -0.061 | -0.038 | -0.016 | -0.009 (-0.8) | -0.011 | -0.017 | -0.001 |
| Argos rule-based technical score (no Kronos) | -0.034 [-0.079, +0.008] | - | - | -0.034 | +0.009 (+0.4) | - | - | +0.009 |
| Argos multi-timeframe confluence | -0.034 [-0.080, +0.007] | - | - | -0.034 | +0.008 (+0.4) | - | - | +0.008 |
| 12-1 momentum | -0.033 [-0.065, -0.003] | -0.011 | -0.087 | -0.014 | +0.019 (+1.4) | +0.032 | +0.021 | +0.005 |
| Argos indicator skew (clean) | -0.033 [-0.076, +0.006] | - | - | -0.033 | +0.007 (+0.4) | - | - | +0.007 |
| RSI(2) | -0.032* [-0.054, -0.010] | -0.043 | -0.038 | -0.021 | -0.006 (-0.6) | -0.006 | -0.013 | -0.000 |
| vol percentile (1y) | +0.031 [-0.006, +0.068] | +0.024 | +0.074 | +0.006 | -0.003 (-0.4) | -0.017 | +0.011 | -0.002 |
| intraday return 5d | -0.028* [-0.051, -0.010] | -0.043 | -0.033 | -0.015 | -0.004 (-0.4) | -0.006 | -0.013 | +0.007 |
| idiosyncratic vol 60d | +0.028 [-0.002, +0.060] | +0.031 | +0.100 | -0.025 | +0.019 (+1.3) | +0.029 | +0.053 | -0.021 |
| 3m return minus SPY | -0.028* [-0.047, -0.008] | -0.006 | -0.020 | -0.046 | -0.006 (-0.5) | +0.000 | +0.007 | -0.024 |
| Argos composite net (clean) | -0.027 [-0.069, +0.011] | - | - | -0.027 | +0.006 (+0.3) | - | - | +0.006 |
| max daily gain, 21d | +0.027 [-0.006, +0.060] | +0.023 | +0.071 | -0.002 | +0.012 (+0.9) | +0.014 | +0.038 | -0.012 |
| Argos indicator skew (as fed in weekly backtests) | -0.026 [-0.068, +0.011] | - | - | -0.026 | +0.007 (+0.3) | - | - | +0.007 |
| 1-day return | -0.026 [-0.052, -0.002] | -0.038 | -0.027 | -0.017 | -0.006 (-0.6) | -0.007 | -0.008 | -0.005 |
| 1m return minus SPY | -0.023* [-0.040, -0.008] | -0.011 | -0.033 | -0.024 | -0.011 (-1.0) | -0.008 | -0.021 | -0.005 |
| MACD histogram | -0.020 [-0.049, +0.006] | -0.049 | -0.025 | +0.001 | -0.003 (-0.2) | -0.004 | -0.014 | +0.008 |
| overnight return 5d | -0.019 [-0.044, +0.004] | -0.044 | -0.026 | +0.003 | -0.005 (-0.5) | -0.005 | -0.004 | -0.006 |
| EPS surprise (last 5 sessions only) | +0.019 [-0.005, +0.043] | -0.032 | +0.034 | +0.046 | +0.014 (+0.5) | -0.028 | +0.048 | +0.020 |
| ADX (trend strength) | -0.017 [-0.036, +0.004] | -0.032 | -0.027 | +0.001 | -0.001 (-0.2) | -0.020 | +0.012 | +0.007 |
| vol 5d / 60d | +0.015 [-0.008, +0.042] | +0.017 | +0.011 | +0.017 | +0.002 (+0.3) | -0.010 | +0.015 | +0.004 |
| last earnings-day reaction | -0.014* [-0.022, -0.004] | -0.011 | -0.013 | -0.016 | +0.001 (+0.2) | +0.012 | -0.002 | -0.008 |
| VIX 1-week change | +0.011 [-0.023, +0.044] | +0.046 | -0.009 | -0.000 | - | - | - | - |
| volume z-score | +0.010 [-0.010, +0.030] | +0.014 | -0.024 | +0.032 | +0.004 (+0.6) | -0.004 | +0.001 | +0.014 |
| return skew 60d | -0.009 [-0.026, +0.006] | -0.008 | -0.018 | -0.004 | -0.006 (-0.9) | +0.007 | -0.021 | -0.007 |
| 1w return minus SPY | -0.008 [-0.019, +0.004] | -0.012 | -0.016 | +0.001 | -0.009 (-0.8) | -0.011 | -0.017 | -0.001 |
| earnings reaction (last 5 sessions only) | +0.007 [-0.009, +0.023] | +0.008 | +0.016 | +0.001 | +0.029 (+1.2) | +0.014 | +0.048 | +0.026 |
| net analyst upgrades, 21 sessions | +0.007 [-0.003, +0.018] | +0.009 | -0.006 | +0.015 | +0.001 (+0.1) | +0.010 | -0.017 | +0.010 |
| last EPS surprise % | +0.004 [-0.009, +0.016] | -0.021 | +0.016 | +0.013 | +0.018 (+2.7) | +0.003 | +0.043 | +0.012 |
| net analyst upgrades, 5 sessions | +0.002 [-0.005, +0.009] | +0.000 | -0.006 | +0.008 | -0.002 (-0.4) | -0.001 | -0.010 | +0.003 |
| beta 60d | -0.001 [-0.024, +0.023] | +0.008 | -0.022 | +0.007 | +0.015 (+0.8) | -0.002 | +0.052 | +0.002 |

### Horizon 3m

| Signal | when? within-stock IC [95% CI] | 2010-15 | 2016-20 | 2021-26 | which stock? cross-sec IC (t) | 2010-15 | 2016-20 | 2021-26 |
|---|---|---:|---:|---:|---|---:|---:|---:|
| VIX level | +0.109* [+0.033, +0.178] | +0.145 | +0.194 | +0.001 | - | - | - | - |
| SPY distance from 200d avg | -0.108* [-0.189, -0.025] | -0.132 | -0.232 | -0.026 | - | - | - | - |
| dollar volume (log) | -0.100* [-0.154, -0.036] | -0.084 | -0.039 | -0.144 | -0.059* (-4.3) | -0.068 | -0.065 | -0.044 |
| distance from 52w high | -0.100* [-0.147, -0.054] | -0.109 | -0.160 | -0.051 | -0.019 (-0.8) | -0.024 | -0.038 | +0.002 |
| distance from 200d avg | -0.094* [-0.140, -0.047] | -0.117 | -0.139 | -0.048 | +0.001 (+0.1) | -0.017 | +0.035 | -0.009 |
| ATR % | +0.094* [+0.023, +0.164] | +0.112 | +0.201 | -0.008 | +0.043 (+1.3) | +0.039 | +0.102 | -0.004 |
| 12-month return | -0.089* [-0.132, -0.050] | -0.073 | -0.185 | -0.038 | +0.013 (+0.6) | +0.018 | +0.024 | -0.002 |
| distance from 50d avg | -0.087* [-0.130, -0.039] | -0.078 | -0.109 | -0.079 | -0.010 (-0.5) | -0.011 | +0.015 | -0.032 |
| 3-month return | -0.084* [-0.136, -0.031] | -0.070 | -0.134 | -0.059 | -0.008 (-0.4) | -0.012 | +0.022 | -0.030 |
| 6-month return | -0.081* [-0.126, -0.039] | -0.114 | -0.117 | -0.034 | -0.004 (-0.2) | -0.027 | +0.033 | -0.012 |
| RSI(14) | -0.078* [-0.114, -0.036] | -0.077 | -0.099 | -0.064 | -0.012 (-0.6) | -0.017 | +0.010 | -0.026 |
| realised vol 20d | +0.078* [+0.019, +0.135] | +0.101 | +0.168 | -0.011 | +0.033 (+1.1) | +0.028 | +0.086 | -0.009 |
| realised vol 60d | +0.076 [+0.005, +0.146] | +0.090 | +0.185 | -0.022 | +0.042 (+1.3) | +0.038 | +0.100 | -0.006 |
| +DI minus -DI | -0.072* [-0.106, -0.028] | -0.061 | -0.096 | -0.062 | -0.013 (-0.7) | -0.011 | +0.004 | -0.032 |
| 1-month return | -0.071* [-0.106, -0.031] | -0.067 | -0.080 | -0.068 | -0.011 (-0.5) | -0.008 | +0.008 | -0.031 |
| VIX percentile (1y) | +0.069 [-0.003, +0.132] | +0.121 | +0.131 | -0.012 | - | - | - | - |
| distance from 20d avg | -0.064* [-0.094, -0.029] | -0.068 | -0.061 | -0.063 | -0.008 (-0.4) | -0.006 | +0.006 | -0.022 |
| SPY 1-month return | -0.064* [-0.108, -0.011] | -0.080 | -0.099 | -0.028 | - | - | - | - |
| Bollinger %B | -0.062* [-0.088, -0.027] | -0.065 | -0.070 | -0.055 | -0.012 (-0.6) | -0.014 | +0.003 | -0.022 |
| z-score vs 20d mean | -0.062* [-0.088, -0.027] | -0.065 | -0.070 | -0.055 | -0.012 (-0.6) | -0.014 | +0.003 | -0.022 |
| 12-1 momentum | -0.060* [-0.099, -0.023] | -0.047 | -0.146 | -0.011 | +0.016 (+0.7) | +0.021 | +0.023 | +0.006 |
| 50d/200d avg ratio (golden cross) | -0.058* [-0.098, -0.020] | -0.095 | -0.101 | -0.005 | +0.005 (+0.3) | -0.017 | +0.037 | +0.001 |
| avg price-target change, 21 sessions | -0.058* [-0.097, -0.021] | -0.025 | -0.090 | -0.051 | -0.014 (-1.0) | -0.023 | +0.004 | -0.024 |
| Stochastic %K | -0.054* [-0.077, -0.022] | -0.064 | -0.058 | -0.043 | -0.007 (-0.4) | -0.014 | +0.002 | -0.009 |
| 2-week return | -0.054* [-0.079, -0.023] | -0.055 | -0.051 | -0.054 | -0.007 (-0.3) | -0.006 | +0.002 | -0.016 |
| Chaikin money flow | -0.052* [-0.080, -0.024] | -0.060 | -0.052 | -0.047 | +0.002 (+0.1) | -0.005 | +0.025 | -0.011 |
| distance from 52w low | -0.050 [-0.101, -0.008] | -0.108 | -0.059 | -0.003 | +0.022 (+1.0) | +0.002 | +0.071 | -0.001 |
| avg price-target change, 5 sessions | -0.047* [-0.078, -0.021] | -0.023 | -0.067 | -0.045 | -0.010 (-0.8) | -0.011 | -0.003 | -0.016 |
| intraday return 21d | -0.047* [-0.075, -0.015] | -0.063 | -0.041 | -0.039 | +0.009 (+0.5) | +0.003 | +0.023 | +0.004 |
| vol percentile (1y) | +0.044 [-0.012, +0.101] | +0.067 | +0.133 | -0.035 | -0.010 (-0.7) | -0.012 | -0.010 | -0.008 |
| 1-week return | -0.043* [-0.061, -0.019] | -0.049 | -0.046 | -0.037 | -0.007 (-0.4) | -0.006 | -0.003 | -0.012 |
| max daily gain, 21d | +0.042 [-0.008, +0.091] | +0.062 | +0.116 | -0.030 | +0.022 (+0.9) | +0.023 | +0.065 | -0.015 |
| overnight return 21d | -0.037 [-0.072, -0.003] | -0.010 | -0.061 | -0.039 | -0.027 (-1.5) | -0.016 | -0.016 | -0.050 |
| RSI(2) | -0.036* [-0.056, -0.013] | -0.048 | -0.037 | -0.028 | -0.008 (-0.5) | -0.010 | -0.002 | -0.012 |
| SPY 1-week return | -0.036* [-0.064, -0.002] | -0.058 | -0.055 | -0.008 | - | - | - | - |
| Argos multi-timeframe confluence | -0.036 [-0.094, +0.022] | - | - | -0.036 | +0.010 (+0.2) | - | - | +0.010 |
| 3m return minus SPY | -0.034* [-0.061, -0.006] | -0.024 | -0.014 | -0.054 | -0.008 (-0.4) | -0.012 | +0.022 | -0.030 |
| earnings reaction (last 5 sessions only) | -0.033* [-0.051, -0.014] | -0.032 | -0.030 | -0.035 | -0.007 (-0.2) | -0.026 | +0.021 | -0.014 |
| intraday return 5d | -0.032* [-0.050, -0.012] | -0.045 | -0.028 | -0.026 | +0.003 (+0.2) | -0.001 | +0.005 | +0.005 |
| idiosyncratic vol 60d | +0.032 [-0.022, +0.083] | +0.038 | +0.131 | -0.048 | +0.035 (+1.3) | +0.046 | +0.085 | -0.022 |
| Argos rule-based technical score (no Kronos) | -0.030 [-0.082, +0.021] | - | - | -0.030 | +0.007 (+0.2) | - | - | +0.007 |
| 1m return minus SPY | -0.030* [-0.053, -0.008] | -0.010 | -0.017 | -0.052 | -0.011 (-0.5) | -0.008 | +0.008 | -0.031 |
| MACD histogram | -0.030* [-0.053, -0.004] | -0.036 | -0.018 | -0.033 | -0.005 (-0.3) | -0.002 | -0.008 | -0.006 |
| 1-day return | -0.028* [-0.046, -0.008] | -0.043 | -0.023 | -0.020 | -0.010 (-0.5) | -0.010 | -0.002 | -0.017 |
| Argos indicator skew (clean) | -0.028 [-0.074, +0.019] | - | - | -0.028 | +0.006 (+0.2) | - | - | +0.006 |
| vol 5d / 60d | +0.027* [+0.002, +0.049] | +0.030 | +0.042 | +0.013 | -0.002 (-0.2) | -0.012 | +0.003 | +0.003 |
| overnight return 5d | -0.025* [-0.045, -0.003] | -0.015 | -0.045 | -0.019 | -0.013 (-0.7) | -0.009 | -0.007 | -0.024 |
| return skew 60d | -0.024 [-0.046, +0.000] | -0.010 | -0.051 | -0.015 | -0.011 (-0.9) | +0.005 | -0.028 | -0.014 |
| last earnings-day reaction | -0.024* [-0.038, -0.009] | -0.015 | -0.025 | -0.029 | -0.001 (-0.1) | +0.011 | -0.001 | -0.013 |
| Argos composite net (clean) | -0.022 [-0.071, +0.026] | - | - | -0.022 | +0.006 (+0.2) | - | - | +0.006 |
| Argos indicator skew (as fed in weekly backtests) | -0.022 [-0.070, +0.027] | - | - | -0.022 | +0.007 (+0.2) | - | - | +0.007 |
| 1w return minus SPY | -0.015* [-0.029, -0.003] | -0.007 | -0.013 | -0.022 | -0.007 (-0.4) | -0.006 | -0.003 | -0.012 |
| ADX (trend strength) | -0.015 [-0.041, +0.014] | -0.030 | -0.006 | -0.010 | -0.001 (-0.1) | -0.018 | +0.027 | -0.007 |
| VIX 1-week change | +0.013 [-0.014, +0.040] | +0.038 | +0.003 | +0.002 | - | - | - | - |
| net analyst upgrades, 21 sessions | +0.007 [-0.004, +0.017] | -0.011 | -0.002 | +0.021 | -0.002 (-0.2) | +0.001 | -0.021 | +0.012 |
| sessions since earnings | +0.006 [-0.018, +0.029] | +0.017 | +0.011 | -0.005 | -0.005 (-0.4) | -0.013 | -0.005 | +0.004 |
| EPS surprise (last 5 sessions only) | +0.006 [-0.020, +0.028] | -0.039 | +0.027 | +0.024 | +0.002 (+0.0) | -0.025 | +0.058 | -0.017 |
| volume z-score | +0.005 [-0.016, +0.024] | +0.008 | -0.010 | +0.013 | +0.003 (+0.3) | -0.001 | +0.003 | +0.008 |
| net analyst upgrades, 5 sessions | +0.003 [-0.003, +0.010] | -0.001 | -0.003 | +0.010 | -0.002 (-0.2) | +0.003 | -0.015 | +0.005 |
| beta 60d | +0.003 [-0.029, +0.032] | +0.024 | -0.032 | +0.012 | +0.027 (+0.8) | -0.008 | +0.081 | +0.014 |
| sessions to next earnings | -0.001 [-0.028, +0.022] | +0.005 | -0.011 | +0.001 | +0.002 (+0.1) | +0.012 | +0.010 | -0.015 |
| last EPS surprise % | -0.001 [-0.019, +0.018] | -0.031 | +0.021 | +0.007 | +0.018 (+1.4) | +0.000 | +0.057 | +0.003 |

## C. Does a signal's past IC predict its later IC?

For each price signal: IC measured on 2010-2019 against IC measured on 2020-2026 (within-stock, raw return). If past performance carried over, the two would line up.

| Horizon | correlation across signals | signals with the same sign in both halves | mean abs IC 2010-19 | mean abs IC 2020-26 |
|---|---:|---:|---:|---:|
| 1w | +0.71 | 80% of 41 | 0.044 | 0.022 |
| 1m | +0.90 | 95% of 41 | 0.061 | 0.043 |
| 3m | +0.90 | 100% of 41 | 0.074 | 0.056 |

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

