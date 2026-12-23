# What the debaters lean on: C7, C7B (zero tokens)

8 debates present without error in every arm, paired on (ticker, date); 16 arguments per arm (bull and bear, final round). Families and patterns as in `reports/signal_census/debate_evidence_audit.md`: the number of arguments, of 8 per side, whose `strongest_evidence` text matches; one text can match several. A card line about a technical condition still matches 'technical indicators'. The last row is not in the audit: the text names a card line by id or quotes a measured rate.

| evidence family | C7 bull | C7 bear | C7B bull | C7B bear |
|---|---:|---:|---:|---:|
| technical indicators | 2 | 0 | 1 | 0 |
| kronos forecast | 0 | 1 | 0 | 3 |
| news / sentiment | 0 | 0 | 0 | 0 |
| fundamentals | 0 | 0 | 0 | 0 |
| valuation (P/E etc.) | 0 | 0 | 0 | 0 |
| ownership / insiders | 0 | 0 | 0 | 0 |
| base rates / history | 0 | 0 | 2 | 1 |
| macro / sector | 0 | 0 | 0 | 0 |
| earnings calendar | 0 | 0 | 0 | 0 |
| cites a card line or a measured rate | 6 | 1 | 5 | 5 |

| judge verdict | C7 | C7B |
|---|---:|---:|
| bull | 4 of 8 | 5 of 8 |
| tie | 4 of 8 | 3 of 8 |

**C7, cited lines** (16 turns; every journalled `support` recomputed and equal):

- turns with no valid cited line: 9 of 16; ids cited that are not in the prompt: 0
- valid ids cited, by kind: D1 2, E 29, K1 6
- mean lean of the cited lines toward the citing side: +1.5 points (7 turns with a scored line; 4 lean their way, 3 do not)
- card lines about this stock: 52, cited 22; two or more standard errors from the base rate: 3 (chance alone: 2.4); median lean 2.3 points on a median 215 cases
- card lines about all stocks: 52, cited 0; two or more standard errors from the base rate: 26 (chance alone: 2.4); median lean 0.4 points on a median 43,365 cases
- standard errors from the base rate of each cited line (positive: more weeks rose than in the base): +2.09, +2.00, +1.38, +0.94, +0.85, +0.70, +0.66, +0.65, +0.57, +0.02, -0.05, -0.08, -0.18, -0.20, -0.57, -0.61, -0.67, -0.68, -0.75, -0.90, -1.25, -1.26
- judge picks naming a line that would count under CARD_LEAN=band (card rebuilt, zero tokens; this judge saw no margins): 1 of 4

**C7B, cited lines** (16 turns; every journalled `support` recomputed and equal):

- turns with no valid cited line: 5 of 16; ids cited that are not in the prompt: 0
- valid ids cited, by kind: D1 2, E 39, K1 11, M1 2
- mean lean of the cited lines toward the citing side: +0.8 points (11 turns with a scored line; 6 lean their way, 5 do not)
- card lines about this stock: 52, cited 17; two or more standard errors from the base rate: 3 (chance alone: 2.4); median lean 2.3 points on a median 215 cases
- card lines about all stocks: 52, cited 0; two or more standard errors from the base rate: 26 (chance alone: 2.4); median lean 0.4 points on a median 43,365 cases
- standard errors from the base rate of each cited line (positive: more weeks rose than in the base): +2.36, +2.09, +2.00, +1.38, +0.85, +0.57, +0.02, -0.08, -0.28, -0.34, -0.56, -0.60, -0.67, -0.68, -0.75, -1.25, -1.26
- judge picks naming a line that would count under CARD_LEAN=band (card rebuilt, zero tokens; this judge saw no margins): 2 of 5

| ticker | date | horizon | big-move probability (M1) | actual move over the horizon % | C7: judge (bull/bear conf.) | C7B: judge (bull/bear conf.) |
|---|---|---|---:|---:|---|---|
| KO | 2024-03-19 | 1w | 0.02 | +0.5 | tie (0.1/0.1) | tie (0.1/0.1) |
| KO | 2024-12-31 | 1w | 0.05 | -0.9 | bull (0.15/0.08) | bull (0.2/0.15) |
| NVDA | 2024-01-16 | 1w | 0.24 | +6.2 | tie (0.18/0.18) | tie (0.1/0.15) |
| NVDA | 2024-06-18 | 1w | 0.40 | -6.8 | bull (0.25/0.15) | bull (0.24/0.2) |
| ORCL | 2024-03-26 | 1w | 0.12 | -0.2 | tie (0.1/0.15) | bull (0.18/0.15) |
| ORCL | 2024-07-23 | 1w | 0.19 | -5.2 | tie (0.1/0.1) | tie (0.1/0.15) |
| TSLA | 2024-04-16 | 1w | 0.52 | -7.9 | bull (0.2/0.1) | bull (0.36/0.2) |
| TSLA | 2024-05-14 | 1w | 0.46 | +5.1 | bull (0.22/0.1) | bull (0.27/0.18) |

Big-move probability: the walk-forward chance of a move beyond the critical band of the horizon (5% at one week, 10% at one month), as journalled in the replay. The actual move is shown so a reader can see the weeks; 8 debates cannot measure accuracy.
