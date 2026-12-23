# The freshness fix and the technical verdict (zero tokens)

4,601 stock-weeks, 15 desk tickers, 2021-01-04 to 2026-12-07. 'Off' = freshness switched off; 'fixed' = the engine as the desk now runs it (a signal's age read from the bars). Verdict at the desk's +/-0.15 threshold.

Verdicts that differ: 1,840 of 4,601 (40.0%).

| freshness off (rows), fixed (columns) | bearish | neutral | bullish |
|---|---:|---:|---:|
| bearish | 904 | 182 | 59 |
| neutral | 587 | 449 | 310 |
| bullish | 221 | 481 | 1,408 |

| Score | rank corr. with the PAST week | with the NEXT week [95% CI] | with the NEXT month [95% CI] |
|---|---:|---|---|
| freshness off | +0.190 | +0.000 [-0.042, +0.042] | +0.005 [-0.050, +0.059] |
| fixed engine | +0.157 | -0.005 [-0.036, +0.025] | +0.008 [-0.028, +0.048] |

Calls that went the called way over the next week (gross close-to-close sign):

| Score | bullish calls: n, rose | bearish calls: n, fell |
|---|---|---|
| freshness off | 2,108, 54% | 1,138, 47% |
| fixed engine | 1,772, 53% | 1,704, 46% |
| all weeks | rose 53% | fell 46% |
