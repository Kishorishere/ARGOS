# Decision forensics: rklb_kbase_c1

Journals: `logs/decisions/rklb_luna_head_kbase` · 13 decisions · tickers ['RKLB'] · profile `default_swing` (03421ffbe078): 1d ±0.8/±2.0, 1w ±2.0/±5.0, 1m ±4.0/±10.0 · gray soft

Decisions with an agent error: 0 · Kronos missing: 0 · mean tokens/decision: 14106

## Desk score per horizon (vs naive policies on the same dates)

| h | n | Argos soft acc [95% CI] | path acc | always-HOLD | always-BUY | always-SELL | random same mix | macro-F1 (Argos / HOLD) | UP capture | DOWN capture | wrong-way | missed big | B/H/S |
|---|---:|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|
| 1d | 13 | 15.4 [0–38] | 15.4 | 15.4 | 30.8 | 53.8 | 15.4 | 0.09 / 0.09 | 0% of 4 | 0% of 7 | 0 | 11 | 0/13/0 |
| 1w | 13 | 30.8 [8–54] | 30.8 | 30.8 | 23.1 | 69.2 | 30.8 | 0.06 / 0.06 | 0% of 2 | 0% of 7 | 0 | 9 | 0/13/0 |
| 1m | 13 | 23.1 [0–46] | 23.1 | 23.1 | 15.4 | 69.2 | 23.1 | 0.10 / 0.10 | 0% of 1 | 0% of 9 | 0 | 10 | 0/13/0 |

## Where the 1-week big moves were lost (9 UP/DOWN weeks)

| first blocking stage | n | share |
|---|---:|---:|
| pm_hold | 5 | 56% |
| risk_veto | 3 | 33% |
| risk_zero_size | 1 | 11% |

## Stage contribution (each stage's own direction vs the realized 1-week zone)

Call = +1 bullish / −1 bearish / 0 abstain. Hit = bullish on UP or GRAY+, bearish on DOWN or GRAY−. Big-move hit = right direction on UP/DOWN weeks only.

| stage | coverage (non-abstain) | hit rate when calling | big-move hit rate | bullish share | n |
|---|---:|---:|---:|---:|---:|
| fundamentals | 0% |  (n=0) |  (n=0) | 0% | 13 |
| sentiment | 46% | 20% (n=5) | 20% (n=5) | 83% | 13 |
| technicals | 62% | 75% (n=8) | 67% (n=6) | 25% | 13 |
| kronos_sign | 100% | 67% (n=12) | 67% (n=9) | 31% | 13 |
| ensemble_1w | 100% | 67% (n=12) | 67% (n=9) | 31% | 13 |
| debate_gap | 69% | 75% (n=8) | 83% (n=6) | 11% | 13 |
| judge | 77% | 89% (n=9) | 88% (n=8) | 0% | 13 |
| final_decision | 0% |  (n=0) |  (n=0) | 0% | 13 |

Base rate: 25% of non-flat weeks went up, so always-bullish scores that hit rate.