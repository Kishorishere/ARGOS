# Decision forensics: rklb_luna_head

Journals: `logs/decisions/rklb_luna_head` · 7 decisions · tickers ['RKLB'] · profile `default_swing` (03421ffbe078): 1d ±0.8/±2.0, 1w ±2.0/±5.0, 1m ±4.0/±10.0 · gray soft

Decisions with an agent error: 0 · Kronos missing: 0 · mean tokens/decision: 15229

## Desk score per horizon (vs naive policies on the same dates)

| h | n | Argos soft acc [95% CI] | path acc | always-HOLD | always-BUY | always-SELL | random same mix | macro-F1 (Argos / HOLD) | UP capture | DOWN capture | wrong-way | missed big | B/H/S |
|---|---:|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|
| 1d | 7 | 14.3 [0–43] | 14.3 | 14.3 | 28.6 | 57.1 | 14.3 | 0.08 / 0.08 | 0% of 2 | 0% of 4 | 0 | 6 | 0/7/0 |
| 1w | 7 | 28.6 [0–57] | 28.6 | 28.6 | 0.0 | 100.0 | 28.6 | 0.00 / 0.00 | 0% of 0 | 0% of 5 | 0 | 5 | 0/7/0 |
| 1m | 7 | 14.3 [0–43] | 14.3 | 14.3 | 14.3 | 85.7 | 14.3 | 0.00 / 0.00 | 0% of 0 | 0% of 6 | 0 | 6 | 0/7/0 |

## Where the 1-week big moves were lost (5 UP/DOWN weeks)

| first blocking stage | n | share |
|---|---:|---:|
| risk_veto | 3 | 60% |
| pm_hold | 2 | 40% |

## Stage contribution (each stage's own direction vs the realized 1-week zone)

Call = +1 bullish / −1 bearish / 0 abstain. Hit = bullish on UP or GRAY+, bearish on DOWN or GRAY−. Big-move hit = right direction on UP/DOWN weeks only.

| stage | coverage (non-abstain) | hit rate when calling | big-move hit rate | bullish share | n |
|---|---:|---:|---:|---:|---:|
| fundamentals | 0% |  (n=0) |  (n=0) | 0% | 7 |
| sentiment | 29% | 0% (n=2) | 0% (n=2) | 100% | 7 |
| technicals | 57% | 75% (n=4) | 75% (n=4) | 25% | 7 |
| kronos_sign | 100% | 57% (n=7) | 80% (n=5) | 43% | 7 |
| ensemble_1w | 100% | 29% (n=7) | 40% (n=5) | 71% | 7 |
| debate_gap | 43% | 100% (n=3) | 100% (n=2) | 0% | 7 |
| judge | 57% | 100% (n=4) | 100% (n=3) | 0% | 7 |
| final_decision | 0% |  (n=0) |  (n=0) | 0% | 7 |

Base rate: 0% of non-flat weeks went up, so always-bullish scores that hit rate.