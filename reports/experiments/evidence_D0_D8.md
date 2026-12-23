# What the debaters lean on: D0, D8 (zero tokens)

8 debates present without error in every arm, paired on (ticker, date); 16 arguments per arm (bull and bear, final round). Families and patterns as in `reports/signal_census/debate_evidence_audit.md`: the number of arguments, of 8 per side, whose `strongest_evidence` text matches; one text can match several. A card line about a technical condition still matches 'technical indicators'. The last row is not in the audit: the text names a card line by id or quotes a measured rate.

| evidence family | D0 bull | D0 bear | D8 bull | D8 bear |
|---|---:|---:|---:|---:|
| technical indicators | 8 | 7 | 0 | 0 |
| kronos forecast | 2 | 6 | 1 | 0 |
| news / sentiment | 0 | 0 | 0 | 0 |
| fundamentals | 2 | 0 | 1 | 0 |
| valuation (P/E etc.) | 0 | 0 | 0 | 0 |
| ownership / insiders | 0 | 0 | 0 | 0 |
| base rates / history | 0 | 0 | 0 | 0 |
| macro / sector | 0 | 0 | 0 | 0 |
| earnings calendar | 0 | 0 | 0 | 0 |
| cites a card line or a measured rate | 0 | 0 | 2 | 0 |

| judge verdict | D0 | D8 |
|---|---:|---:|
| bull | 0 of 8 | 1 of 8 |
| bear | 2 of 8 | 0 of 8 |
| tie | 6 of 8 | 7 of 8 |

**D8, cited lines** (16 turns; every journalled `support` recomputed and equal):

- turns with no valid cited line: 15 of 16; ids cited that are not in the prompt: 0
- valid ids cited, by kind: E 5, K1 1
- mean lean of the cited lines toward the citing side: +4.9 points (1 turns with a scored line; 1 lean their way, 0 do not)
- cited condition lines by verdict: counts 1, within noise 4
- turns with a line that counts for their own side: 1 of 16
- condition lines on the cards: this stock: counts 1, within noise 46; all stocks: within noise 47
- judge picked a side in 1 of 8 debates; resting on a line that counts for that side: 1

| ticker | date | horizon | big-move probability (M1) | actual move over the horizon % | D0: judge (bull/bear conf.) | D8: judge (bull/bear conf.) |
|---|---|---|---:|---:|---|---|
| KO | 2024-02-06 | 1w | 0.02 | -1.0 | tie (0.24/0.32) | tie (0.1/0.1) |
| KO | 2024-04-09 | 1w | 0.02 | -2.8 | bear (0.24/0.28) | tie (0.1/0.1) |
| NVDA | 2024-05-14 | 1w | 0.40 | +4.4 | tie (0.63/0.28) | tie (0.1/0.1) |
| NVDA | 2024-11-12 | 1w | 0.21 | -0.9 | tie (0.43/0.32) | tie (0.1/0.1) |
| ORCL | 2024-09-03 | 1w | 0.12 | +11.7 | tie (0.37/0.23) | tie (0.1/0.1) |
| ORCL | 2024-10-01 | 1w | 0.16 | +4.3 | tie (0.25/0.42) | tie (0.1/0.1) |
| TSLA | 2024-01-09 | 1w | 0.37 | -8.3 | bear (0.16/0.34) | tie (0.1/0.1) |
| TSLA | 2024-11-05 | 1w | 0.48 | +30.6 | tie (0.3/0.34) | bull (0.35/0.1) |

Big-move probability: the walk-forward chance of a move beyond the critical band of the horizon (5% at one week, 10% at one month), as journalled in the replay. The actual move is shown so a reader can see the weeks; 8 debates cannot measure accuracy.
