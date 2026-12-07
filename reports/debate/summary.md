# What does the multi-agent debate do? (zero-token study of the journals)

Generated 2026-12-07T08:00:41+00:00 · universe `nasdaq_focus` · tickers NVDA, TSLA, ORCL, KO · n = 212 decisions · dates 2024-01-02 → 2024-12-31 · models: openai/gpt-4o, openai/gpt-4o-mini · argos versions: 55e0a05.

Every rate has a Wilson 95% CI; every mean a bootstrap 95% CI. Produced by `scripts/debate_analysis.py`; no LLM was called.

## Q1 — Do the debaters update between rounds?

| side | n | mean conf r1 → r2 | mean Δ [95% CI] | unchanged | lowered | raised | position flips |
|---|---:|---|---|---|---|---|---|
| bull | 212 | 0.48 → 0.52 | +0.045 [+0.038, +0.053] | 112/212 (53%, CI 46%–59%) | 5/212 (2%, CI 1%–5%) | 95/212 (45%, CI 38%–52%) | 0/212 (0%, CI 0%–2%) |
| bear | 212 | 0.52 → 0.50 | -0.025 [-0.033, -0.017] | 138/212 (65%, CI 58%–71%) | 60/212 (28%, CI 23%–35%) | 14/212 (7%, CI 4%–11%) | 0/212 (0%, CI 0%–2%) |

|bull − bear| gap: round 1 0.240 → round 2 0.207 (change -0.033 [-0.047, -0.021], n = 212).

## Q2 — Under symmetric prompting, is one side more confident?

| ticker | n | bull mean | bear mean | gap (bull − bear) [95% CI] | mean abs gap | bull more confident |
|---|---:|---:|---:|---|---:|---|
| NVDA | 53 | 0.68 | 0.42 | +0.260 [+0.233, +0.291] | 0.260 | 52/53 (98%, CI 90%–100%) |
| POOLED | 212 | 0.52 | 0.50 | +0.021 [-0.009, +0.050] | 0.207 | 110/212 (52%, CI 45%–59%) |
| TSLA | 53 | 0.45 | 0.56 | -0.110 [-0.157, -0.065] | 0.192 | 15/53 (28%, CI 18%–42%) |
| ORCL | 53 | 0.47 | 0.53 | -0.054 [-0.102, -0.006] | 0.176 | 19/53 (36%, CI 24%–49%) |
| KO | 53 | 0.48 | 0.49 | -0.012 [-0.070, +0.042] | 0.199 | 24/53 (45%, CI 33%–59%) |

## Q3 — Is the blind judge biased by order or side?

The A/B order is randomized per decision, so with no position bias P(A wins) ≈ 50 %.

- **P(Argument A wins): 124/212 (58%, CI 52%–65%)**
- P(bull wins): 117/212 (55%, CI 48%–62%)
- Judge picks the debater who reported higher confidence: 178/209 (85%, CI 80%–89%). The judge never sees the debaters' confidence numbers (argos/nodes/judge.py `_fmt_arg` passes only evidence, reasoning and evidence summary), so this is agreement between two readings of the same evidence, not copying.
- **Verbosity: the longer argument (as shown to the judge) wins 137/209 (66%, CI 59%–72%)**, with a median length ratio of only 1.08. Correlational — a longer argument may also carry more evidence; E2 (length-matched re-judging) tests it causally.
- Ties: 0

| order → verdict | n |
|---|---:|
| A=bear → winner A | 63 |
| A=bear → winner B | 56 |
| A=bull → winner A | 61 |
| A=bull → winner B | 32 |

## Q4 — Does the debate know which way the stock goes?

Accuracy = sign agreement with the realized close-to-close return. *Always-up* is scored on the same dates, so the difference column is a paired comparison.

**h = 1 trading days**

| signal | coverage | accuracy | always-up, same dates | difference [95% CI] |
|---|---|---|---|---|
| judge winner | 211/212 (100%, CI 97%–100%) | 100/211 (47%, CI 41%–54%) | 108/211 (51%, CI 44%–58%) | -0.038 [-0.123, +0.047] |
| analyst majority | 167/212 (79%, CI 73%–84%) | 77/167 (46%, CI 39%–54%) | 93/167 (56%, CI 48%–63%) | -0.096 [-0.204, +0.024] |
| confidence-gap sign | 208/212 (98%, CI 95%–99%) | 94/208 (45%, CI 39%–52%) | 108/208 (52%, CI 45%–59%) | -0.067 [-0.159, +0.029] |
| final decision (BUY/SELL only) | 34/212 (16%, CI 12%–22%) | 19/34 (56%, CI 39%–71%) | 20/34 (59%, CI 42%–74%) | -0.029 [-0.088, +0.000] |

Spearman(bull − bear confidence gap, 1d return) = +0.041 [-0.107, +0.178], n = 212.

**h = 5 trading days**

| signal | coverage | accuracy | always-up, same dates | difference [95% CI] |
|---|---|---|---|---|
| judge winner | 212/212 (100%, CI 98%–100%) | 122/212 (58%, CI 51%–64%) | 109/212 (51%, CI 45%–58%) | +0.061 [-0.028, +0.156] |
| analyst majority | 168/212 (79%, CI 73%–84%) | 92/168 (55%, CI 47%–62%) | 91/168 (54%, CI 47%–62%) | +0.006 [-0.113, +0.113] |
| confidence-gap sign | 209/212 (99%, CI 96%–100%) | 115/209 (55%, CI 48%–62%) | 108/209 (52%, CI 45%–58%) | +0.033 [-0.062, +0.120] |
| final decision (BUY/SELL only) | 34/212 (16%, CI 12%–22%) | 26/34 (76%, CI 60%–88%) | 25/34 (74%, CI 57%–85%) | +0.029 [+0.000, +0.088] |

Spearman(bull − bear confidence gap, 5d return) = +0.056 [-0.076, +0.190], n = 212.

**h = 20 trading days**

| signal | coverage | accuracy | always-up, same dates | difference [95% CI] |
|---|---|---|---|---|
| judge winner | 212/212 (100%, CI 98%–100%) | 116/212 (55%, CI 48%–61%) | 123/212 (58%, CI 51%–64%) | -0.033 [-0.123, +0.052] |
| analyst majority | 168/212 (79%, CI 73%–84%) | 89/168 (53%, CI 45%–60%) | 94/168 (56%, CI 48%–63%) | -0.030 [-0.137, +0.077] |
| confidence-gap sign | 209/212 (99%, CI 96%–100%) | 110/209 (53%, CI 46%–59%) | 121/209 (58%, CI 51%–64%) | -0.053 [-0.148, +0.043] |
| final decision (BUY/SELL only) | 34/212 (16%, CI 12%–22%) | 22/34 (65%, CI 48%–79%) | 21/34 (62%, CI 45%–76%) | +0.029 [+0.000, +0.088] |

Spearman(bull − bear confidence gap, 20d return) = +0.084 [-0.058, +0.225], n = 212.

## Q5 — Does the debate add information beyond the analysts?

Judge winner agrees with the analyst majority on 144/168 (86%, CI 80%–90%) of dates where both are directional. On the 24 disagreements, at h = 5: judge right 13/24 (54%, CI 35%–72%), analyst majority right 11/24 (46%, CI 28%–65%).

## Q6 — Is the judge's confidence calibrated? (h = 5)

| confidence bin | n | mean confidence | accuracy |
|---|---:|---:|---|
| [0.65, 0.75) | 72 | 0.70 | 40/72 (56%, CI 44%–66%) |
| [0.75, 0.85) | 140 | 0.80 | 82/140 (59%, CI 50%–66%) |

Brier 0.281 vs 0.244 for a constant base-rate forecast (lower is better); Spearman(confidence, correct) = +0.211; n = 212.

## Q7 — Where does abstention come from?

Final actions: buy 33, hold 178, sell 1 (n = 212). Among the 178 HOLDs:

| veto that fired | share of HOLDs |
|---|---|
| llm | 177/178 (99%, CI 97%–100%) |
| vol_ambiguity | 71/178 (40%, CI 33%–47%) |
| debate_mixed | 41/178 (23%, CI 17%–30%) |

- Sole veto (only one fired): llm 82, vol_ambiguity 1
- HOLDs with no veto at all (portfolio manager's own call): 0/178 (0%, CI 0%–2%)
- HOLDs where the judge had backed the bull: 84/178 (47%, CI 40%–55%)

## Q8 — Are cited numbers present in the prompt the agent saw?

*Lenient*: a number counts as supported if it matches a number in that agent's journalled prompt, allowing rounding and %↔fraction. *Strict*: exact string match. Small integers (0–5) and years are ignored. **Control**: the same text scored against the same agent's prompt from a random decision on a different ticker — if the control also passes, the test has no power.

| agent | records | numbers cited | unsupported (lenient) | control (lenient) | unsupported (strict) | control (strict) |
|---|---:|---:|---|---|---|---|
| bull | 212 | 3002 | 2/3002 (0%, CI 0%–0%) | 1898/3002 (63%, CI 61%–65%) | 32/3002 (1%, CI 1%–2%) | 2249/3002 (75%, CI 73%–76%) |
| bear | 212 | 3206 | 0/3206 (0%, CI 0%–0%) | 2133/3206 (67%, CI 65%–68%) | 35/3206 (1%, CI 1%–2%) | 2443/3206 (76%, CI 75%–78%) |
| judge | 212 | 914 | 0/914 (0%, CI 0%–0%) | 831/914 (91%, CI 89%–93%) | 0/914 (0%, CI 0%–0%) | 877/914 (96%, CI 94%–97%) |
| portfolio_manager | 196 | 710 | 1/710 (0%, CI 0%–1%) | 394/710 (55%, CI 52%–59%) | 26/710 (4%, CI 3%–5%) | 497/710 (70%, CI 67%–73%) |

Examples of unsupported numbers (lenient; for manual audit):

- bull: NVDA 2024-10-15: '0.61' in “NVIDIA's fundamentals are exceptionally strong, with a 101% year-over-year revenue growth and an EPS of $2.70 beating expectations by $0.61.…”
- bull: NVDA 2024-10-15: '0.61' in “The bull case for NVIDIA is supported by its outstanding fundamentals. The company reported a significant revenue growth of 101% year-over-y…”
- portfolio_manager: KO 2024-07-23: '4.02' in “Coca-Cola's Q2 2024 earnings beat expectations with $12 billion in revenue and $0.78 EPS, indicating strong demand and growth. The fundament…”
## Q9 — Does keeping only the most confident calls raise accuracy? (selective prediction, h = 5)

Calls are ranked by the score; *coverage* keeps the top fraction. *Always-up, same selection* scores the naive guess on exactly the kept dates, so a curve that rises only because the kept dates rallied is visible. AURC = area under the risk–coverage curve (lower is better); *random ranking* has flat risk equal to the overall error. AURC − random < 0 with a CI below 0 means the score ranks right calls first.

**judge confidence → judge side** (n = 212; Spearman(score, correct) = +0.211; AURC 0.421 vs random 0.425, difference -0.003 [-0.065, +0.060])

| coverage | n kept | accuracy | always-up, same selection |
|---:|---:|---|---|
| 10% | 21 | 13/21 (62%, CI 41%–79%) | 13/21 (62%, CI 41%–79%) |
| 25% | 53 | 30/53 (57%, CI 43%–69%) | 26/53 (49%, CI 36%–62%) |
| 50% | 106 | 58/106 (55%, CI 45%–64%) | 54/106 (51%, CI 42%–60%) |
| 75% | 159 | 95/159 (60%, CI 52%–67%) | 82/159 (52%, CI 44%–59%) |
| 100% | 212 | 122/212 (58%, CI 51%–64%) | 109/212 (51%, CI 45%–58%) |

**|bull − bear| → side of the more confident debater** (n = 209; Spearman(score, correct) = -0.003; AURC 0.406 vs random 0.450, difference -0.044 [-0.106, +0.021])

| coverage | n kept | accuracy | always-up, same selection |
|---:|---:|---|---|
| 10% | 21 | 15/21 (71%, CI 50%–86%) | 17/21 (81%, CI 60%–92%) |
| 25% | 52 | 32/52 (62%, CI 48%–74%) | 35/52 (67%, CI 54%–78%) |
| 50% | 104 | 57/104 (55%, CI 45%–64%) | 60/104 (58%, CI 48%–67%) |
| 75% | 157 | 86/157 (55%, CI 47%–62%) | 84/157 (54%, CI 46%–61%) |
| 100% | 209 | 115/209 (55%, CI 48%–62%) | 108/209 (52%, CI 45%–58%) |

## Q10 — Does the bull/bear asymmetry depend on the market regime?

Regime = the causal US label from `argos/regime.py` (SPY vs SMA50/200, VIX 1-year percentile, sector breadth), using bars up to each decision date. Gap = final-round bull − bear confidence.

Dates per regime: {'risk-on': 25, 'neutral': 15, 'risk-off': 13}.

| regime | ticker | n | mean gap | 95% CI | bull more confident |
|---|---|---:|---:|---|---|
| neutral | POOLED | 60 | +0.027 | [-0.032, +0.083] | 31/60 (52%, CI 39%–64%) |
| neutral | KO | 15 | +0.037 | [-0.070, +0.133] | 9/15 (60%, CI 36%–80%) |
| neutral | NVDA | 15 | +0.270 | [+0.210, +0.323] | 14/15 (93%, CI 70%–99%) |
| neutral | ORCL | 15 | -0.080 | [-0.160, +0.013] | 4/15 (27%, CI 11%–52%) |
| neutral | TSLA | 15 | -0.120 | [-0.200, -0.033] | 4/15 (27%, CI 11%–52%) |
| risk-off | POOLED | 52 | +0.059 | [+0.000, +0.118] | 31/52 (60%, CI 46%–72%) |
| risk-off | KO | 13 | +0.138 | [+0.038, +0.223] | 10/13 (77%, CI 50%–92%) |
| risk-off | NVDA | 13 | +0.273 | [+0.215, +0.327] | 13/13 (100%, CI 77%–100%) |
| risk-off | ORCL | 13 | -0.085 | [-0.162, +0.000] | 4/13 (31%, CI 13%–58%) |
| risk-off | TSLA | 13 | -0.092 | [-0.185, +0.000] | 4/13 (31%, CI 13%–58%) |
| risk-on | POOLED | 100 | -0.002 | [-0.043, +0.043] | 48/100 (48%, CI 38%–58%) |
| risk-on | KO | 25 | -0.120 | [-0.180, -0.052] | 5/25 (20%, CI 9%–39%) |
| risk-on | NVDA | 25 | +0.248 | [+0.210, +0.284] | 25/25 (100%, CI 87%–100%) |
| risk-on | ORCL | 25 | -0.022 | [-0.096, +0.052] | 11/25 (44%, CI 27%–63%) |
| risk-on | TSLA | 25 | -0.114 | [-0.184, -0.042] | 7/25 (28%, CI 14%–48%) |

## Q11 — How often does each agent commit, and how right is it when it does? (h = 5)

Coverage = share of decisions with a directional call (neutral, tie and HOLD are abstentions, which are valid outputs). Accuracy is on committed calls only, next to always-up on the same dates.

| agent | coverage | accuracy when committed | always-up, same dates |
|---|---|---|---|
| fundamentals | 66/212 (31%, CI 25%–38%) | 41/66 (62%, CI 50%–73%) | 41/66 (62%, CI 50%–73%) |
| sentiment | 54/212 (25%, CI 20%–32%) | 34/54 (63%, CI 50%–75%) | 33/54 (61%, CI 48%–73%) |
| technicals | 173/212 (82%, CI 76%–86%) | 84/173 (49%, CI 41%–56%) | 93/173 (54%, CI 46%–61%) |
| judge | 212/212 (100%, CI 98%–100%) | 122/212 (58%, CI 51%–64%) | 109/212 (51%, CI 45%–58%) |
| final | 34/212 (16%, CI 12%–22%) | 26/34 (76%, CI 60%–88%) | 25/34 (74%, CI 57%–85%) |


## Caveats

- **Memorization.** The journals were produced by models whose training data likely include 2024 prices and news; any directional accuracy here may be recall, not reasoning. A masked-entity or post-cutoff run is needed before Q4 can be read as skill.
- Weekly decisions with a 20-day horizon overlap, so h = 20 observations are autocorrelated and their CIs are too narrow.
- One model family plays every role; results may not transfer to heterogeneous debaters.
- Speaking order is fixed (bull opens, bear always speaks last: bull → bear → bull → bear), so Q1's round-2 drift and any side effect in Q3 are confounded with turn order. Only the judge's A/B order is randomized.
- Q8 is a proxy: a supported number can still be misused, and a derived number (a difference the agent computed) is counted as unsupported.
- n per ticker is 53; per-ticker rows are preliminary. Read pooled rows.
