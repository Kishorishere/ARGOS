# Rule strategies vs buy-and-hold (zero LLM)

**Question:** Do simple published rules beat buy-and-hold out-of-sample after costs, and does the regime filter help?

In-sample 2010-01-01 → 2018-12-31; out-of-sample 2019-01-01 → 2026-11-17. Fills at next open, 5 bps/side base cost (stress 5, 10, 20), full allocation, parameters fixed. Deflated Sharpe with n_trials=6. Block-bootstrap 95% CIs.

## Out-of-sample, base cost

| Ticker | Strategy | CAGR | Sharpe | 95% CI | ΔSharpe vs B&H [95% CI] | Max DD | Exposure | Trades | DSR p |
|---|---|---:|---:|---|---|---:|---:|---:|---:|
| KO | buy_hold | +13.3% | +0.73 | [+0.04, +1.44] | — | -37.0% | 100% | 0 | — |
| KO | faber_10m | +2.1% | +0.21 | [-0.46, +0.95] | -0.52 [-0.87, -0.18] | -40.6% | 76% | 11 | 0.24 |
| KO | faber_10m+regime | +2.2% | +0.22 | [-0.46, +0.95] | -0.51 [-0.88, -0.17] | -40.6% | 75% | 11 | 0.25 |
| KO | rsi2 | +1.9% | +0.34 | [-0.26, +0.82] | -0.39 [-1.19, +0.39] | -7.3% | 11% | 68 | 0.36 |
| KO | rsi2+regime | +1.8% | +0.38 | [-0.20, +0.84] | -0.35 [-1.19, +0.50] | -9.0% | 8% | 50 | 0.40 |
| KO | trend_50_200 | +4.7% | +0.35 | [-0.30, +1.13] | -0.37 [-0.69, -0.06] | -37.0% | 79% | 7 | 0.38 |
| KO | trend_50_200+regime | +5.2% | +0.38 | [-0.27, +1.17] | -0.35 [-0.65, -0.02] | -37.0% | 78% | 7 | 0.41 |
| NVDA | buy_hold | +62.9% | +1.22 | [+0.57, +1.95] | — | -66.3% | 100% | 0 | — |
| NVDA | faber_10m | +48.7% | +1.13 | [+0.48, +1.78] | -0.09 [-0.44, +0.26] | -44.8% | 79% | 4 | 0.97 |
| NVDA | faber_10m+regime | +49.2% | +1.14 | [+0.50, +1.80] | -0.08 [-0.43, +0.27] | -44.8% | 78% | 4 | 0.97 |
| NVDA | rsi2 | +9.8% | +0.62 | [-0.06, +1.20] | -0.60 [-1.34, +0.15] | -22.1% | 10% | 69 | 0.68 |
| NVDA | rsi2+regime | +11.7% | +0.78 | [+0.12, +1.38] | -0.44 [-1.21, +0.32] | -23.4% | 9% | 59 | 0.83 |
| NVDA | trend_50_200 | +55.1% | +1.23 | [+0.62, +1.90] | +0.01 [-0.35, +0.35] | -37.6% | 79% | 2 | 0.98 |
| NVDA | trend_50_200+regime | +55.1% | +1.23 | [+0.62, +1.90] | +0.01 [-0.35, +0.35] | -37.6% | 79% | 2 | 0.98 |
| ORCL | buy_hold | +14.3% | +0.53 | [-0.14, +1.16] | — | -64.6% | 100% | 0 | — |
| ORCL | faber_10m | +10.6% | +0.48 | [-0.24, +1.15] | -0.05 [-0.49, +0.40] | -61.7% | 71% | 6 | 0.52 |
| ORCL | faber_10m+regime | +9.4% | +0.45 | [-0.28, +1.11] | -0.08 [-0.51, +0.37] | -61.7% | 69% | 6 | 0.48 |
| ORCL | rsi2 | -2.7% | -0.22 | [-0.87, +0.55] | -0.75 [-1.41, -0.02] | -35.7% | 10% | 57 | 0.03 |
| ORCL | rsi2+regime | -0.9% | -0.05 | [-0.69, +0.75] | -0.58 [-1.32, +0.21] | -23.7% | 9% | 50 | 0.07 |
| ORCL | trend_50_200 | +13.3% | +0.57 | [-0.01, +1.19] | +0.04 [-0.47, +0.59] | -45.6% | 70% | 5 | 0.63 |
| ORCL | trend_50_200+regime | +13.1% | +0.57 | [-0.02, +1.19] | +0.04 [-0.48, +0.59] | -45.6% | 70% | 5 | 0.62 |
| QQQ | buy_hold | +20.9% | +0.91 | [+0.27, +1.64] | — | -35.1% | 100% | 0 | — |
| QQQ | faber_10m | +14.8% | +0.81 | [+0.21, +1.48] | -0.10 [-0.53, +0.33] | -28.6% | 80% | 5 | 0.83 |
| QQQ | faber_10m+regime | +13.9% | +0.77 | [+0.17, +1.42] | -0.14 [-0.56, +0.28] | -28.6% | 79% | 5 | 0.80 |
| QQQ | rsi2 | -0.1% | +0.02 | [-0.62, +0.67] | -0.89 [-1.71, -0.09] | -15.6% | 9% | 67 | 0.11 |
| QQQ | rsi2+regime | -0.3% | -0.03 | [-0.63, +0.63] | -0.94 [-1.72, -0.15] | -12.5% | 7% | 47 | 0.08 |
| QQQ | trend_50_200 | +17.6% | +0.89 | [+0.27, +1.59] | -0.02 [-0.38, +0.34] | -28.6% | 81% | 3 | 0.88 |
| QQQ | trend_50_200+regime | +16.5% | +0.84 | [+0.24, +1.54] | -0.07 [-0.43, +0.29] | -28.6% | 80% | 3 | 0.85 |
| SPY | buy_hold | +16.3% | +0.88 | [+0.21, +1.62] | — | -33.7% | 100% | 0 | — |
| SPY | faber_10m | +8.3% | +0.69 | [+0.06, +1.36] | -0.19 [-0.77, +0.29] | -25.9% | 80% | 8 | 0.74 |
| SPY | faber_10m+regime | +8.3% | +0.69 | [+0.06, +1.36] | -0.19 [-0.77, +0.29] | -25.9% | 80% | 8 | 0.74 |
| SPY | rsi2 | +3.0% | +0.62 | [+0.00, +1.18] | -0.27 [-1.08, +0.49] | -10.2% | 9% | 71 | 0.67 |
| SPY | rsi2+regime | +2.6% | +0.67 | [+0.07, +1.27] | -0.21 [-1.15, +0.61] | -7.1% | 6% | 49 | 0.72 |
| SPY | trend_50_200 | +9.5% | +0.64 | [+0.01, +1.45] | -0.24 [-0.62, +0.16] | -33.7% | 80% | 3 | 0.69 |
| SPY | trend_50_200+regime | +9.5% | +0.64 | [+0.01, +1.45] | -0.24 [-0.62, +0.16] | -33.7% | 80% | 3 | 0.69 |
| TSLA | buy_hold | +44.9% | +0.90 | [+0.14, +1.61] | — | -73.6% | 100% | 0 | — |
| TSLA | faber_10m | +30.4% | +0.78 | [+0.06, +1.50] | -0.13 [-0.63, +0.36] | -64.9% | 60% | 9 | 0.81 |
| TSLA | faber_10m+regime | +30.4% | +0.78 | [+0.06, +1.50] | -0.13 [-0.63, +0.36] | -64.9% | 60% | 9 | 0.81 |
| TSLA | rsi2 | +4.0% | +0.29 | [-0.45, +0.97] | -0.62 [-1.52, +0.25] | -34.7% | 7% | 47 | 0.31 |
| TSLA | rsi2+regime | +5.4% | +0.39 | [-0.16, +0.92] | -0.51 [-1.40, +0.27] | -22.2% | 5% | 33 | 0.41 |
| TSLA | trend_50_200 | +27.1% | +0.72 | [-0.01, +1.43] | -0.18 [-0.65, +0.32] | -64.1% | 58% | 7 | 0.77 |
| TSLA | trend_50_200+regime | +27.1% | +0.72 | [-0.01, +1.43] | -0.18 [-0.65, +0.32] | -64.1% | 58% | 7 | 0.77 |

## Pooled verdicts (out-of-sample, base cost)

| Variant | beats B&H Sharpe (CI>0) | worse than B&H (CI<0) | mean ΔSharpe | smaller max DD | DSR 'real' | mean exposure |
|---|---|---|---:|---|---|---:|
| faber_10m | none | KO | -0.18 | SPY, QQQ, NVDA, TSLA, ORCL | NVDA | 74% |
| faber_10m+regime | none | KO | -0.19 | SPY, QQQ, NVDA, TSLA, ORCL | NVDA | 73% |
| trend_50_200 | none | KO | -0.13 | QQQ, NVDA, TSLA, ORCL | NVDA | 74% |
| trend_50_200+regime | none | KO | -0.13 | QQQ, NVDA, TSLA, ORCL | NVDA | 74% |
| rsi2 | none | QQQ, ORCL | -0.59 | SPY, QQQ, NVDA, TSLA, ORCL, KO | none | 9% |
| rsi2+regime | none | QQQ | -0.51 | SPY, QQQ, NVDA, TSLA, ORCL, KO | none | 7% |

## Cost stress (out-of-sample Sharpe at 5 / 10 / 20 bps)

| Ticker | Strategy | 5 bps | 10 bps | 20 bps |
|---|---|---:|---:|---:|
| KO | faber_10m | +0.21 | +0.20 | +0.18 |
| KO | faber_10m+regime | +0.22 | +0.21 | +0.19 |
| KO | rsi2 | +0.34 | +0.20 | -0.07 |
| KO | rsi2+regime | +0.38 | +0.25 | -0.01 |
| KO | trend_50_200 | +0.35 | +0.35 | +0.34 |
| KO | trend_50_200+regime | +0.38 | +0.38 | +0.37 |
| NVDA | faber_10m | +1.13 | +1.13 | +1.12 |
| NVDA | faber_10m+regime | +1.14 | +1.14 | +1.14 |
| NVDA | rsi2 | +0.62 | +0.57 | +0.47 |
| NVDA | rsi2+regime | +0.78 | +0.73 | +0.64 |
| NVDA | trend_50_200 | +1.23 | +1.23 | +1.23 |
| NVDA | trend_50_200+regime | +1.23 | +1.23 | +1.23 |
| ORCL | faber_10m | +0.48 | +0.48 | +0.47 |
| ORCL | faber_10m+regime | +0.45 | +0.44 | +0.44 |
| ORCL | rsi2 | -0.22 | -0.29 | -0.43 |
| ORCL | rsi2+regime | -0.05 | -0.12 | -0.25 |
| ORCL | trend_50_200 | +0.57 | +0.57 | +0.57 |
| ORCL | trend_50_200+regime | +0.57 | +0.56 | +0.56 |
| QQQ | faber_10m | +0.81 | +0.81 | +0.80 |
| QQQ | faber_10m+regime | +0.77 | +0.77 | +0.76 |
| QQQ | rsi2 | +0.02 | -0.11 | -0.36 |
| QQQ | rsi2+regime | -0.03 | -0.14 | -0.35 |
| QQQ | trend_50_200 | +0.89 | +0.89 | +0.88 |
| QQQ | trend_50_200+regime | +0.84 | +0.84 | +0.84 |
| SPY | faber_10m | +0.69 | +0.68 | +0.67 |
| SPY | faber_10m+regime | +0.69 | +0.68 | +0.67 |
| SPY | rsi2 | +0.62 | +0.43 | +0.07 |
| SPY | rsi2+regime | +0.67 | +0.51 | +0.20 |
| SPY | trend_50_200 | +0.64 | +0.64 | +0.63 |
| SPY | trend_50_200+regime | +0.64 | +0.64 | +0.63 |
| TSLA | faber_10m | +0.78 | +0.78 | +0.77 |
| TSLA | faber_10m+regime | +0.78 | +0.78 | +0.77 |
| TSLA | rsi2 | +0.29 | +0.26 | +0.20 |
| TSLA | rsi2+regime | +0.39 | +0.36 | +0.32 |
| TSLA | trend_50_200 | +0.72 | +0.72 | +0.72 |
| TSLA | trend_50_200+regime | +0.72 | +0.72 | +0.72 |

Reading: a rule only 'beats' buy-and-hold here if the 95% CI of ΔSharpe is entirely above 0. DSR p is the deflated-Sharpe probability that the rule's OWN Sharpe is above zero after 6 trials — it is not a test against buy-and-hold (a strong stock makes every long-biased rule look 'real'). 'Smaller max DD' requires ≥2 percentage points shallower than buy-and-hold. A smaller max drawdown at lower exposure is a risk benefit, not alpha. In-sample rows are in summary.json for comparison; nothing was tuned on either window.
