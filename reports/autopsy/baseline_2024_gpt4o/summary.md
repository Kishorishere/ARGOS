# Decision forensics: baseline_2024_gpt4o

Journals: `logs/decisions/nasdaq_focus` · 214 decisions · tickers ['CELH', 'KO', 'NVDA', 'ORCL', 'PLTR', 'TSLA'] · profile `default_swing` (03421ffbe078): 1d ±0.8/±2.0, 1w ±2.0/±5.0, 1m ±4.0/±10.0 · gray soft

Decisions with an agent error: 0 · Kronos missing: 19 · mean tokens/decision: 26666

## Desk score per horizon (vs naive policies on the same dates)

| h | n | Argos soft acc [95% CI] | path acc | always-HOLD | always-BUY | always-SELL | random same mix | macro-F1 (Argos / HOLD) | UP capture | DOWN capture | wrong-way | missed big | B/H/S |
|---|---:|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|
| 1d | 214 | 64.5 [58–71] | 62.6 | 67.3 | 30.8 | 32.7 | 61.2 | 0.31 / 0.23 | 22% of 36 | 0% of 34 | 10 | 56 | 34/179/1 |
| 1w | 214 | 65.0 [58–71] | 64.5 | 69.2 | 35.5 | 27.1 | 63.4 | 0.31 / 0.24 | 19% of 42 | 0% of 24 | 7 | 56 | 34/179/1 |
| 1m | 214 | 58.9 [52–66] | 57.9 | 61.7 | 43.5 | 23.8 | 58.5 | 0.29 / 0.21 | 18% of 60 | 0% of 22 | 8 | 69 | 34/179/1 |

## Where the 1-week big moves were lost (66 UP/DOWN weeks)

| first blocking stage | n | share |
|---|---:|---:|
| risk_zero_size | 51 | 77% |
| ok | 8 | 12% |
| risk_veto | 5 | 8% |
| pm_wrong_way | 2 | 3% |

## Stage contribution (each stage's own direction vs the realized 1-week zone)

Call = +1 bullish / −1 bearish / 0 abstain. Hit = bullish on UP or GRAY+, bearish on DOWN or GRAY−. Big-move hit = right direction on UP/DOWN weeks only.

| stage | coverage (non-abstain) | hit rate when calling | big-move hit rate | bullish share | n |
|---|---:|---:|---:|---:|---:|
| fundamentals | 32% | 65% (n=55) | 73% (n=30) | 99% | 214 |
| sentiment | 26% | 69% (n=45) | 77% (n=26) | 95% | 214 |
| technicals | 81% | 44% (n=110) | 39% (n=54) | 19% | 214 |
| kronos_sign | 91% | 45% (n=126) | 49% (n=63) | 37% | 214 |
| ensemble_1w | 93% | 48% (n=128) | 50% (n=66) | 50% | 214 |
| debate_gap | 78% | 52% (n=106) | 56% (n=48) | 50% | 214 |
| judge | 100% | 57% (n=134) | 62% (n=66) | 55% | 214 |
| final_decision | 16% | 70% (n=23) | 80% (n=10) | 97% | 214 |

Base rate: 57% of non-flat weeks went up, so always-bullish scores that hit rate.