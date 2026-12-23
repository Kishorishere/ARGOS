# Kronos forecast: rank information (EXPLORATORY, zero tokens)

n = 286 forecasts, 11 tickers, 26 weekly dates (2026-06-01 to 2026-11-23). Kronos-base, 5-day forecast, as journalled. Written after Parts I-K; nothing here is a confirmatory result.

## 1. Pooled rank correlation with the realised move

| Target | Spearman rho | 95% CI (dates resampled) | naive p | n |
|---|---:|---|---:|---:|
| next 1w return | +0.238 | [+0.081, +0.377] | 0.0000 | 286 |
| next 1w return minus SPY | +0.224 | [+0.060, +0.362] | 0.0002 | 275 |
| next 1m return | +0.197 | [+0.050, +0.321] | 0.0013 | 264 |
| PAST 1w return | -0.324 | [-0.451, -0.164] | 0.0000 | 286 |

## 2. By sample and by ticker (next 1w)

| Sample | n | rho | sign-hit |
|---|---:|---:|---:|
| Part K megacaps (pre-registered unseen tickers) | 182 | +0.200 | 54.9% |
| Legacy journals (SMCI, RKLB, CRWD, AMZN) | 104 | +0.258 | 58.7% |
| AAPL | 26 | +0.310 | 46.2% |
| AMZN | 26 | +0.279 | 61.5% |
| AVGO | 26 | +0.593 | 46.2% |
| COST | 26 | -0.078 | 53.8% |
| CRWD | 26 | +0.354 | 57.7% |
| GOOGL | 26 | +0.175 | 57.7% |
| META | 26 | +0.319 | 53.8% |
| MSFT | 26 | +0.355 | 65.4% |
| NFLX | 26 | +0.385 | 61.5% |
| RKLB | 26 | +0.299 | 57.7% |
| SMCI | 26 | +0.138 | 57.7% |

Positive in 10 of 11 tickers.

## 3. Which part carries it?

- **Cross-section (ranking stocks within a week):** mean per-date rank IC +0.130, t = 1.76 over 26 dates, positive on 62% of dates.
- **Time series (timing the group):** date-average forecast vs date-average return, rho +0.307 (p = 0.127, n = 26 dates).
- **Within ticker (each stock against its own mean):** rho +0.294, 95% CI [+0.133, +0.426].

## 4. Forecast size (z = forecast / stock's normal 5-day move) vs outcome

| Kronos z quintile | n | mean z | mean next-1w % | median | share up | share >= +2% | share <= -2% |
|---|---:|---:|---:|---:|---:|---:|---:|
| Q1 most bearish | 55 | -1.01 | -1.19 | -0.72 | 47% | 27% | 42% |
| Q2 | 55 | -0.42 | -2.77 | -2.83 | 35% | 16% | 53% |
| Q3 | 55 | -0.10 | -0.72 | -0.75 | 45% | 25% | 36% |
| Q4 | 55 | +0.28 | -0.49 | -0.14 | 49% | 33% | 38% |
| Q5 most bullish | 55 | +1.08 | +2.81 | +2.58 | 62% | 55% | 24% |

Q5 minus Q1 mean next-week return: +3.99 pts, 95% CI [+0.65, +7.36] (dates resampled).

## 5. If the forecast were traded as a weekly book (no costs, 26 weeks: PRELIMINARY)

| Book | mean weekly % | t | weeks > 0 | annualised Sharpe |
|---|---:|---:|---:|---:|
| long top third / short bottom third by forecast | +2.87 | 2.57 | 50% | 3.6 |
| long if forecast up, short if down (equal weight) | +1.28 | 3.19 | 77% | 4.5 |
| long top third only | +0.84 | 0.77 | 50% | 1.1 |
| short bottom third only | +2.03 | 2.34 | 62% | 3.3 |
| hold all 11 long (benchmark) | -0.40 | -0.61 | 38% | -0.9 |

## 6. Is Kronos just 'last week reverses'?

| Simple feature (same 286 rows) | rho with next 1w | rho with Kronos forecast |
|---|---:|---:|
| r1 | +0.041 | -0.194 |
| r5 | -0.110 | -0.315 |
| r10 | -0.097 | -0.411 |
| r21 | -0.119 | -0.489 |
| z20 | -0.105 | -0.492 |
| rsi2 | -0.034 | -0.310 |
| rsi14 | -0.136 | -0.592 |
| bb_pctb | -0.105 | -0.492 |
| stoch_k | -0.078 | -0.443 |
| d_sma20 | -0.100 | -0.474 |
| id5 | -0.071 | -0.266 |
| on5 | -0.043 | -0.106 |

- The 12 simple price features together explain 38% of the variance of the Kronos forecast's rank (in-sample OLS on ranks).
- Partial rank correlation of Kronos with next-1w return after removing all 12: +0.190 (naive p = 0.0016).
- For scale: the same 12 features fitted directly to the next-1w rank reach in-sample R2 = 4.4% (an over-fitted upper bound, 12 parameters on 275 rows).

## 7. Why the tier rule still lost to always-HOLD

- Strong tier (|z| >= 0.75): n = 65, direction right 58%.
- On those same rows a trade is scored correct only if the move reaches 2% the right way: 51%. HOLD on those rows is scored correct whenever the move stays inside 5%: 60%.
- All rows: tier rule 61% vs always-HOLD 63% (soft accuracy).
