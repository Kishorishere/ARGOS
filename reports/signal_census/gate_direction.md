# Direction rules inside the move-size gate (zero tokens)

Gated weeks only, out of sample 2016-2026, 244 stocks. 'Minus HOLD' is the difference in desk soft accuracy on those weeks; brackets are 95% intervals, dates resampled in blocks.

## Next 1w: 12,190 gated stock-weeks; HOLD is right on 38.9% of them; 51.9% rose

| Direction rule | direction right | scored correct | minus HOLD, pts [95% CI] | mean signed return % [95% CI] | minus HOLD by era: 2016-19 / 2020-23 / 2024-26 |
|---|---:|---:|---|---|---|
| always BUY | 51.9% | 43.8% | +5.0 [-0.6, +10.6] | +1.26 [+0.05, +2.33] | +10.2 / +3.0 / +6.1 |
| always SELL | 47.7% | 39.8% | +0.9 [-4.5, +6.8] | -1.26 [-2.33, -0.05] | -0.1 / -3.5 / +7.6 |
| reversal: against last week's move | 51.2% | 43.2% | +4.3 [-0.2, +9.6] | +0.28 [-0.60, +1.13] | +10.0 / -0.5 / +9.4 |
| momentum: with last month's move | 47.2% | 39.1% | +0.3 [-4.8, +5.5] | -0.22 [-1.34, +0.70] | -0.4 / -1.9 / +3.6 |
| trend: BUY above the 200-day average, SELL below | 46.2% | 38.4% | -0.4 [-4.8, +4.7] | -0.54 [-1.40, +0.31] | -0.9 / -3.4 / +4.0 |
| model's own direction (larger of p_up, p_dn) | 54.6% | 46.3% | +7.5 [+1.8, +13.6] | +0.59 [-0.47, +1.58] | +12.6 / +2.0 / +13.7 |

## Next 1m: 11,232 gated stock-weeks; HOLD is right on 34.6% of them; 51.2% rose

| Direction rule | direction right | scored correct | minus HOLD, pts [95% CI] | mean signed return % [95% CI] | minus HOLD by era: 2016-19 / 2020-23 / 2024-26 |
|---|---:|---:|---|---|---|
| always BUY | 51.2% | 44.0% | +9.4 [+3.9, +15.6] | +4.90 [+2.38, +8.01] | +8.1 / +13.4 / +5.3 |
| always SELL | 48.6% | 41.1% | +6.5 [+0.1, +11.8] | -4.90 [-8.01, -2.38] | -0.1 / +5.4 / +9.5 |
| reversal: against last week's move | 51.2% | 43.6% | +9.0 [+5.9, +12.3] | +0.22 [-1.11, +1.48] | +4.8 / +10.9 / +7.9 |
| momentum: with last month's move | 48.4% | 40.7% | +6.1 [+1.8, +10.1] | -0.51 [-2.31, +1.18] | +2.8 / +5.7 / +7.6 |
| trend: BUY above the 200-day average, SELL below | 47.7% | 40.4% | +5.8 [+0.8, +10.1] | -0.69 [-2.70, +1.30] | +0.2 / +6.7 / +6.4 |
| model's own direction (larger of p_up, p_dn) | 54.4% | 46.5% | +11.9 [+7.0, +17.2] | +0.77 [-1.78, +3.21] | +12.6 / +12.0 / +11.7 |

