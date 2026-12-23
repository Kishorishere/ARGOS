# T1 / TF1 / M1 (pre-registered in docs/plan/edge_hunt.md)

Costs 0.10% per one-way trade; excess over 13-week T-bills; bootstrap 5,000 draws, 6-month blocks.

## T1 turn of month (SPY, 2009-01..2026-11)

Mean daily SPY excess return inside T-3..T+3 minus outside: **+0.050% a day** [-0.011, +0.113]; 2009-15 +0.054, 2016-20 +0.095, 2021-26 +0.006 -> **FAIL**

- Descriptive: before T+1 settlement +0.057, after (2024-06 on, 30 months) +0.007.
- Timing strategy net Sharpe 0.55 (in the market 33% of days, 2.4% a year in switching costs) vs SPY buy-and-hold 0.94.

## TF1 cross-asset trend (9 ETFs, 2009-01..2026-11)

Net mean monthly excess return **+0.090%** [-0.082, +0.264] -> **FAIL**; Sharpe 0.22. Long-only control: +0.267% a month, Sharpe 0.68. Correlation of trend with SPY: -0.00.

## M1 strategy stack

119 months (2017-01..2026-11), each stream scaled to 10% vol on its own past 36 months, stack = their average.

| stream | Sharpe (same months) |
|---|---:|
| mid ranked book | 0.80 |
| main ranked book | 0.78 |
| turn_of_month | 0.55 |
| trend | 0.25 |
| stack | 1.15 |

Stack minus best single stream (mid ranked book): **+0.34** [-0.16, +0.84] -> **FAIL**

Correlations:

| | mid ranked book | main ranked book | turn_of_month | trend |
|---|---:|---:|---:|---:|
| mid ranked book | +1.00 | +0.43 | +0.04 | -0.11 |
| main ranked book | +0.43 | +1.00 | -0.03 | -0.10 |
| turn_of_month | +0.04 | -0.03 | +1.00 | -0.06 |
| trend | -0.11 | -0.10 | -0.06 | +1.00 |
