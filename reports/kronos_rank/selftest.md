# SELF-TEST on the 286 exploratory forecasts (not Part L)

## Exploratory set (already seen)

n = 286 forecasts, 11 tickers, 26 weekly dates (2026-06-01 to 2026-11-23). Mean realised next-week return -0.40%, share of weeks up 48%, share of forecasts negative 54%.

**PRIMARY. Pooled rank correlation, forecast vs realised next-week return: +0.238, 95% CI [+0.081, +0.377] (dates resampled).** Pre-registered success (lower bound above 0): **YES**.

- Ranking stocks within a week: mean per-date rank IC +0.130, t = 1.76 over 26 dates, positive on 62% of dates.
- After removing ticker and date means: +0.227 [+0.095, +0.354].
- Timing the group (date-average forecast vs date-average return): +0.307 (p = 0.127, n = 26 dates).
- Against the 21-bar return: +0.197 [+0.069, +0.327].

| Forecast quintile (by z) | n | mean z | mean next-1w % | share up | share >= +2% | share <= -2% |
|---|---:|---:|---:|---:|---:|---:|
| Q1 most bearish | 58 | -0.99 | -1.31 | 47% | 26% | 43% |
| Q2 | 57 | -0.40 | -2.83 | 33% | 18% | 53% |
| Q3 | 57 | -0.08 | -0.23 | 49% | 28% | 33% |
| Q4 | 57 | +0.28 | -0.35 | 49% | 33% | 37% |
| Q5 most bullish | 57 | +1.08 | +2.71 | 63% | 54% | 25% |

Top minus bottom quintile: +3.96 pts, 95% CI [+0.73, +7.19].

Fixed rule (long if z >= +0.5, short if z <= -0.5): 120 trades of 286 (42%). Direction right 70/120 = 58.3% [49.1, 67.1] (binomial p = 0.082); mean signed return +2.20% per trade [+0.69, +3.68], gross.
- Longs: 52, right 63%, mean +2.81%. Shorts: 68, right 54%, mean +1.73%.

| Weekly book (gross, no costs) | mean weekly % | t | weeks > 0 |
|---|---:|---:|---:|
| long top third / short bottom third by forecast | +2.87 | 2.57 | 50% |
| long if forecast up, short if down | +1.28 | 3.19 | 77% |
| hold every stock long (benchmark) | -0.40 | -0.61 | 38% |

| Compared with (negated, so positive = reversal works) | its rank corr. with next 1w | its rank corr. with Kronos | Kronos given it (partial) | it given Kronos (partial) |
|---|---:|---:|---:|---:|
| RSI(14) | +0.121 | +0.597 | +0.208 | -0.027 |
| z-score vs 20-day mean | +0.094 | +0.500 | +0.221 | -0.029 |
| distance from 64-bar mean | +0.149 | +0.651 | +0.187 | -0.007 |
| 5-day return | +0.113 | +0.324 | +0.214 | +0.039 |

Kronos after removing all four simple features: partial rank correlation +0.188 (naive p = 0.0014).

Desk soft accuracy of the fixed rule: 57% against 63% for always-HOLD (a forecaster who knew every sign and always traded would score 70%).

## Addendum G on the exploratory set (already seen)

n = 286 forecasts with a move-size probability (0 unmatched). The gate opens on 21% of rows; always-HOLD scores 63.3% on all rows and 36.1% inside the gate.

| Policy | desk soft accuracy | minus always-HOLD, pts [95% CI] | trades | direction right | scored correct on trades | mean signed return % |
|---|---:|---|---:|---:|---:|---:|
| G: Kronos sign inside the gate | 68.2% | +4.9 [-0.3, +9.8] | 61 | 61% | 59% | +4.23 |
| G+: also |z| >= 0.5 | 66.8% | +3.5 [+0.0, +7.3] | 27 | 74% | 70% | +6.46 |
| control: always BUY inside the gate | 62.6% | -0.7 [-4.5, +3.5] | 61 | 41% | 33% | -2.10 |
| control: always SELL inside the gate | 67.1% | +3.8 [-1.4, +9.4] | 61 | 59% | 54% | +2.10 |
| control: model's own direction inside the gate | 65.4% | +2.1 [-2.8, +7.0] | 61 | 52% | 46% | +0.42 |

- G minus 'always BUY inside the gate': +5.6 pts [+1.4, +10.1].
- G minus 'always SELL inside the gate': +1.0 pts [-2.1, +4.9].
- G minus 'model's own direction inside the gate': +2.8 pts [-1.0, +7.3].

