# Edge hunt E1-E5 (zero tokens)

Pre-registered in `docs/plan/edge_hunt.md`. Test period 2016-2026, 244 survivors (long-only figures flattered). Net of costs (0.10% per position, 0.20% per long-short spread). Intervals: moving-block bootstrap over periods. PASS = mean > 0, 95% interval above 0, positive in all three eras.

| test | horizon | periods | mean net % per period [95% CI] | p (Holm) | 2016-19 | 2020-23 | 2024-26 | verdict |
|---|---|---:|---|---|---:|---:|---:|---|
| E1 market timing, buy fear (signal periods minus other periods, SPY) | 1m | 142 | +0.509 [-0.823, +1.838] | 0.413 (1.000) | +1.130 | +0.140 | +0.200 | fail |
| E1 market timing, buy fear (signal periods minus other periods, SPY) | 1w | 570 | +0.081 [-0.500, +0.701] | 0.721 (1.000) | +0.306 | +0.008 | -0.112 | fail |
| E2 short-term reversal, beta-adjusted, long-short | 1w | 570 | -0.194 [-0.539, +0.139] | 0.274 (1.000) | +0.049 | -0.504 | -0.102 | fail |
| E3 post-earnings drift vs SPY | 1m | 519 | -0.603 [-1.439, +0.061] | 0.081 (0.567) | -1.033 | -0.476 | -0.187 | fail |
| E3 post-earnings drift vs SPY | 1w | 522 | -0.226 [-0.516, +0.031] | 0.095 (0.570) | -0.313 | -0.198 | -0.148 | fail |
| E4 analyst rating drift vs SPY | 1m | 567 | -0.211 [-0.492, +0.070] | 0.135 (0.675) | -0.300 | -0.151 | -0.168 | fail |
| E4 analyst rating drift vs SPY | 1w | 570 | -0.169 [-0.282, -0.057] | 0.003 (0.027) | -0.069 | -0.323 | -0.097 | fail |
| E5 cross-sectional ML ranker, long-short | 1m | 142 | +1.210 [+0.034, +2.444] | 0.044 (0.352) | +0.958 | +0.188 | +3.030 | PASS |
| E5 cross-sectional ML ranker, long-short | 1w | 570 | +0.123 [-0.223, +0.445] | 0.501 (1.000) | +0.229 | -0.268 | +0.513 | fail |

- E1_1m: signal_share 0.268, spy_up_in_signal 0.605, spy_up_other 0.750, mean_signal 1.797, mean_other 1.189
- E1_1w: signal_share 0.254, spy_up_in_signal 0.614, spy_up_other 0.605, mean_signal 0.415, mean_other 0.234
- E3_1m: n_events 6527, hit 0.513
- E3_1w: n_events 6556, hit 0.515
- E4_1m: n_events 9586, hit 0.497, exploratory_against_rating_mean -0.096
- E4_1w: n_events 9637, hit 0.497, exploratory_against_rating_mean -0.048
- E5_1m: rank_ic_mean 0.043, rank_ic_t 2.827
- E5_1w: rank_ic_mean 0.034, rank_ic_t 4.714
