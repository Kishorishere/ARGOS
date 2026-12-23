# I1: insider trading as ranker inputs (pre-registered in docs/plan/edge_hunt.md)

Monthly books 2016-01..2026-03 (SEC insider data ends 2026Q1), top/bottom 10%, 1-month horizon. Same model and settings; the only change is the five insider features. Accuracy = picks that beat (long) or trail (short) the universe average. Spread net of 0.20%, returns clipped at +/-50% (Yahoo data errors). Intervals: bootstrap over months.

| universe | ranker | months | pick accuracy | net spread % / month |
|---|---|---:|---:|---:|
| mid | current | 132 | 52.7% | +0.84 |
| mid | + insider | 132 | 51.8% | +0.77 |
| main | current | 132 | 53.1% | +1.16 |
| main | + insider | 132 | 52.5% | +0.60 |

- mid: accuracy change -0.9 pts [-2.1, +0.2] -> **FAIL** (primary)
- main: accuracy change -0.7 pts [-1.5, +0.2] (secondary)

## Stand-alone: 2+ insiders bought in the last 30 days (no pass line)

| universe | stock-months | beat the universe average next month | mean excess % |
|---|---:|---:|---:|
| main | 274 | 49.3% | +0.09 |
| mid | 314 | 46.5% | +0.04 |
