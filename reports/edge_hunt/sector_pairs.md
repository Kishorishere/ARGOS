# S1: rank within sectors (pre-registered in docs/plan/edge_hunt.md)

Monthly books 2016-2026, top/bottom 10%, same ranker scores. Accuracy = share of picks that beat (long) or trail (short) their benchmark: the whole universe for the current book, their own sector for the within-sector book. Spread = longs minus shorts, net of 0.20%. Intervals: bootstrap over months.

| universe | book | months | pick accuracy | net spread % / month | months spread > 0 |
|---|---|---:|---:|---:|---:|
| mid | current (vs universe) | 140 | 53.0% | +1.00 | 57% |
| mid | within sector (vs sector) | 140 | 52.7% | +17.57 | 55% |
| main | current (vs universe) | 140 | 53.3% | +0.90 | 58% |
| main | within sector (vs sector) | 140 | 52.9% | +0.76 | 54% |

- mid: accuracy within-sector minus current -0.2 pts [-1.5, +1.1]; spread +16.57 [-0.72, +50.78] -> **FAIL** (primary)
- main: accuracy within-sector minus current -0.4 pts [-1.6, +1.0]; spread -0.13 [-0.67, +0.41] (secondary)
