# Decision-layer replay: rklb_ksmall_pilot

7 decisions with every arm present. Evidence (analysts, Kronos, debate, judge) fixed from the journals; risk rules + PM re-run. Profile default_swing, soft gray. Preliminary while n < 30.

## 1d (n=7; zones UP 2 · GRAY+ 0 · FLAT 1 · GRAY- 0 · DOWN 4)

| policy | soft acc [95% CI] | macro-F1 | UP capture | DOWN capture | wrong-way | missed big | B/H/S | McNemar vs original |
|---|---|---:|---:|---:|---:|---:|---|---|
| original | 14 [0–43] | 0.08 | 0% | 0% | 0 | 6 | 0/7/0 | — |
| F0 | 0 [0–0] | 0.00 | 0% | 0% | 1 | 5 | 0/5/2 | +0/−1, p=1.0 |
| F01 | 14 [0–43] | 0.11 | 0% | 25% | 0 | 5 | 0/5/2 | +1/−1, p=1.0 |
| F013 | 29 [0–57] | 0.19 | 0% | 50% | 0 | 4 | 0/4/3 | +2/−1, p=1.0 |
| F013-llm | 29 [0–57] | 0.19 | 0% | 50% | 0 | 4 | 0/4/3 | +2/−1, p=1.0 |
| L0 | 14 [0–43] | 0.08 | 0% | 0% | 0 | 6 | 0/7/0 | +0/−0, p=1.0 |
| always-HOLD / BUY / SELL | 14 / 29 / 57 | | | | | | | |

## 1w (n=7; zones UP 0 · GRAY+ 0 · FLAT 0 · GRAY- 2 · DOWN 5)

| policy | soft acc [95% CI] | macro-F1 | UP capture | DOWN capture | wrong-way | missed big | B/H/S | McNemar vs original |
|---|---|---:|---:|---:|---:|---:|---|---|
| original | 29 [0–57] | 0.00 | 0% | 0% | 0 | 5 | 0/7/0 | — |
| F0 | 57 [29–86] | 0.19 | 0% | 40% | 0 | 3 | 0/5/2 | +2/−0, p=0.5 |
| F01 | 57 [14–86] | 0.19 | 0% | 40% | 0 | 3 | 0/5/2 | +2/−0, p=0.5 |
| F013 | 57 [14–86] | 0.19 | 0% | 40% | 0 | 3 | 0/4/3 | +2/−0, p=0.5 |
| F013-llm | 57 [14–86] | 0.19 | 0% | 40% | 0 | 3 | 0/4/3 | +2/−0, p=0.5 |
| L0 | 29 [0–57] | 0.00 | 0% | 0% | 0 | 5 | 0/7/0 | +0/−0, p=1.0 |
| always-HOLD / BUY / SELL | 29 / 0 / 100 | | | | | | | |

## 1m (n=7; zones UP 0 · GRAY+ 1 · FLAT 0 · GRAY- 0 · DOWN 6)

| policy | soft acc [95% CI] | macro-F1 | UP capture | DOWN capture | wrong-way | missed big | B/H/S | McNemar vs original |
|---|---|---:|---:|---:|---:|---:|---|---|
| original | 14 [0–43] | 0.00 | 0% | 0% | 0 | 6 | 0/7/0 | — |
| F0 | 43 [14–86] | 0.17 | 0% | 33% | 0 | 4 | 0/5/2 | +2/−0, p=0.5 |
| F01 | 43 [14–71] | 0.17 | 0% | 33% | 0 | 4 | 0/5/2 | +2/−0, p=0.5 |
| F013 | 57 [14–86] | 0.22 | 0% | 50% | 0 | 3 | 0/4/3 | +3/−0, p=0.25 |
| F013-llm | 57 [14–86] | 0.22 | 0% | 50% | 0 | 3 | 0/4/3 | +3/−0, p=0.25 |
| L0 | 14 [0–43] | 0.00 | 0% | 0% | 0 | 6 | 0/7/0 | +0/−0, p=1.0 |
| always-HOLD / BUY / SELL | 14 / 14 / 86 | | | | | | | |
