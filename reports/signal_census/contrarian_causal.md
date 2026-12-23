# Contrarian signals with past-only ranking (zero tokens)

Each reading is its percentile within the same stock's earlier history only (expanding, >= 104 weeks). Rule tested: BUY when the reading is in the stock's lowest fifth so far, SELL when in its highest fifth (reversed for VIX, where high = fear = buy). Brackets: 95% CI, whole dates resampled in blocks.

## Next 1w

| Reading | rank corr. with next return (past-only) | BUY signals: share up [CI] vs all weeks | mean % | SELL signals: share down [CI] vs all weeks | mean % | long-short mean signed % per trade [CI] | 2010-19 | 2020-26 |
|---|---:|---|---:|---|---:|---|---:|---:|
| distance from 200d avg | +0.038 | 56.3% [54, 59] vs 54.8% | +0.65 | 46.6% [45, 48] vs 45.2% | +0.33 | +0.18 [-0.00, +0.42] | +0.22 | +0.15 |
| distance from 52w high | +0.038 | 56.1% [54, 58] vs 54.8% | +0.67 | 45.9% [44, 48] vs 45.2% | +0.29 | +0.24 [+0.03, +0.46] | +0.19 | +0.28 |
| distance from 50d avg | +0.039 | 56.7% [54, 59] vs 54.8% | +0.70 | 46.1% [44, 48] vs 45.2% | +0.35 | +0.17 [-0.03, +0.41] | +0.26 | +0.11 |
| RSI(14) | +0.034 | 56.2% [54, 59] vs 54.8% | +0.59 | 45.8% [44, 48] vs 45.2% | +0.30 | +0.15 [-0.04, +0.37] | +0.22 | +0.08 |
| 3-month return | +0.045 | 57.0% [55, 60] vs 54.8% | +0.76 | 47.1% [45, 49] vs 45.2% | +0.30 | +0.24 [+0.03, +0.47] | +0.21 | +0.27 |
| 1-month return | +0.024 | 56.1% [54, 59] vs 54.8% | +0.59 | 45.5% [44, 47] vs 45.2% | +0.43 | +0.08 [-0.13, +0.33] | +0.21 | -0.02 |
| 1-week return | +0.017 | 56.0% [53, 59] vs 54.8% | +0.59 | 45.2% [43, 47] vs 45.2% | +0.44 | +0.07 [-0.15, +0.28] | +0.25 | -0.06 |
| z-score vs 20d mean | +0.025 | 56.0% [53, 59] vs 54.8% | +0.57 | 45.7% [44, 47] vs 45.2% | +0.34 | +0.11 [-0.10, +0.33] | +0.23 | +0.00 |
| VIX level | +0.059 | 57.9% [53, 62] vs 54.8% | +0.96 | 46.3% [44, 49] vs 45.2% | +0.25 | +0.27 [-0.03, +0.57] | +0.03 | +0.61 |
| SPY distance from 200d avg | +0.068 | 58.2% [54, 62] vs 54.8% | +0.73 | 49.8% [47, 52] vs 45.2% | +0.06 | +0.30 [-0.04, +0.60] | +0.55 | +0.20 |

## Next 1m

| Reading | rank corr. with next return (past-only) | BUY signals: share up [CI] vs all weeks | mean % | SELL signals: share down [CI] vs all weeks | mean % | long-short mean signed % per trade [CI] | 2010-19 | 2020-26 |
|---|---:|---|---:|---|---:|---|---:|---:|
| distance from 200d avg | +0.051 | 60.1% [57, 64] vs 58.2% | +2.51 | 43.7% [41, 46] vs 41.8% | +1.59 | +0.57 [-0.05, +1.14] | +0.56 | +0.58 |
| distance from 52w high | +0.052 | 59.8% [56, 63] vs 58.2% | +2.60 | 42.6% [40, 45] vs 41.8% | +1.46 | +0.76 [+0.16, +1.38] | +0.41 | +1.07 |
| distance from 50d avg | +0.061 | 61.2% [57, 64] vs 58.2% | +2.83 | 43.5% [41, 46] vs 41.8% | +1.43 | +0.70 [+0.04, +1.35] | +0.68 | +0.73 |
| RSI(14) | +0.049 | 60.3% [57, 63] vs 58.2% | +2.45 | 42.8% [41, 45] vs 41.8% | +1.38 | +0.55 [+0.01, +1.13] | +0.57 | +0.53 |
| 3-month return | +0.061 | 61.6% [58, 65] vs 58.2% | +2.92 | 43.9% [42, 47] vs 41.8% | +1.58 | +0.72 [+0.06, +1.35] | +0.58 | +0.82 |
| 1-month return | +0.047 | 60.7% [57, 64] vs 58.2% | +2.63 | 42.8% [40, 46] vs 41.8% | +1.57 | +0.52 [-0.12, +1.17] | +0.73 | +0.36 |
| 1-week return | +0.022 | 59.3% [56, 62] vs 58.2% | +2.30 | 41.5% [39, 45] vs 41.8% | +1.88 | +0.19 [-0.25, +0.62] | +0.46 | -0.02 |
| z-score vs 20d mean | +0.038 | 60.1% [57, 64] vs 58.2% | +2.35 | 42.1% [40, 44] vs 41.8% | +1.54 | +0.39 [-0.12, +0.88] | +0.49 | +0.30 |
| VIX level | +0.078 | 64.2% [59, 69] vs 58.2% | +4.06 | 41.5% [38, 45] vs 41.8% | +1.35 | +0.94 [+0.01, +1.82] | -0.47 | +3.02 |
| SPY distance from 200d avg | +0.083 | 59.5% [53, 67] vs 58.2% | +2.87 | 47.5% [43, 51] vs 41.8% | +0.79 | +0.86 [-0.12, +1.88] | +1.38 | +0.66 |

