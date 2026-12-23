# Decision-layer replay: smci_kbase

26 decisions with every arm present. Evidence (analysts, Kronos, debate, judge) fixed from the journals; risk rules + PM re-run. Profile default_swing, soft gray. Preliminary while n < 30.

## 1d (n=26; zones UP 7 · GRAY+ 3 · FLAT 3 · GRAY- 2 · DOWN 11)

| policy | soft acc [95% CI] | macro-F1 | UP capture | DOWN capture | wrong-way | missed big | B/H/S | McNemar vs original |
|---|---|---:|---:|---:|---:|---:|---|---|
| original | 31 [12–50] | 0.08 | 0% | 0% | 0 | 18 | 0/26/0 | — |
| F013 | 38 [19–58] | 0.24 | 0% | 27% | 4 | 12 | 2/19/5 | +3/−1, p=0.625 |
| F013-llm | 46 [27–65] | 0.31 | 0% | 45% | 4 | 10 | 1/17/8 | +5/−1, p=0.2188 |
| F013h | 54 [35–73] | 0.43 | 14% | 55% | 5 | 7 | 3/13/10 | +7/−1, p=0.0703 |
| F013h-llm | 54 [35–73] | 0.41 | 14% | 64% | 4 | 7 | 1/13/12 | +8/−2, p=0.1094 |
| L0 | 31 [12–50] | 0.08 | 0% | 0% | 0 | 18 | 0/26/0 | +0/−0, p=1.0 |
| always-HOLD / BUY / SELL | 31 / 38 / 50 | | | | | | | |

## 1w (n=26; zones UP 7 · GRAY+ 2 · FLAT 4 · GRAY- 1 · DOWN 12)

| policy | soft acc [95% CI] | macro-F1 | UP capture | DOWN capture | wrong-way | missed big | B/H/S | McNemar vs original |
|---|---|---:|---:|---:|---:|---:|---|---|
| original | 27 [12–42] | 0.10 | 0% | 0% | 0 | 19 | 0/26/0 | — |
| F013 | 27 [12–46] | 0.18 | 0% | 17% | 4 | 14 | 2/19/5 | +2/−2, p=1.0 |
| F013-llm | 35 [19–54] | 0.25 | 0% | 33% | 4 | 12 | 1/17/8 | +4/−2, p=0.6875 |
| F013h | 35 [19–54] | 0.32 | 14% | 42% | 5 | 10 | 3/13/10 | +6/−4, p=0.7539 |
| F013h-llm | 50 [35–69] | 0.42 | 14% | 58% | 4 | 8 | 1/13/12 | +8/−2, p=0.1094 |
| L0 | 27 [12–42] | 0.10 | 0% | 0% | 0 | 19 | 0/26/0 | +0/−0, p=1.0 |
| always-HOLD / BUY / SELL | 27 / 35 / 50 | | | | | | | |

## 1m (n=23; zones UP 8 · GRAY+ 2 · FLAT 1 · GRAY- 1 · DOWN 11)

| policy | soft acc [95% CI] | macro-F1 | UP capture | DOWN capture | wrong-way | missed big | B/H/S | McNemar vs original |
|---|---|---:|---:|---:|---:|---:|---|---|
| original | 17 [4–35] | 0.03 | 0% | 0% | 0 | 19 | 0/23/0 | — |
| F013 | 17 [4–35] | 0.14 | 0% | 18% | 2 | 17 | 0/19/4 | +2/−2, p=1.0 |
| F013-llm | 13 [0–26] | 0.09 | 0% | 18% | 3 | 16 | 0/17/6 | +2/−3, p=1.0 |
| F013h | 35 [17–57] | 0.32 | 12% | 45% | 3 | 12 | 1/13/9 | +6/−2, p=0.2891 |
| F013h-llm | 26 [9–43] | 0.21 | 12% | 36% | 5 | 11 | 1/11/11 | +5/−3, p=0.7266 |
| L0 | 17 [4–35] | 0.03 | 0% | 0% | 0 | 19 | 0/23/0 | +0/−0, p=1.0 |
| always-HOLD / BUY / SELL | 17 / 43 / 52 | | | | | | | |
