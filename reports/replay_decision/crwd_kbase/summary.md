# Decision-layer replay: crwd_kbase

26 decisions with every arm present. Evidence (analysts, Kronos, debate, judge) fixed from the journals; risk rules + PM re-run. Profile default_swing, soft gray. Preliminary while n < 30.

## 1d (n=26; zones UP 6 · GRAY+ 5 · FLAT 4 · GRAY- 6 · DOWN 5)

| policy | soft acc [95% CI] | macro-F1 | UP capture | DOWN capture | wrong-way | missed big | B/H/S | McNemar vs original |
|---|---|---:|---:|---:|---:|---:|---|---|
| original | 58 [38–77] | 0.15 | 0% | 0% | 1 | 10 | 1/25/0 | — |
| F3h | 50 [31–69] | 0.21 | 0% | 20% | 4 | 8 | 0/18/8 | +1/−3, p=0.625 |
| F3h-llm | 50 [31–69] | 0.21 | 0% | 20% | 4 | 8 | 0/18/8 | +1/−3, p=0.625 |
| L0 | 58 [38–77] | 0.14 | 0% | 0% | 0 | 11 | 0/26/0 | +0/−0, p=1.0 |
| always-HOLD / BUY / SELL | 58 / 42 / 42 | | | | | | | |

## 1w (n=26; zones UP 11 · GRAY+ 2 · FLAT 1 · GRAY- 2 · DOWN 10)

| policy | soft acc [95% CI] | macro-F1 | UP capture | DOWN capture | wrong-way | missed big | B/H/S | McNemar vs original |
|---|---|---:|---:|---:|---:|---:|---|---|
| original | 19 [4–35] | 0.03 | 0% | 0% | 1 | 20 | 1/25/0 | — |
| F3h | 19 [4–35] | 0.04 | 0% | 10% | 5 | 15 | 0/18/8 | +1/−1, p=1.0 |
| F3h-llm | 19 [4–35] | 0.04 | 0% | 10% | 5 | 15 | 0/18/8 | +1/−1, p=1.0 |
| L0 | 19 [4–35] | 0.03 | 0% | 0% | 0 | 21 | 0/26/0 | +0/−0, p=1.0 |
| always-HOLD / BUY / SELL | 19 / 50 / 46 | | | | | | | |

## 1m (n=24; zones UP 9 · GRAY+ 4 · FLAT 6 · GRAY- 2 · DOWN 3)

| policy | soft acc [95% CI] | macro-F1 | UP capture | DOWN capture | wrong-way | missed big | B/H/S | McNemar vs original |
|---|---|---:|---:|---:|---:|---:|---|---|
| original | 50 [33–71] | 0.17 | 0% | 0% | 0 | 12 | 1/23/0 | — |
| F3h | 38 [21–58] | 0.18 | 0% | 33% | 4 | 8 | 0/16/8 | +1/−4, p=0.375 |
| F3h-llm | 38 [21–58] | 0.18 | 0% | 33% | 4 | 8 | 0/16/8 | +1/−4, p=0.375 |
| L0 | 50 [33–71] | 0.17 | 0% | 0% | 0 | 12 | 0/24/0 | +0/−0, p=1.0 |
| always-HOLD / BUY / SELL | 50 / 54 / 21 | | | | | | | |
