# The zero-token rule against always-HOLD, close label and path label

Out of sample 2016-2026 (each year predicted by a model trained on earlier years). Brackets: 95% CI, dates resampled in blocks. Gross, survivor universe.

## 1w: stop 3%, target 5%

12,190 gated stock-weeks of 126,226. On them HOLD is right 38.9% of the time. A long is stopped out before its target in 58% and reaches the target first in 40%; a short in 67% and 31%.

| Direction rule, gated weeks only | scored correct, close label | minus HOLD [95% CI] | scored correct, path label | minus HOLD [95% CI] |
|---|---:|---|---:|---|
| always BUY | 43.8% | +4.9 [-0.3, +10.8] | 40.6% | +1.7 [-4.1, +8.2] |
| always SELL | 39.9% | +1.0 [-4.8, +6.5] | 31.8% | -7.1 [-11.3, -2.5] |
| the model's own direction | 46.3% | +7.4 [+2.1, +13.2] | 43.5% | +4.6 [-1.0, +9.9] |

| Rule (HOLD outside the gate) minus always-HOLD, all weeks | n | trades | direction right on trades | mean signed return % | always-HOLD | close label, pts [95% CI] | path label, pts [95% CI] |
|---|---:|---:|---:|---:|---:|---|---|
| all 244 stocks, 2016-2026 | 126,226 | 12,190 (10%) | 54.6% | +0.58 | 76.6% | +0.7 [+0.2, +1.3] | +0.4 [-0.1, +1.0] |
| 11 desk tickers, 2016-2026 | 5,730 | 627 (11%) | 56.0% | +1.01 | 73.9% | +0.2 [-0.8, +1.1] | +0.0 [-0.9, +0.9] |
| 11 desk tickers, 2024-2026 | 1,672 | 291 (17%) | 58.8% | +1.97 | 68.7% | +2.2 [+0.2, +4.4] | +0.5 [-1.3, +2.6] |
| SMCI, RKLB, CRWD, AMZN, 2016-2026 | 1,740 | 428 (25%) | 53.7% | +0.77 | 60.2% | +0.3 [-1.5, +2.1] | -0.2 [-1.9, +1.5] |
| 24 Part L tickers, 2025-09 onward | 1,560 | 190 (12%) | 55.8% | +0.71 | 69.9% | +0.6 [-1.7, +2.6] | +0.3 [-1.6, +2.0] |

## 1m: stop 6%, target 10%

11,232 gated stock-weeks of 125,494. On them HOLD is right 34.6% of the time. A long is stopped out before its target in 60% and reaches the target first in 40%; a short in 65% and 34%.

| Direction rule, gated weeks only | scored correct, close label | minus HOLD [95% CI] | scored correct, path label | minus HOLD [95% CI] |
|---|---:|---|---:|---|
| always BUY | 44.0% | +9.3 [+3.7, +15.7] | 39.9% | +5.3 [+1.9, +9.7] |
| always SELL | 41.1% | +6.5 [+1.1, +12.1] | 34.3% | -0.3 [-3.8, +3.4] |
| the model's own direction | 46.5% | +11.9 [+7.1, +17.6] | 41.0% | +6.3 [+2.6, +10.6] |

| Rule (HOLD outside the gate) minus always-HOLD, all weeks | n | trades | direction right on trades | mean signed return % | always-HOLD | close label, pts [95% CI] | path label, pts [95% CI] |
|---|---:|---:|---:|---:|---:|---|---|
| all 244 stocks, 2016-2026 | 125,494 | 11,232 (9%) | 54.4% | +0.75 | 74.2% | +1.1 [+0.6, +1.6] | +0.6 [+0.2, +1.0] |
| 11 desk tickers, 2016-2026 | 5,697 | 531 (9%) | 57.6% | +2.27 | 71.1% | +1.2 [+0.3, +2.1] | +0.6 [-0.1, +1.4] |
| 11 desk tickers, 2024-2026 | 1,639 | 283 (17%) | 58.3% | +2.17 | 65.1% | +3.3 [+1.2, +5.7] | +1.6 [-0.2, +3.6] |
| SMCI, RKLB, CRWD, AMZN, 2016-2026 | 1,728 | 449 (26%) | 58.1% | +2.14 | 56.2% | +4.2 [+1.4, +6.7] | +2.3 [+0.1, +4.5] |
| 24 Part L tickers, 2025-09 onward | 1,488 | 173 (12%) | 59.0% | +5.03 | 65.3% | +1.8 [-0.1, +4.1] | +0.3 [-1.3, +2.3] |

## Rule minus always-HOLD by test year (close label, points, all 244 stocks)

| Year | 1 week | 1 month |
|---|---:|---:|
| 2016 | +0.2 | +0.1 |
| 2017 | +0.2 | +0.1 |
| 2018 | +0.8 | +0.6 |
| 2019 | +0.5 | +0.7 |
| 2020 | +1.7 | +2.4 |
| 2021 | +0.7 | +0.9 |
| 2022 | -2.1 | +1.3 |
| 2023 | +0.8 | +0.9 |
| 2024 | +1.5 | +1.1 |
| 2025 | +2.4 | +1.5 |
| 2026 | +1.1 | +1.9 |

## Sensitivity to the assumed direction accuracy in the gate (close label, all 244 stocks)

The gate opens when q x (p_up + p_dn) > 1 - p_big. q = 0.55 was fixed in Part L addendum G before any outcome was read. The other rows are shown for robustness and were not used to choose q.

| q | 1 week: gate open | rule minus HOLD, pts [95% CI] | 1 month: gate open | rule minus HOLD, pts [95% CI] |
|---:|---:|---|---:|---|
| 0.45 | 6.1% | +0.61 [+0.15, +1.10] | 5.7% | +0.85 [+0.58, +1.18] |
| 0.50 | 7.9% | +0.72 [+0.23, +1.27] | 7.3% | +0.98 [+0.64, +1.42] |
| 0.55 | 9.7% | +0.72 [+0.19, +1.31] | 9.0% | +1.07 [+0.63, +1.62] |
| 0.60 | 11.5% | +0.65 [+0.09, +1.31] | 10.7% | +1.07 [+0.56, +1.73] |
| 0.65 | 13.3% | +0.46 [-0.12, +1.18] | 12.6% | +1.03 [+0.46, +1.87] |
| 0.70 | 15.3% | +0.25 [-0.38, +1.00] | 14.7% | +0.94 [+0.27, +1.89] |

## Which part does the work, 1w: four gates by three direction rules (close label, all 244 stocks)

Rule minus always-HOLD over all weeks, points [95% CI]. HOLD outside the gate, the direction rule inside it.

| Gate | gate open | HOLD right, gate closed | HOLD right, gate open | always BUY | against the 3-month move | the model's own direction |
|---|---:|---:|---:|---|---|---|
| the model's gate | 9.7% | 80.6% | 38.9% | +0.48 [-0.02, +1.07] | +0.68 [+0.24, +1.27] | +0.72 [+0.19, +1.31] |
| sd-only gate (no model) | 12.0% | 81.1% | 43.6% | -0.09 [-0.55, +0.33] | -0.08 [-0.51, +0.35] | -0.09 [-0.66, +0.44] |
| sd-only gate, or earnings inside the horizon | 18.9% | 83.0% | 48.9% | -1.37 [-1.89, -0.81] | -1.52 [-1.98, -1.01] | -1.40 [-1.97, -0.81] |
| earnings inside the horizon only | 7.7% | 78.4% | 55.2% | -1.15 [-1.41, -0.83] | -1.30 [-1.56, -1.03] | -1.15 [-1.40, -0.87] |

## Which part does the work, 1m: four gates by three direction rules (close label, all 244 stocks)

Rule minus always-HOLD over all weeks, points [95% CI]. HOLD outside the gate, the direction rule inside it.

| Gate | gate open | HOLD right, gate closed | HOLD right, gate open | always BUY | against the 3-month move | the model's own direction |
|---|---:|---:|---:|---|---|---|
| the model's gate | 9.0% | 78.1% | 34.6% | +0.84 [+0.36, +1.43] | +1.05 [+0.60, +1.57] | +1.07 [+0.63, +1.62] |
| sd-only gate (no model) | 12.6% | 79.1% | 40.7% | +0.65 [-0.04, +1.50] | +0.52 [-0.06, +1.24] | +0.52 [-0.20, +1.30] |
| sd-only gate, or earnings inside the horizon | 42.1% | 82.2% | 63.2% | -9.03 [-11.12, -7.06] | -11.70 [-13.50, -9.78] | -9.99 [-11.88, -7.90] |
| earnings inside the horizon only | 33.4% | 77.0% | 68.6% | -9.32 [-11.16, -7.56] | -11.81 [-13.59, -9.88] | -10.07 [-11.81, -8.20] |
