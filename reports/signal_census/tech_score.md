# The desk's technical score as a predictor (zero tokens)

13,901 stock-weeks, 45 tickers, 2021-01-04 to 2026-12-07. Score = 0.65 x indicator net + 0.35 x multi-timeframe agreement (the no-Kronos formula), freshness decay switched off. Positive = the analyst says bullish.

| Component | rank corr. with the PAST week | with the NEXT week [95% CI] | with the NEXT month [95% CI] |
|---|---:|---|---|
| final technical score | +0.171 | -0.016 [-0.042, +0.013] | -0.012 [-0.057, +0.028] |
| indicator net (bull minus bear weights) | +0.157 | -0.015 [-0.039, +0.012] | -0.012 [-0.056, +0.028] |
| multi-timeframe agreement | +0.179 | -0.016 [-0.046, +0.014] | -0.008 [-0.056, +0.033] |
| indicator net as the weekly backtests saw it (decay 0.25) | +0.175 | -0.013 [-0.038, +0.014] | -0.007 [-0.051, +0.034] |

Calls at the desk's own threshold (score >= +0.15 bullish, <= -0.15 bearish):

| Horizon | call | n | share of weeks | went the called way [95% CI] | same-direction base rate, all weeks | mean return after % | all weeks mean % | big move after (>= critical) | all weeks |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| 1w | bullish | 5,946 | 43% | 52.9% [50, 55] | 53.7% | +0.35 | +0.41 | 23% | 24% |
| 1w | bearish | 3,881 | 28% | 45.3% [42, 48] | 46.2% | +0.47 | +0.41 | 27% | 24% |
| 1w | neutral | 4,029 | 29% | n/a | n/a | +0.45 | +0.41 | 24% | 24% |
| 1m | bullish | 5,911 | 43% | 55.9% [52, 59] | 55.9% | +1.72 | +1.79 | 25% | 27% |
| 1m | bearish | 3,821 | 28% | 43.9% [39, 49] | 44.1% | +1.99 | +1.79 | 30% | 27% |
| 1m | neutral | 3,989 | 29% | n/a | n/a | +1.70 | +1.79 | 28% | 27% |
