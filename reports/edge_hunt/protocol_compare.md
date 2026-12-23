# P1: the same agent decisions, scored by the papers' protocol and by ours

316 journalled weekly decisions of the full agent desk (analysts, debate, judge, risk, PM), 8 tickers, 5-session holding. No new LLM calls.

## A. Paper protocol (per ticker, no costs, accuracy on trades only, vs buy-and-hold)

| set | ticker | calls B/H/S | accuracy on trades | strategy return | Sharpe | buy-and-hold return | B&H Sharpe | best quarter Sharpe (return) | B&H Sharpe, same quarter |
|---|---|---|---:|---:|---:|---:|---:|---|---:|
| 2024 desk (nasdaq_focus) | NVDA | 17/36/0 | 82% (17) | +84.1% | 2.40 | +204.0% | 2.41 | 4.53 (+45.5%, 2024-01-02..2024-03-26) | 5.83 |
| 2024 desk (nasdaq_focus) | TSLA | 0/53/0 | nan% (0) | +0.0% | nan | +65.4% | 1.02 | no trades | |
| 2024 desk (nasdaq_focus) | ORCL | 6/47/0 | 50% (6) | -4.8% | -0.57 | +65.5% | 1.65 | 2.00 (+3.2%, 2024-04-23..2024-07-16) | 2.50 |
| 2024 desk (nasdaq_focus) | KO | 10/42/1 | 82% (11) | +6.5% | 0.71 | +3.5% | 0.31 | 4.37 (+11.1%, 2024-06-18..2024-09-10) | 4.76 |
| 2026 desk (Kronos-base arm) | SMCI | 0/26/0 | nan% (0) | +0.0% | nan | -51.9% | -1.14 | no trades | |
| 2026 desk (Kronos-base arm) | RKLB | 0/26/0 | nan% (0) | +0.0% | nan | -58.9% | -1.94 | no trades | |
| 2026 desk (Kronos-base arm) | CRWD | 1/25/0 | 0% (1) | -9.3% | -1.41 | +20.8% | 0.87 | -2.00 (-9.3%, 2026-06-01..2026-08-24) | 1.14 |
| 2026 desk (Kronos-base arm) | AMZN | 1/25/0 | 100% (1) | +2.1% | 1.41 | -0.3% | 0.18 | 2.00 (+2.1%, 2026-07-20..2026-10-12) | 0.44 |

## B. Rigorous protocol (pooled, abstentions counted, base rate, costs, intervals)

| set | decisions | trades | accuracy on trades (95%) | always-up on the same weeks | net mean % / week (95%) | always-long mean % / week |
|---|---:|---:|---|---:|---|---:|
| 2024 desk (nasdaq_focus) | 212 | 34 | 76.5% (60.0-87.6%) | 73.5% | +0.30 (+0.03, +0.59) | +1.23 |
| 2026 desk (Kronos-base arm) | 104 | 2 | 50.0% (9.5-90.5%) | 50.0% | -0.07 (-0.27, +0.04) | -0.87 |
| all | 316 | 36 | 75.0% (58.9-86.2%) | 72.2% | +0.18 (-0.01, +0.38) | +0.54 |
