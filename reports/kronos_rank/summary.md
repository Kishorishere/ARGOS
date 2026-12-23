# Part L: Kronos rank information, confirmatory test (pre-registered 2026-12-11)

Forecast journals: `logs/kronos_rank/` (1274 forecasts). Kronos-base, the desk's own call (64-bar context, 5 samples, pred_len 10). The forecast used is `swing_horizon_pct`: the mean forecast close over bars 5-10, as a % of the last close. Zero LLM tokens. W2 has 936 of the 936 planned forecasts.

Samples per forecast: {2: 3, 3: 3, 4: 6, 5: 1262} (5 requested).

## W2 primary: 2025-09-01 to 2026-05-25, all 24 tickers (new dates, rising market)

n = 936 forecasts, 24 tickers, 39 weekly dates (2025-09-01 to 2026-05-25). Mean realised next-week return +0.63%, share of weeks up 50%, share of forecasts negative 59%.

**PRIMARY. Pooled rank correlation, forecast vs realised next-week return: -0.051, 95% CI [-0.147, +0.052] (dates resampled).** Pre-registered success (lower bound above 0): **NO**.

- Ranking stocks within a week: mean per-date rank IC -0.027, t = -0.64 over 39 dates, positive on 41% of dates.
- After removing ticker and date means: +0.012 [-0.083, +0.107].
- Timing the group (date-average forecast vs date-average return): -0.109 (p = 0.509, n = 39 dates).
- Against the 21-bar return: +0.024 [-0.071, +0.121].

| Forecast quintile (by z) | n | mean z | mean next-1w % | share up | share >= +2% | share <= -2% |
|---|---:|---:|---:|---:|---:|---:|
| Q1 most bearish | 188 | -1.29 | +1.14 | 50% | 33% | 25% |
| Q2 | 187 | -0.53 | +0.82 | 51% | 35% | 27% |
| Q3 | 187 | -0.15 | +0.77 | 57% | 34% | 25% |
| Q4 | 187 | +0.22 | -0.22 | 40% | 28% | 36% |
| Q5 most bullish | 187 | +1.24 | +0.63 | 53% | 34% | 34% |

Top minus bottom quintile: -0.56 pts, 95% CI [-2.48, +1.17].

Fixed rule (long if z >= +0.5, short if z <= -0.5): 469 trades of 936 (50%). Direction right 246/469 = 52.5% [47.6, 57.1] (binomial p = 0.310); mean signed return -0.26% per trade [-1.15, +0.53], gross.
- Longs: 180, right 54%, mean +0.75%. Shorts: 289, right 51%, mean -0.90%.

| Weekly book (gross, no costs) | mean weekly % | t | weeks > 0 |
|---|---:|---:|---:|
| long top third / short bottom third by forecast | -0.76 | -1.17 | 31% |
| long if forecast up, short if down | -0.34 | -1.27 | 31% |
| hold every stock long (benchmark) | +0.63 | 1.55 | 54% |

| Compared with (negated, so positive = reversal works) | its rank corr. with next 1w | its rank corr. with Kronos | Kronos given it (partial) | it given Kronos (partial) |
|---|---:|---:|---:|---:|
| RSI(14) | -0.014 | +0.679 | -0.055 | +0.027 |
| z-score vs 20-day mean | -0.003 | +0.592 | -0.061 | +0.034 |
| distance from 64-bar mean | -0.014 | +0.666 | -0.055 | +0.027 |
| 5-day return | -0.057 | +0.436 | -0.029 | -0.039 |

Kronos after removing all four simple features: partial rank correlation -0.053 (naive p = 0.1020).

Desk soft accuracy of the fixed rule: 51% against 72% for always-HOLD (a forecaster who knew every sign and always traded would score 62%).

## W2, the 11 tickers of the exploratory set (new dates only)

n = 429 forecasts, 11 tickers, 39 weekly dates (2025-09-01 to 2026-05-25). Mean realised next-week return +0.87%, share of weeks up 52%, share of forecasts negative 61%.

Pooled rank correlation, forecast vs realised next-week return: **+0.001**, 95% CI [-0.140, +0.135] (dates resampled).

- Ranking stocks within a week: mean per-date rank IC -0.010, t = -0.18 over 39 dates, positive on 56% of dates.
- After removing ticker and date means: +0.037 [-0.068, +0.138].
- Timing the group (date-average forecast vs date-average return): -0.045 (p = 0.786, n = 39 dates).
- Against the 21-bar return: +0.050 [-0.084, +0.188].

| Forecast quintile (by z) | n | mean z | mean next-1w % | share up | share >= +2% | share <= -2% |
|---|---:|---:|---:|---:|---:|---:|
| Q1 most bearish | 86 | -1.31 | +1.75 | 56% | 37% | 23% |
| Q2 | 86 | -0.52 | -0.28 | 43% | 29% | 33% |
| Q3 | 86 | -0.17 | +1.20 | 59% | 38% | 27% |
| Q4 | 85 | +0.16 | +0.25 | 45% | 29% | 32% |
| Q5 most bullish | 86 | +1.16 | +1.40 | 56% | 41% | 34% |

Top minus bottom quintile: -0.34 pts, 95% CI [-2.83, +2.78].

Fixed rule (long if z >= +0.5, short if z <= -0.5): 207 trades of 429 (48%). Direction right 111/207 = 53.6% [46.4, 61.0] (binomial p = 0.331); mean signed return +0.14% per trade [-1.12, +1.33], gross.
- Longs: 74, right 57%, mean +1.62%. Shorts: 133, right 52%, mean -0.69%.

| Weekly book (gross, no costs) | mean weekly % | t | weeks > 0 |
|---|---:|---:|---:|
| long top third / short bottom third by forecast | -0.06 | -0.08 | 46% |
| long if forecast up, short if down | -0.13 | -0.30 | 41% |
| hold every stock long (benchmark) | +0.87 | 1.53 | 62% |

| Compared with (negated, so positive = reversal works) | its rank corr. with next 1w | its rank corr. with Kronos | Kronos given it (partial) | it given Kronos (partial) |
|---|---:|---:|---:|---:|
| RSI(14) | -0.022 | +0.710 | +0.023 | -0.032 |
| z-score vs 20-day mean | -0.016 | +0.647 | +0.015 | -0.022 |
| distance from 64-bar mean | -0.001 | +0.672 | +0.002 | -0.001 |
| 5-day return | -0.069 | +0.471 | +0.038 | -0.079 |

Kronos after removing all four simple features: partial rank correlation +0.018 (naive p = 0.7106).

Desk soft accuracy of the fixed rule: 52% against 70% for always-HOLD (a forecaster who knew every sign and always traded would score 65%).

## W2, the 13 new tickers (new dates and new stocks)

n = 507 forecasts, 13 tickers, 39 weekly dates (2025-09-01 to 2026-05-25). Mean realised next-week return +0.43%, share of weeks up 49%, share of forecasts negative 57%.

Pooled rank correlation, forecast vs realised next-week return: **-0.097**, 95% CI [-0.204, +0.008] (dates resampled).

- Ranking stocks within a week: mean per-date rank IC -0.044, t = -0.91 over 39 dates, positive on 44% of dates.
- After removing ticker and date means: -0.014 [-0.137, +0.104].
- Timing the group (date-average forecast vs date-average return): -0.123 (p = 0.455, n = 39 dates).
- Against the 21-bar return: -0.002 [-0.104, +0.098].

| Forecast quintile (by z) | n | mean z | mean next-1w % | share up | share >= +2% | share <= -2% |
|---|---:|---:|---:|---:|---:|---:|
| Q1 most bearish | 103 | -1.27 | +1.00 | 46% | 29% | 25% |
| Q2 | 100 | -0.53 | +1.15 | 58% | 40% | 24% |
| Q3 | 101 | -0.13 | +0.45 | 55% | 34% | 24% |
| Q4 | 101 | +0.28 | -0.49 | 35% | 23% | 39% |
| Q5 most bullish | 102 | +1.28 | +0.02 | 52% | 31% | 34% |

Top minus bottom quintile: -0.98 pts, 95% CI [-3.07, +0.58].

Fixed rule (long if z >= +0.5, short if z <= -0.5): 262 trades of 507 (52%). Direction right 135/262 = 51.5% [46.3, 56.7] (binomial p = 0.665); mean signed return -0.58% per trade [-1.36, +0.16], gross.
- Longs: 106, right 53%, mean +0.15%. Shorts: 156, right 51%, mean -1.07%.

| Weekly book (gross, no costs) | mean weekly % | t | weeks > 0 |
|---|---:|---:|---:|
| long top third / short bottom third by forecast | -1.27 | -1.66 | 46% |
| long if forecast up, short if down | -0.52 | -2.04 | 49% |
| hold every stock long (benchmark) | +0.43 | 1.21 | 54% |

| Compared with (negated, so positive = reversal works) | its rank corr. with next 1w | its rank corr. with Kronos | Kronos given it (partial) | it given Kronos (partial) |
|---|---:|---:|---:|---:|
| RSI(14) | -0.006 | +0.652 | -0.122 | +0.075 |
| z-score vs 20-day mean | +0.010 | +0.545 | -0.122 | +0.076 |
| distance from 64-bar mean | -0.022 | +0.660 | -0.109 | +0.056 |
| 5-day return | -0.046 | +0.405 | -0.086 | -0.007 |

Kronos after removing all four simple features: partial rank correlation -0.114 (naive p = 0.0100).

Desk soft accuracy of the fixed rule: 50% against 74% for always-HOLD (a forecaster who knew every sign and always traded would score 61%).

## W1-new: 2026-06-01 to 2026-11-23, the 13 new tickers (same window as the lead, unseen stocks)

n = 338 forecasts, 13 tickers, 26 weekly dates (2026-06-01 to 2026-11-23). Mean realised next-week return +0.08%, share of weeks up 51%, share of forecasts negative 62%.

Pooled rank correlation, forecast vs realised next-week return: **-0.027**, 95% CI [-0.162, +0.098] (dates resampled).

- Ranking stocks within a week: mean per-date rank IC -0.031, t = -0.44 over 26 dates, positive on 46% of dates.
- After removing ticker and date means: +0.097 [-0.043, +0.220].
- Timing the group (date-average forecast vs date-average return): +0.010 (p = 0.962, n = 26 dates).
- Against the 21-bar return: +0.037 [-0.074, +0.149].

| Forecast quintile (by z) | n | mean z | mean next-1w % | share up | share >= +2% | share <= -2% |
|---|---:|---:|---:|---:|---:|---:|
| Q1 most bearish | 68 | -1.32 | +0.48 | 66% | 34% | 21% |
| Q2 | 67 | -0.63 | -0.44 | 45% | 30% | 42% |
| Q3 | 68 | -0.23 | +0.56 | 54% | 41% | 32% |
| Q4 | 67 | +0.17 | -0.72 | 46% | 27% | 43% |
| Q5 most bullish | 68 | +1.10 | +0.48 | 44% | 34% | 31% |

Top minus bottom quintile: -0.00 pts, 95% CI [-2.41, +2.14].

Fixed rule (long if z >= +0.5, short if z <= -0.5): 183 trades of 338 (54%). Direction right 81/183 = 44.3% [36.7, 53.2] (binomial p = 0.139); mean signed return +0.12% per trade [-0.75, +0.99], gross.
- Longs: 62, right 47%, mean +0.76%. Shorts: 121, right 43%, mean -0.21%.

| Weekly book (gross, no costs) | mean weekly % | t | weeks > 0 |
|---|---:|---:|---:|
| long top third / short bottom third by forecast | -0.08 | -0.07 | 50% |
| long if forecast up, short if down | -0.10 | -0.27 | 54% |
| hold every stock long (benchmark) | +0.08 | 0.18 | 54% |

| Compared with (negated, so positive = reversal works) | its rank corr. with next 1w | its rank corr. with Kronos | Kronos given it (partial) | it given Kronos (partial) |
|---|---:|---:|---:|---:|
| RSI(14) | +0.010 | +0.681 | -0.046 | +0.039 |
| z-score vs 20-day mean | -0.029 | +0.601 | -0.012 | -0.016 |
| distance from 64-bar mean | +0.087 | +0.715 | -0.128 | +0.152 |
| 5-day return | -0.018 | +0.434 | -0.021 | -0.007 |

Kronos after removing all four simple features: partial rank correlation -0.106 (naive p = 0.0513).

Desk soft accuracy of the fixed rule: 46% against 69% for always-HOLD (a forecaster who knew every sign and always traded would score 67%).

# Addendum G: move-size gate with Kronos direction (exploratory; written into the plan before unblinding)

## Addendum G on W2 (24 tickers, new dates)

n = 936 forecasts with a move-size probability (0 unmatched). The gate opens on 10% of rows; always-HOLD scores 72.3% on all rows and 37.1% inside the gate.

| Policy | desk soft accuracy | minus always-HOLD, pts [95% CI] | trades | direction right | scored correct on trades | mean signed return % |
|---|---:|---|---:|---:|---:|---:|
| G: Kronos sign inside the gate | 72.6% | +0.3 [-1.8, +2.5] | 89 | 47% | 40% | -0.02 |
| G+: also |z| >= 0.5 | 72.3% | +0.0 [-1.5, +1.4] | 46 | 41% | 37% | -1.27 |
| control: always BUY inside the gate | 72.9% | +0.5 [-1.5, +2.7] | 89 | 55% | 43% | +2.33 |
| control: always SELL inside the gate | 72.3% | +0.0 [-1.9, +1.9] | 89 | 45% | 37% | -2.33 |
| control: model's own direction inside the gate | 73.0% | +0.6 [-1.4, +2.7] | 89 | 58% | 44% | +0.50 |

- G minus 'always BUY inside the gate': -0.2 pts [-1.8, +1.5].
- G minus 'always SELL inside the gate': +0.3 pts [-1.1, +1.9].
- G minus 'model's own direction inside the gate': -0.3 pts [-1.7, +1.1].

## Addendum G on W1-new (13 unseen tickers)

n = 338 forecasts with a move-size probability (0 unmatched). The gate opens on 12% of rows; always-HOLD scores 68.6% on all rows and 50.0% inside the gate.

| Policy | desk soft accuracy | minus always-HOLD, pts [95% CI] | trades | direction right | scored correct on trades | mean signed return % |
|---|---:|---|---:|---:|---:|---:|
| G: Kronos sign inside the gate | 68.6% | +0.0 [-3.3, +3.3] | 42 | 52% | 50% | +1.60 |
| G+: also |z| >= 0.5 | 68.6% | +0.0 [-2.4, +2.1] | 17 | 53% | 53% | +2.91 |
| control: always BUY inside the gate | 66.3% | -2.4 [-5.6, +1.2] | 42 | 38% | 31% | -1.19 |
| control: always SELL inside the gate | 68.3% | -0.3 [-3.6, +3.0] | 42 | 62% | 48% | +1.19 |
| control: model's own direction inside the gate | 67.8% | -0.9 [-5.0, +3.3] | 42 | 55% | 43% | +1.88 |

- G minus 'always BUY inside the gate': +2.4 pts [-0.3, +5.0].
- G minus 'always SELL inside the gate': +0.3 pts [-2.4, +3.0].
- G minus 'model's own direction inside the gate': +0.9 pts [-1.8, +3.6].

## Exploratory extras (NOT pre-registered)

| Alternative reading of the same journalled forecast path (W2, 24 tickers) | rank corr. with next 1w | with next 1m |
|---|---:|---:|
| swing_horizon_pct (pre-registered) | -0.051 | +0.024 |
| forecast close at bar 5 | -0.055 | +0.030 |
| forecast close at bar 10 | -0.043 | +0.028 |
| short_horizon_pct (bars 1-3) | -0.010 | +0.036 |

Sensitivity (not pre-registered): 8 W2 forecasts were built from fewer than 5 samples because the tunnel dropped calls. Without them the pooled rank correlation is -0.050 [-0.147, +0.052] (n = 928).

