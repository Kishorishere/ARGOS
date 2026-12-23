# R1: E5 ranker on mid-caps it has never seen

Pre-registered in `docs/plan/edge_hunt.md` (R1). 184 mid-cap stocks, none in the training panel. Long top decile, short bottom decile; net of 0.20% per spread per period; moving-block bootstrap intervals. Only `frozen 1m` has a pass line.

| arm | periods | stocks per period | mean net % per period [95% CI] | p | 2016-19 | 2020-23 | 2024-26 | rank IC (t) | verdict |
|---|---:|---:|---|---:|---:|---:|---:|---|---|
| frozen 1m | 142 | 180 | +1.314 [+0.547, +2.104] | 0.003 | +1.531 | +1.074 | +1.353 | +0.037 (+3.2) | PASS |
| midself 1m | 142 | 180 | +18.939 [+1.873, +52.550] | 0.000 | +1.823 | +47.862 | +1.564 | +0.064 (+6.5) | secondary |
| frozen 1w | 570 | 180 | -2.403 [-7.440, +0.195] | 0.360 | -0.072 | -6.688 | +0.285 | +0.026 (+4.3) | secondary |
| midself 1w | 570 | 180 | +2.643 [+0.096, +7.604] | 0.003 | +0.316 | +6.879 | +0.020 | +0.030 (+5.3) | secondary |

## Robustness (run after the primary result; not pre-registered)
The secondary rows are distorted by a Yahoo data error: CHRD (Oasis Petroleum's bankruptcy exit, Nov 2020) shows
1-month "returns" of +29,000% to +42,000%; GME's Jan 2021 squeeze adds +822%. The primary result does not depend on them:

| frozen 1m variant | mean net % per month [95% CI] | p | 2016-19 / 2020-23 / 2024-26 | pass line |
|---|---|---:|---|---|
| as registered | +1.314 [+0.547, +2.104] | 0.003 | +1.53 / +1.07 / +1.35 | met |
| without GME | +1.171 [+0.364, +1.960] | 0.003 | +1.52 / +0.61 / +1.48 | met |
| each return clipped at +/-50% | +1.261 [+0.510, +1.989] | 0.001 | +1.56 / +0.84 / +1.45 | met |
| decile medians instead of means | +1.000 [+0.300, +1.733] | 0.010 | +1.43 / +0.32 / +1.37 | met |

At 1w the frozen ranker does not pay after costs once the data error is clipped: +0.06% per week [-0.17, +0.29].
