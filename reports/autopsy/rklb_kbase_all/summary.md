# Decision forensics: rklb_kbase_all

Journals: `logs/decisions/rklb_luna_head_kbase` · 26 decisions · tickers ['RKLB'] · profile `default_swing` (03421ffbe078): 1d ±0.8/±2.0, 1w ±2.0/±5.0, 1m ±4.0/±10.0 · gray soft

Decisions with an agent error: 0 · Kronos missing: 0 · mean tokens/decision: 15224

## Desk score per horizon (vs naive policies on the same dates)

| h | n | Argos soft acc [95% CI] | path acc | always-HOLD | always-BUY | always-SELL | random same mix | macro-F1 (Argos / HOLD) | UP capture | DOWN capture | wrong-way | missed big | B/H/S |
|---|---:|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|
| 1d | 26 | 15.4 [4–31] | 15.4 | 15.4 | 42.3 | 50.0 | 15.4 | 0.05 / 0.05 | 0% of 10 | 0% of 12 | 0 | 22 | 0/26/0 |
| 1w | 26 | 42.3 [23–62] | 42.3 | 42.3 | 34.6 | 57.7 | 42.3 | 0.07 / 0.07 | 0% of 5 | 0% of 10 | 0 | 15 | 0/26/0 |
| 1m | 23 | 30.4 [13–52] | 30.4 | 30.4 | 26.1 | 60.9 | 30.4 | 0.09 / 0.09 | 0% of 3 | 0% of 13 | 0 | 16 | 0/23/0 |

## Where the 1-week big moves were lost (15 UP/DOWN weeks)

| first blocking stage | n | share |
|---|---:|---:|
| pm_hold | 7 | 47% |
| risk_veto | 5 | 33% |
| risk_zero_size | 3 | 20% |

## Stage contribution (each stage's own direction vs the realized 1-week zone)

Call = +1 bullish / −1 bearish / 0 abstain. Hit = bullish on UP or GRAY+, bearish on DOWN or GRAY−. Big-move hit = right direction on UP/DOWN weeks only.

| stage | coverage (non-abstain) | hit rate when calling | big-move hit rate | bullish share | n |
|---|---:|---:|---:|---:|---:|
| fundamentals | 0% |  (n=0) |  (n=0) | 0% | 26 |
| sentiment | 38% | 25% (n=8) | 20% (n=5) | 80% | 26 |
| technicals | 77% | 63% (n=19) | 55% (n=11) | 40% | 26 |
| kronos_sign | 100% | 58% (n=24) | 67% (n=15) | 46% | 26 |
| ensemble_1w | 92% | 57% (n=23) | 64% (n=14) | 50% | 26 |
| debate_gap | 69% | 53% (n=17) | 60% (n=10) | 11% | 26 |
| judge | 73% | 67% (n=18) | 69% (n=13) | 0% | 26 |
| final_decision | 0% |  (n=0) |  (n=0) | 0% | 26 |

Base rate: 38% of non-flat weeks went up, so always-bullish scores that hit rate.