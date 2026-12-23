# Decision scorecard and move-size gate (zero tokens)

1-week horizon, soft scoring (band 2%, critical 5%), gross returns. Journals: weekly 2026-06-01 to 2026-11-23. All journal rows are preliminary (few trades).

## 1. The journalled arms

| Arm | n | BUY / SELL / HOLD | soft accuracy [95% CI] | always-HOLD | always-BUY | always-SELL | knows every sign, always trades | minus always-HOLD, pts [95% CI] | direction right on trades [95% CI] | reached the band | mean signed return % [95% CI] | HOLDs that stayed inside the critical level | all weeks inside it | big moves | caught | missed while holding | wrong-way trades | caught if the same calls were shuffled (p) |
|---|---:|---|---|---:|---:|---:|---:|---|---|---|---|---|---:|---:|---:|---:|---:|---|
| Legacy desk (SMCI, RKLB, CRWD, AMZN) | 104 | 2 / 0 / 102 | 41.3% [34, 50] | 41.3% | 36.5% | 46.2% | 82.7% | +0.0 [+0.0, +0.0] | 1 of 2 | 1 of 2 | n/a | 42 of 102 (41%, [32, 51]) | 41% | 61 | 0 | 60 | 1 | 0.5 (p = 1.00) |
| Brain v2 (CRWD, AMZN) | 39 | 4 / 15 / 20 | 48.7% [32, 65] | 59.0% | 33.3% | 38.5% | 71.8% | -10.3 [-28.6, +8.1] | 12 of 19 (63%, [41, 81]) | 9 of 19 (47%, [27, 68]) | +1.80 [-0.54, +4.06] | 10 of 20 (50%, [30, 70]) | 59% | 16 | 4 | 10 | 5 | 4.2 (p = 0.66) |
| Kronos-tier rule (7 megacaps) | 182 | 21 / 18 / 143 | 69.8% [63, 76] | 75.8% | 29.1% | 33.5% | 62.6% | -6.0 [-12.6, +0.5] | 22 of 39 (56%, [41, 71]) | 17 of 39 (44%, [29, 59]) | +1.23 [-0.69, +3.24] | 110 of 143 (77%, [69, 83]) | 76% | 44 | 9 | 33 | 9 | 4.7 (p = 0.03) |

Placement against chance: the arm's own calls dealt at random across its own weeks, 5,000 times.

| Arm | big moves caught | same calls shuffled (p) | macro-F1 | shuffled (p) | always-HOLD macro-F1 | soft accuracy | shuffled (p) |
|---|---:|---|---:|---|---:|---:|---|
| Brain v2 (CRWD, AMZN) | 4 | 4.2 (p = 0.66) | 0.334 | 0.316 (p = 0.41) | 0.193 | 48.7% | 48.4% (p = 0.55) |
| Kronos-tier rule (7 megacaps) | 9 | 4.7 (p = 0.03) | 0.412 | 0.319 (p = 0.02) | 0.252 | 69.8% | 66.3% (p = 0.07) |

## 2. Did the desk trade the weeks that moved?

| Arm | weeks | n | stayed inside +/-5% | mean abs move % | mean model P(move beyond 5%) |
|---|---|---:|---:|---:|---:|
| Legacy desk (SMCI, RKLB, CRWD, AMZN) | trade weeks | 2 | 50% | 5.70 | 0.34 |
| Legacy desk (SMCI, RKLB, CRWD, AMZN) | HOLD weeks | 102 | 41% | 7.71 | 0.52 |
| Brain v2 (CRWD, AMZN) | trade weeks | 19 | 68% | 4.25 | 0.35 |
| Brain v2 (CRWD, AMZN) | HOLD weeks | 20 | 50% | 5.80 | 0.36 |
| Kronos-tier rule (7 megacaps) | trade weeks | 39 | 72% | 4.07 | 0.25 |
| Kronos-tier rule (7 megacaps) | HOLD weeks | 143 | 77% | 3.49 | 0.26 |

| Arm | gate open on | model P(big) AUC on these rows | soft accuracy as journalled | journalled trades kept only inside the gate (trades left) | always-HOLD | trade weeks vs HOLD weeks inside +/-5%: Fisher p |
|---|---:|---:|---:|---|---:|---:|
| Legacy desk (SMCI, RKLB, CRWD, AMZN) | 53% | 0.66 | 41.3% | 41.3% (0) | 41.3% | n/a |
| Brain v2 (CRWD, AMZN) | 13% | 0.76 | 48.7% | 64.1% (3) | 59.0% | 0.33 |
| Kronos-tier rule (7 megacaps) | 3% | 0.74 | 69.8% | 76.4% (1) | 75.8% | 0.53 |

The zero-token rule (HOLD outside the gate; inside it the larger of the model's up and down probabilities) on the same rows. The 2026 predictions come from a model trained through 2025. The gate was designed after these journals existed, so this is an illustration, not a test.

| Rows | n | rule BUY / SELL / HOLD | rule soft accuracy | the arm as journalled | always-HOLD | rule minus the arm, points [95% CI] | rule right and arm wrong / the reverse (exact McNemar p) | rule direction right on its trades |
|---|---:|---|---:|---:|---:|---|---|---|
| Legacy desk (SMCI, RKLB, CRWD, AMZN) | 104 | 23 / 32 / 49 | 49.0% | 41.3% | 41.3% | +7.7 [-4.8, +20.2] | 20 / 12 (p = 0.22) | 31 of 55 |
| Brain v2 (CRWD, AMZN) | 39 | 3 / 2 / 34 | 59.0% | 48.7% | 59.0% | +10.3 [-7.9, +28.6] | 8 / 4 (p = 0.39) | 1 of 5 |
| Kronos-tier rule (7 megacaps) | 182 | 5 / 1 / 176 | 74.7% | 69.8% | 75.8% | +4.9 [-2.7, +12.1] | 20 / 11 (p = 0.15) | 1 of 6 |
| all three arms' decisions | 325 | | 64.6% | 58.2% | | +6.5 [+0.0, +13.3] | 48 / 27 (not independent: two arms share CRWD and AMZN dates) | |

## 3. The PM's own zone probabilities against outcomes (Brain v2 journals)

| Rows | n | moved beyond 5%: realised | PM's mean probability | model's mean probability | PM AUC | model AUC | PM Brier | model Brier | base-rate Brier | stayed inside 2%: realised | PM | model |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| CRWD and AMZN | 35 | 37% | 41% | 33% | 0.65 | 0.74 | 0.222 | 0.196 | 0.233 | 29% | 23% | 33% |
| AMZN | 24 | 21% | 36% | 23% | 0.45 | 0.51 | 0.191 | 0.177 | 0.165 | 42% | 26% | 39% |

## 3b. The size reading the pipeline already has: the forecast node's band

`argos/nodes/forecast.py` sets p10 and p90 = expected return -/+ 1.2 x ATR% x sqrt(sessions), and the PM prompt prints them. A calibrated p10-p90 band holds 80% of outcomes. Implied probabilities read the band as the 10th and 90th percentiles of a normal distribution.

| Horizon | Rows | n | outcome inside the band | implied chance of a move beyond the critical level | realised | band-width AUC for a big move | implied chance of staying inside the HOLD band | realised | p_up AUC for direction |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1w | legacy journals, 4 tickers | 104 | 85% | 69% | 59% | 0.65 | 13% | 17% | 0.54 |
| 1w | Brain v2 journals | 39 | 82% | 55% | 41% | 0.75 | 19% | 28% | 0.55 |
| 1w | legacy journals, AMZN | 26 | 88% | 47% | 23% | 0.49 | 23% | 42% | 0.47 |
| 1w | legacy journals, CRWD | 26 | 77% | 70% | 81% | 0.53 | 12% | 4% | 0.51 |
| 1w | legacy journals, RKLB | 26 | 88% | 79% | 58% | 0.62 | 9% | 8% | 0.71 |
| 1w | legacy journals, SMCI | 26 | 85% | 79% | 73% | 0.41 | 8% | 15% | 0.52 |
| 1m | legacy journals, 4 tickers | 96 | 96% | 65% | 54% | 0.75 | 15% | 23% | 0.56 |
| 1m | Brain v2 journals | 35 | 97% | 50% | 29% | 0.76 | 22% | 40% | 0.44 |
| 1m | legacy journals, AMZN | 24 | 100% | 42% | 17% | 0.75 | 26% | 46% | 0.39 |
| 1m | legacy journals, CRWD | 24 | 92% | 67% | 50% | 0.48 | 14% | 25% | 0.66 |
| 1m | legacy journals, RKLB | 24 | 100% | 77% | 67% | 0.54 | 9% | 17% | 0.66 |
| 1m | legacy journals, SMCI | 24 | 92% | 75% | 83% | 0.55 | 10% | 4% | 0.45 |

The same band formula on the whole panel (centre zero, since the panel has no Kronos forecast):

| Horizon | Rows | n | outcome inside +/-1.2 x ATR% x sqrt(sessions) | multiplier that would hold 80% | implied chance of a move beyond the critical level | realised | implied chance of staying inside the HOLD band | realised |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1w | all 244 stocks, 2010-2026 | 183,158 | 90.3% | 0.88 | 33% | 21% | 33% | 45% |
| 1w | 7 megacaps | 5,963 | 89.0% | 0.94 | 31% | 20% | 34% | 43% |
| 1w | SMCI, RKLB, CRWD, AMZN | 2,362 | 88.2% | 0.94 | 49% | 38% | 23% | 33% |
| 1m | all 244 stocks, 2010-2026 | 182,426 | 89.6% | 0.92 | 34% | 23% | 32% | 41% |
| 1m | 7 megacaps | 5,942 | 87.5% | 0.99 | 31% | 23% | 33% | 39% |
| 1m | SMCI, RKLB, CRWD, AMZN | 2,350 | 86.9% | 0.97 | 50% | 41% | 22% | 26% |

## 4. The move-size gate, out of sample 2016-2026 (all 244 stocks unless stated)

AUC for a move beyond 5% next week: model 0.786, ATR% alone 0.764, the stock's 60-session sd of weekly returns alone 0.743. The plain-volatility gate opens when that sd is above 8.4%. Earnings due within 5 sessions: 45% big moves against 22% otherwise.

| Gate | rows | gate open | HOLD right, gate closed | HOLD right, gate open | moved at least 2%, gate open | direction accuracy needed to beat HOLD inside |
|---|---|---:|---:|---:|---:|---:|
| model | all 244 | 9.7% | 80.6% | 38.9% | 83.7% | 46% |
| model | 7 megacaps | 5.0% | 81.7% | 45.7% | 78.4% | 58% |
| model | SMCI, RKLB, CRWD, AMZN | 24.6% | 66.2% | 41.8% | 80.4% | 52% |
| model | 2022 only | 25.8% | 72.4% | 48.3% | 77.8% | 62% |
| plain volatility (no model) | all 244 | 12.0% | 81.1% | 43.6% | 80.9% | 54% |
| plain volatility (no model) | 7 megacaps | 4.3% | 80.7% | 61.4% | 69.6% | 88% |
| plain volatility (no model) | SMCI, RKLB, CRWD, AMZN | 32.4% | 68.0% | 44.0% | 79.2% | 56% |
| plain volatility (no model) | 2022 only | 20.5% | 73.0% | 39.7% | 82.4% | 48% |

## 5. Where the size skill comes from

AUC for a move beyond the critical level, out of sample 2016-2026. Within one stock = mean of per-ticker AUCs (which weeks of this stock). Across stocks = mean of per-date AUCs (which stocks this week). The last predictor knows only how often the stock made big moves in the past (expanding, outcomes known at the as-of date), so it has no timing by construction.

| Horizon | Predictor | pooled | within one stock through time | across stocks in one week |
|---|---|---:|---:|---:|
| 1w | model | 0.786 | 0.694 | 0.792 |
| 1w | ATR% | 0.764 | 0.649 | 0.759 |
| 1w | 60-session sd of weekly returns | 0.743 | 0.611 | 0.749 |
| 1w | the stock's own past big-move rate (no timing) | 0.716 | 0.497 | 0.743 |
| 1m | model | 0.765 | 0.647 | 0.762 |
| 1m | ATR% | 0.751 | 0.620 | 0.745 |
| 1m | 60-session sd of weekly returns | 0.737 | 0.596 | 0.741 |
| 1m | the stock's own past big-move rate (no timing) | 0.719 | 0.485 | 0.737 |

## 6. The gate in the journal window (2026-06-01 to 2026-11-30, model trained through 2025)

| Rows | n | gate open | HOLD right, gate closed | HOLD right, gate open | model's mean P(move beyond 5%) | realised |
|---|---:|---:|---:|---:|---:|---:|
| all 244 stocks | 6,588 | 14% | 74% | 38% | 31% | 31% |
| SMCI, RKLB, CRWD, AMZN | 108 | 51% | 53% | 35% | 51% | 56% |
| SMCI | 27 | 89% | 33% | 29% | 64% | 70% |
| RKLB | 27 | 89% | 33% | 46% | 64% | 56% |
| CRWD | 27 | 26% | 25% | 14% | 51% | 78% |
| AMZN | 27 | 0% | 78% | n/a | 25% | 22% |

Per ticker in this window, realised minus predicted big-move rate: mean -0.1 points, sd 8.5. 4 of 244 tickers were under-predicted by 20 points or more: CRWD (+27), NVDA (+26), PANW (+25), ADBE (+22).

What the committee spent on weeks the gate would have closed (LLM tokens from the journals):

| Arm | Ticker | decisions | gate open | trades (inside the gate) | tokens per decision | tokens on gate-closed weeks | desk scored correct on gate-closed weeks | always-HOLD on the same weeks |
|---|---|---:|---:|---|---:|---|---:|---:|
| Brain v2 | AMZN | 26 | 0 | 12 (0) | 14,318 | 372,266 of 372,266 (100%) | 54% | 77% |
| Brain v2 | CRWD | 13 | 5 | 7 (3) | 14,640 | 121,809 of 190,320 (64%) | 25% | 25% |
| legacy | AMZN | 26 | 0 | 1 (0) | 15,492 | 402,805 of 402,805 (100%) | 77% | 77% |
| legacy | CRWD | 26 | 7 | 1 (0) | 16,094 | 311,493 of 418,454 (74%) | 21% | 21% |
| legacy | RKLB | 26 | 24 | 0 (0) | 15,224 | 33,498 of 395,832 (8%) | 0% | 0% |
| legacy | SMCI | 26 | 24 | 0 (0) | 16,207 | 33,128 of 421,384 (8%) | 0% | 0% |
| Brain v2 | all | 39 | 5 | 19 (3) | 14,425 | 494,075 of 562,586 (88%) | 47% | 65% |
| legacy | all | 104 | 55 | 2 (0) | 15,755 | 780,924 of 1,638,475 (48%) | 49% | 49% |
