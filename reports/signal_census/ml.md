# Walk-forward combiner (zero tokens)

LightGBM, fixed settings, 55 features (price, volume, volatility, market state, earnings calendar and reaction, analyst rating changes). Each test year is predicted by a model that saw only earlier years. Brackets are 95% intervals with whole dates resampled.

## Horizon 1w (bands 2% / 5%)

| Out-of-sample set | n | direction AUC | direction accuracy, all rows | always-up | most confident 10%: accuracy vs always-up on the same rows | big-move AUC | big moves in top / bottom decile of predicted size | desk soft accuracy: policy vs always-HOLD (difference) | policy trades |
|---|---:|---:|---|---:|---|---:|---|---|---:|
| 2016-2026 all 244 | 126,226 | 0.519 | 52.7% [51.2, 54.3] | 54.2% | 58.8% [51, 65] vs 59% | 0.786 | 62% / 3% (base 23%) | 76.9% vs 76.6% (+0.3 [-0.4, +1.1]) | 11.7% |
| 2016-2019 | 42,165 | 0.526 | 53.6% [50.8, 56.6] | 56.8% | 62.2% [53, 71] vs 63% | 0.787 | 50% / 2% (base 16%) | 84.5% vs 84.4% (+0.1 [-0.6, +1.1]) | 5.0% |
| 2020-2023 | 47,184 | 0.491 | 51.0% [47.9, 54.5] | 53.3% | 54.6% [43, 66] vs 56% | 0.761 | 61% / 4% (base 27%) | 72.3% vs 72.9% (-0.6 [-2.1, +0.8]) | 16.9% |
| 2024-2026 | 36,877 | 0.551 | 53.7% [50.8, 56.0] | 52.3% | 65.8% [55, 77] vs 62% | 0.784 | 65% / 3% (base 28%) | 74.3% vs 72.5% (+1.8 [+0.8, +3.1]) | 12.5% |
| desk 11 tickers, 2016-2026 | 5,730 | 0.528 | 53.2% [50.9, 55.6] | 56.1% | 61.1% [53, 69] vs 58% | 0.759 | 58% / 4% (base 26%) | 73.7% vs 73.9% (-0.2 [-1.4, +0.9]) | 13.2% |
| desk 11, 2024-2026 | 1,672 | 0.583 | 55.0% [50.5, 58.4] | 53.2% | 71.4% [58, 84] vs 68% | 0.784 | 64% / 4% (base 31%) | 71.2% vs 68.7% (+2.5 [+0.5, +5.0]) | 17.6% |
| Part L 24 tickers, 2025-09 to 2026-11 | 1,536 | 0.499 | 50.3% [45.9, 54.6] | 50.2% | 45.5% [36, 54] vs 53% | 0.740 | 60% / 7% (base 30%) | 69.9% vs 69.7% (+0.3 [-1.6, +2.1]) | 12.0% |

Detail for 2016-2026, all 244 stocks (1w):

| Calls kept (most confident first) | n | direction accuracy | always-up on the same rows | share of calls that are 'up' | mean signed return per call % |
|---|---:|---|---:|---:|---|
| top 5% | 6,312 | 60.0% [50.4, 68.8] | 60.4% | 85% | +1.16 [-0.77, +2.86] |
| top 10% | 12,623 | 58.8% [51.2, 65.3] | 59.0% | 85% | +0.90 [-0.45, +1.96] |
| top 20% | 25,246 | 55.8% [51.1, 59.5] | 56.4% | 79% | +0.52 [-0.21, +1.10] |
| top 50% | 63,113 | 54.0% [51.3, 56.7] | 55.6% | 75% | +0.28 [-0.05, +0.63] |

- Max-probability desk policy, all rows: 9,323 BUY / 5,387 SELL out of 126,226 (11.7% traded).
- On its trades: direction right 54.9% [50.9, 59.1]; scored correct 45.5% against 42.6% for HOLD on the same rows; mean signed return +0.55% [-0.41, +1.46] per trade (always-BUY on the same rows: +1.20%).
- Stock-picking value of the direction score: weekly rank IC +0.003 (t = 0.4); top-decile minus bottom-decile return over 1w: -0.42% (t = -1.8), gross.

## Horizon 1m (bands 4% / 10%)

| Out-of-sample set | n | direction AUC | direction accuracy, all rows | always-up | most confident 10%: accuracy vs always-up on the same rows | big-move AUC | big moves in top / bottom decile of predicted size | desk soft accuracy: policy vs always-HOLD (difference) | policy trades |
|---|---:|---:|---|---:|---|---:|---|---|---:|
| 2016-2026 all 244 | 125,494 | 0.514 | 53.6% [51.6, 55.7] | 57.6% | 62.2% [53, 71] vs 63% | 0.765 | 65% / 5% (base 26%) | 75.2% vs 74.2% (+1.0 [+0.1, +2.1]) | 13.1% |
| 2016-2019 | 42,165 | 0.519 | 55.4% [52.2, 58.9] | 62.1% | 70.2% [64, 80] vs 72% | 0.767 | 49% / 2% (base 17%) | 83.4% vs 83.0% (+0.4 [-0.4, +1.5]) | 5.9% |
| 2020-2023 | 47,184 | 0.499 | 52.8% [49.2, 56.8] | 56.6% | 60.5% [45, 74] vs 60% | 0.742 | 68% / 10% (base 30%) | 71.0% vs 69.9% (+1.1 [-1.1, +3.5]) | 18.9% |
| 2024-2026 | 36,145 | 0.521 | 52.6% [49.4, 55.9] | 53.7% | 56.7% [47, 65] vs 56% | 0.754 | 67% / 5% (base 30%) | 71.2% vs 69.6% (+1.5 [+0.8, +2.5]) | 13.8% |
| desk 11 tickers, 2016-2026 | 5,697 | 0.515 | 55.8% [52.8, 58.8] | 61.4% | 59.1% [47, 71] vs 61% | 0.736 | 64% / 6% (base 29%) | 71.9% vs 71.1% (+0.8 [-0.5, +2.3]) | 14.4% |
| desk 11, 2024-2026 | 1,639 | 0.528 | 53.0% [48.4, 57.6] | 56.2% | 63.4% [53, 73] vs 61% | 0.745 | 73% / 15% (base 35%) | 68.3% vs 65.1% (+3.2 [+1.2, +5.4]) | 18.0% |
| Part L 24 tickers, 2025-09 to 2026-11 | 1,488 | 0.509 | 51.1% [47.2, 56.0] | 49.5% | 50.3% [37, 64] vs 49% | 0.712 | 69% / 12% (base 35%) | 67.2% vs 65.3% (+1.9 [+0.1, +4.0]) | 11.8% |

Detail for 2016-2026, all 244 stocks (1m):

| Calls kept (most confident first) | n | direction accuracy | always-up on the same rows | share of calls that are 'up' | mean signed return per call % |
|---|---:|---|---:|---:|---|
| top 5% | 6,275 | 63.0% [51.6, 73.4] | 63.0% | 100% | +3.90 [+1.02, +6.39] |
| top 10% | 12,550 | 62.2% [53.2, 71.4] | 62.8% | 98% | +3.20 [+0.88, +5.44] |
| top 20% | 25,099 | 60.3% [54.5, 65.5] | 60.5% | 94% | +2.35 [+0.83, +3.81] |
| top 50% | 62,747 | 55.7% [52.1, 59.4] | 58.2% | 82% | +1.24 [+0.33, +2.25] |

- Max-probability desk policy, all rows: 11,290 BUY / 5,096 SELL out of 125,494 (13.1% traded).
- On its trades: direction right 57.1% [52.3, 62.8]; scored correct 47.9% against 40.2% for HOLD on the same rows; mean signed return +1.79% [-0.52, +4.21] per trade (always-BUY on the same rows: +4.96%).
- Stock-picking value of the direction score: weekly rank IC +0.005 (t = -0.3); top-decile minus bottom-decile return over 1m: -1.81% (t = -2.0), gross.

