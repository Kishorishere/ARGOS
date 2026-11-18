# Historical-analog walk-forward (zero LLM)

Weekly as_of 2016-01-01 → 2025-10-31, k=30. Signal = analog 5d p_up − base 5d p_up (both from data before as_of). Rank-IC = Spearman(signal, realized 5d return).

| Ticker | n | rank-IC | 95% CI | n(|sig|≥0.10) | hit rate (strong) | always-up |
|---|---:|---:|---|---:|---:|---:|
| NVDA | 513 | +0.068 | [-0.029, +0.150] | 166 | 48.8% | 60.0% |
| TSLA | 513 | +0.022 | [-0.071, +0.108] | 207 | 50.2% | 52.4% |
| ORCL | 513 | +0.047 | [-0.045, +0.136] | 215 | 47.0% | 55.0% |
| KO | 513 | -0.005 | [-0.097, +0.078] | 184 | 49.5% | 54.0% |
| POOLED | 2052 | +0.031 | [-0.011, +0.075] | 772 | 48.8% | 55.4% |

A CI that straddles 0 means no demonstrated predictive information at this sample size.
