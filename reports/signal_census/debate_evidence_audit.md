# Debate evidence audit (zero tokens)

Journals: legacy arm L n=104 (SMCI, RKLB, CRWD, AMZN), Brain v2 n=39 (CRWD, AMZN). gpt-6-luna, weekly, 2026-06-01 to 2026-11-23.

## 1. Which evidence each side names as its STRONGEST evidence

Share of debates whose `strongest_evidence` text mentions the family (regex match; a text can hit several).

| Evidence family | L bull | L bear | B2 bull | B2 bear | In the prompt today? |
|---|---:|---:|---:|---:|---|
| technical indicators | 50% | 85% | 79% | 87% | yes (about 45% of the evidence block) |
| kronos forecast | 26% | 64% | 33% | 36% | yes |
| news / sentiment | 12% | 5% | 0% | 0% | yes (headlines + analyst take) |
| fundamentals | 55% | 6% | 5% | 0% | yes in L; gated off in B2 at 1w |
| valuation (P/E etc.) | 14% | 0% | 0% | 0% | no |
| ownership / insiders | 0% | 0% | 0% | 0% | no |
| base rates / history | 0% | 0% | 0% | 0% | no |
| macro / sector | 2% | 1% | 3% | 5% | no (only a vol-regime word) |
| earnings calendar | 0% | 0% | 0% | 0% | no |

## 2. Does the debate add anything to the technical analyst's sign?

- **L**: technical analyst sign mix {-1: 36, 1: 35, 0: 33}. When it was directional (n=71), the judge sided with that sign 34% of the time and the bull-bear confidence gap had that sign 73%.
- **B2**: technical analyst sign mix {1: 17, 0: 11, -1: 11}. When it was directional (n=28), the judge sided with that sign 29% of the time and the bull-bear confidence gap had that sign 71%.

## 3. Freshness multipliers applied to fired technical signals

- **L**: 724 fired signals; multipliers x0.15: 158 (22%), x0.25: 566 (78%). Signals at full weight (>=1.0): 0.
- **B2**: 246 fired signals; multipliers x0.15: 59 (24%), x0.25: 187 (76%). Signals at full weight (>=1.0): 0.

## 4. Rank correlation of journalled inputs with the realised move (Spearman, all journals pooled per arm)

| Input | arm | n | rho vs next 1w | p | rho vs next 1m | p | rho vs PAST 1w | p |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| tech_ind | L | 104 | -0.14 | 0.15 | -0.04 | 0.72 | +0.24 | 0.01 |
| tech_mtf | L | 104 | -0.11 | 0.25 | -0.11 | 0.28 | +0.29 | 0.00 |
| tech_score | L | 104 | -0.06 | 0.57 | +0.03 | 0.80 | +0.16 | 0.10 |
| kronos_pct | L | 104 | +0.26 | 0.01 | +0.33 | 0.00 | -0.27 | 0.01 |
| sent_sig | L | 104 | -0.23 | 0.02 | -0.18 | 0.08 | +0.46 | 0.00 |
| fund_sig | L | 104 | +0.07 | 0.51 | +0.19 | 0.07 | +0.04 | 0.69 |
| gap | L | 104 | +0.03 | 0.76 | +0.07 | 0.48 | +0.28 | 0.00 |
| judge_side | L | 104 | +0.05 | 0.63 | -0.07 | 0.53 | +0.34 | 0.00 |
| tech_ind | B2 | 39 | +0.01 | 0.98 | +0.03 | 0.88 | +0.45 | 0.00 |
| tech_mtf | B2 | 39 | -0.07 | 0.65 | +0.03 | 0.85 | +0.42 | 0.01 |
| tech_score | B2 | 39 | +0.05 | 0.75 | +0.09 | 0.59 | +0.31 | 0.06 |
| kronos_pct | B2 | 39 | +0.19 | 0.25 | +0.16 | 0.35 | -0.49 | 0.00 |
| sent_sig | B2 | 38 | - | - | - | - | - | - |
| fund_sig | B2 | 39 | -0.07 | 0.66 | -0.24 | 0.17 | +0.27 | 0.09 |
| gap | B2 | 39 | +0.00 | 0.98 | +0.10 | 0.58 | +0.20 | 0.21 |
| judge_side | B2 | 39 | +0.07 | 0.65 | +0.29 | 0.10 | +0.32 | 0.05 |
