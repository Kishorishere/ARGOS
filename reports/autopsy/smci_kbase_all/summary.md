# Decision forensics: smci_kbase_all

Journals: `logs/decisions/smci_luna_head_kbase` · 26 decisions · tickers ['SMCI'] · profile `default_swing` (03421ffbe078): 1d ±0.8/±2.0, 1w ±2.0/±5.0, 1m ±4.0/±10.0 · gray soft

Decisions with an agent error: 0 · Kronos missing: 0 · mean tokens/decision: 16207

## Desk score per horizon (vs naive policies on the same dates)

| h | n | Argos soft acc [95% CI] | path acc | always-HOLD | always-BUY | always-SELL | random same mix | macro-F1 (Argos / HOLD) | UP capture | DOWN capture | wrong-way | missed big | B/H/S |
|---|---:|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|
| 1d | 26 | 30.8 [12–50] | 30.8 | 30.8 | 38.5 | 50.0 | 30.8 | 0.08 / 0.08 | 0% of 7 | 0% of 11 | 0 | 18 | 0/26/0 |
| 1w | 26 | 26.9 [12–42] | 26.9 | 26.9 | 34.6 | 50.0 | 26.9 | 0.10 / 0.10 | 0% of 7 | 0% of 12 | 0 | 19 | 0/26/0 |
| 1m | 23 | 17.4 [4–35] | 17.4 | 17.4 | 43.5 | 52.2 | 17.4 | 0.03 / 0.03 | 0% of 8 | 0% of 11 | 0 | 19 | 0/23/0 |

## Where the 1-week big moves were lost (19 UP/DOWN weeks)

| first blocking stage | n | share |
|---|---:|---:|
| pm_hold | 9 | 47% |
| risk_zero_size | 7 | 37% |
| risk_veto | 3 | 16% |

## Stage contribution (each stage's own direction vs the realized 1-week zone)

Call = +1 bullish / −1 bearish / 0 abstain. Hit = bullish on UP or GRAY+, bearish on DOWN or GRAY−. Big-move hit = right direction on UP/DOWN weeks only.

| stage | coverage (non-abstain) | hit rate when calling | big-move hit rate | bullish share | n |
|---|---:|---:|---:|---:|---:|
| fundamentals | 4% |  (n=0) |  (n=0) | 100% | 26 |
| sentiment | 58% | 33% (n=12) | 33% (n=12) | 53% | 26 |
| technicals | 58% | 58% (n=12) | 50% (n=10) | 47% | 26 |
| kronos_sign | 100% | 68% (n=22) | 68% (n=19) | 35% | 26 |
| ensemble_1w | 92% | 65% (n=20) | 65% (n=17) | 29% | 26 |
| debate_gap | 50% | 82% (n=11) | 80% (n=10) | 8% | 26 |
| judge | 50% | 58% (n=12) | 60% (n=10) | 0% | 26 |
| final_decision | 0% |  (n=0) |  (n=0) | 0% | 26 |

Base rate: 41% of non-flat weeks went up, so always-bullish scores that hit rate.