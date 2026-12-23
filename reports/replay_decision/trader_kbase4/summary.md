# Decision-layer replay: trader_kbase4

104 decisions with every arm present. Evidence (analysts, Kronos, debate, judge) fixed from the journals; risk rules + PM re-run. Profile default_swing, soft gray. Preliminary while n < 30.

## 1d (n=104; zones UP 24 · GRAY+ 12 · FLAT 23 · GRAY- 14 · DOWN 31)

| policy | soft acc [95% CI] | macro-F1 | UP capture | DOWN capture | wrong-way | missed big | B/H/S | McNemar vs original |
|---|---|---:|---:|---:|---:|---:|---|---|
| original | 46 [37–56] | 0.15 | 0% | 0% | 1 | 54 | 2/102/0 | — |
| T0 | 37 [28–46] | 0.26 | 88% | 10% | 42 | 3 | 89/6/9 | +24/−34, p=0.237 |
| T1 | 48 [38–58] | 0.39 | 54% | 65% | 32 | 1 | 42/4/58 | +33/−31, p=0.9007 |
| T1-llm | 46 [37–56] | 0.30 | 17% | 94% | 33 | 1 | 14/3/87 | +33/−33, p=1.0 |
| always-HOLD / BUY / SELL | 47 / 35 / 43 | | | | | | | |

Decision scorecard (gross returns, whole dates resampled; a share needs 5 trades before a percentage is shown):

| Arm | n | BUY / SELL / HOLD | soft accuracy [95% CI] | always-HOLD | always-BUY | always-SELL | knows every sign, always trades | minus always-HOLD, pts [95% CI] | direction right on trades [95% CI] | reached the band | mean signed return % [95% CI] | HOLDs that stayed inside the critical level | all weeks inside it | big moves | caught | missed while holding | wrong-way trades | caught if the same calls were shuffled (p) |
|---|---:|---|---|---:|---:|---:|---:|---|---|---|---|---|---:|---:|---:|---:|---:|---|
| original | 104 | 2 / 0 / 102 | 46.2% [38, 55] | 47.1% | 34.6% | 43.3% | 77.9% | -1.0 [-2.9, +0.0] | 1 of 2 | 0 of 2 | n/a | 48 of 102 (47%, [38, 57]) | 47% | 55 | 0 | 54 | 1 | 0.4 (p = 1.00) |
| T0 | 104 | 89 / 9 / 6 | 36.5% [25, 49] | 47.1% | 34.6% | 43.3% | 77.9% | -10.6 [-26.0, +5.8] | 47 of 98 (48%, [38, 58]) | 35 of 98 (36%, [27, 46]) | +0.17 [-0.81, +1.14] | 3 of 6 (50%, [19, 81]) | 47% | 55 | 24 | 3 | 42 | 23.2 (p = 0.44) |
| T1 | 104 | 42 / 58 / 4 | 48.1% [39, 57] | 47.1% | 34.6% | 43.3% | 77.9% | +1.0 [-13.5, +16.3] | 63 of 100 (63%, [53, 72]) | 47 of 100 (47%, [38, 57]) | +0.58 [-0.31, +1.53] | 3 of 4 | 47% | 55 | 33 | 1 | 32 | 26.8 (p = 0.06) |
| T1-llm | 104 | 14 / 87 / 3 | 46.2% [35, 58] | 47.1% | 34.6% | 43.3% | 77.9% | -1.0 [-16.3, +15.4] | 60 of 101 (59%, [50, 68]) | 46 of 101 (46%, [36, 55]) | +0.51 [-0.54, +1.53] | 2 of 3 | 47% | 55 | 33 | 1 | 33 | 29.1 (p = 0.09) |

Money view (1d): realized move per trade net of 0.1% round-trip cost; sized P&L = sum of size x net move, % of equity (replayed arms only; the original journals' sizes are not replayed):

| policy | trades | direction right | mean net move per trade | sized P&L % of equity |
|---|---:|---:|---:|---:|
| original | 2 | 1 | -1.84% | — |
| T0 | 98 | 47 | +0.07% | -0.08 |
| T1 | 100 | 63 | +0.48% | +2.85 |
| T1-llm | 101 | 60 | +0.41% | — |

## 1w (n=104; zones UP 25 · GRAY+ 13 · FLAT 18 · GRAY- 12 · DOWN 36)

| policy | soft acc [95% CI] | macro-F1 | UP capture | DOWN capture | wrong-way | missed big | B/H/S | McNemar vs original |
|---|---|---:|---:|---:|---:|---:|---|---|
| original | 41 [33–51] | 0.12 | 0% | 0% | 1 | 60 | 2/102/0 | — |
| T0 | 33 [24–42] | 0.19 | 80% | 8% | 47 | 5 | 89/6/9 | +23/−32, p=0.2806 |
| T1 | 46 [37–56] | 0.34 | 36% | 56% | 40 | 0 | 42/4/58 | +29/−24, p=0.5831 |
| T1-llm | 49 [39–59] | 0.30 | 12% | 89% | 36 | 0 | 14/3/87 | +35/−27, p=0.3742 |
| always-HOLD / BUY / SELL | 41 / 37 / 46 | | | | | | | |

Decision scorecard (gross returns, whole dates resampled; a share needs 5 trades before a percentage is shown):

| Arm | n | BUY / SELL / HOLD | soft accuracy [95% CI] | always-HOLD | always-BUY | always-SELL | knows every sign, always trades | minus always-HOLD, pts [95% CI] | direction right on trades [95% CI] | reached the band | mean signed return % [95% CI] | HOLDs that stayed inside the critical level | all weeks inside it | big moves | caught | missed while holding | wrong-way trades | caught if the same calls were shuffled (p) |
|---|---:|---|---|---:|---:|---:|---:|---|---|---|---|---|---:|---:|---:|---:|---:|---|
| original | 104 | 2 / 0 / 102 | 41.3% [34, 50] | 41.3% | 36.5% | 46.2% | 82.7% | +0.0 [+0.0, +0.0] | 1 of 2 | 1 of 2 | n/a | 42 of 102 (41%, [32, 51]) | 41% | 61 | 0 | 60 | 1 | 0.5 (p = 1.00) |
| T0 | 104 | 89 / 9 / 6 | 32.7% [23, 42] | 41.3% | 36.5% | 46.2% | 82.7% | -8.7 [-22.1, +5.8] | 42 of 98 (43%, [34, 53]) | 33 of 98 (34%, [25, 43]) | -1.29 [-3.61, +0.92] | 1 of 6 (17%, [3, 56]) | 41% | 61 | 23 | 5 | 47 | 24.5 (p = 0.80) |
| T1 | 104 | 42 / 58 / 4 | 46.2% [34, 59] | 41.3% | 36.5% | 46.2% | 82.7% | +4.8 [-11.5, +21.2] | 50 of 100 (50%, [40, 60]) | 44 of 100 (44%, [35, 54]) | +0.02 [-2.19, +2.29] | 4 of 4 | 41% | 61 | 29 | 0 | 40 | 30.1 (p = 0.67) |
| T1-llm | 104 | 14 / 87 / 3 | 49.0% [38, 61] | 41.3% | 36.5% | 46.2% | 82.7% | +7.7 [-7.7, +22.1] | 53 of 101 (52%, [43, 62]) | 48 of 101 (48%, [38, 57]) | +1.06 [-1.42, +3.50] | 3 of 3 | 41% | 61 | 35 | 0 | 36 | 33.5 (p = 0.36) |

Money view (1w): realized move per trade net of 0.1% round-trip cost; sized P&L = sum of size x net move, % of equity (replayed arms only; the original journals' sizes are not replayed):

| policy | trades | direction right | mean net move per trade | sized P&L % of equity |
|---|---:|---:|---:|---:|
| original | 2 | 1 | -3.66% | — |
| T0 | 98 | 42 | -1.39% | -6.22 |
| T1 | 100 | 50 | -0.08% | -1.54 |
| T1-llm | 101 | 53 | +0.96% | — |

## 1m (n=96; zones UP 23 · GRAY+ 12 · FLAT 22 · GRAY- 10 · DOWN 29)

| policy | soft acc [95% CI] | macro-F1 | UP capture | DOWN capture | wrong-way | missed big | B/H/S | McNemar vs original |
|---|---|---:|---:|---:|---:|---:|---|---|
| original | 45 [34–55] | 0.15 | 0% | 0% | 0 | 52 | 2/94/0 | — |
| T0 | 39 [28–48] | 0.23 | 83% | 7% | 36 | 3 | 85/6/5 | +21/−27, p=0.4709 |
| T1 | 43 [32–52] | 0.30 | 43% | 66% | 31 | 2 | 38/4/54 | +29/−31, p=0.8974 |
| T1-llm | 44 [34–53] | 0.30 | 9% | 97% | 33 | 1 | 13/3/80 | +30/−31, p=1.0 |
| always-HOLD / BUY / SELL | 46 / 36 / 41 | | | | | | | |

Decision scorecard (gross returns, whole dates resampled; a share needs 5 trades before a percentage is shown):

| Arm | n | BUY / SELL / HOLD | soft accuracy [95% CI] | always-HOLD | always-BUY | always-SELL | knows every sign, always trades | minus always-HOLD, pts [95% CI] | direction right on trades [95% CI] | reached the band | mean signed return % [95% CI] | HOLDs that stayed inside the critical level | all weeks inside it | big moves | caught | missed while holding | wrong-way trades | caught if the same calls were shuffled (p) |
|---|---:|---|---|---:|---:|---:|---:|---|---|---|---|---|---:|---:|---:|---:|---:|---|
| original | 96 | 2 / 0 / 94 | 44.8% [38, 52] | 45.8% | 36.5% | 40.6% | 77.1% | -1.0 [-3.1, +0.0] | 2 of 2 | 1 of 2 | n/a | 42 of 94 (45%, [35, 55]) | 46% | 52 | 0 | 52 | 0 | 0.5 (p = 1.00) |
| T0 | 96 | 85 / 5 / 6 | 38.5% [28, 49] | 45.8% | 36.5% | 40.6% | 77.1% | -7.3 [-18.8, +4.2] | 46 of 90 (51%, [41, 61]) | 34 of 90 (38%, [28, 48]) | -1.73 [-6.04, +2.65] | 3 of 6 (50%, [19, 81]) | 46% | 52 | 21 | 3 | 36 | 21.9 (p = 0.77) |
| T1 | 96 | 38 / 54 / 4 | 42.7% [33, 52] | 45.8% | 36.5% | 40.6% | 77.1% | -3.1 [-16.7, +9.4] | 48 of 92 (52%, [42, 62]) | 39 of 92 (42%, [33, 53]) | +2.27 [-0.99, +5.41] | 2 of 4 | 46% | 52 | 29 | 2 | 31 | 25.4 (p = 0.19) |
| T1-llm | 96 | 13 / 80 / 3 | 43.8% [32, 55] | 45.8% | 36.5% | 40.6% | 77.1% | -2.1 [-15.7, +12.5] | 49 of 93 (53%, [43, 63]) | 40 of 93 (43%, [33, 53]) | +2.80 [-1.54, +6.70] | 2 of 3 | 46% | 52 | 30 | 1 | 33 | 27.2 (p = 0.19) |

Money view (1m): realized move per trade net of 0.1% round-trip cost; sized P&L = sum of size x net move, % of equity (replayed arms only; the original journals' sizes are not replayed):

| policy | trades | direction right | mean net move per trade | sized P&L % of equity |
|---|---:|---:|---:|---:|
| original | 2 | 2 | +4.95% | — |
| T0 | 90 | 46 | -1.83% | -6.29 |
| T1 | 92 | 48 | +2.17% | +7.54 |
| T1-llm | 93 | 49 | +2.70% | — |
