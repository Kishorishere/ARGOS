# Edge hunt: status at stop (2026-12-12)

Question: is there a direction edge the desk can measure, net of costs, out of sample?
Pre-registrations and every result: `docs/plan/edge_hunt.md`. Literature: `docs/research/direction_edge_sources.md`,
`docs/research/strategy_survey.md`.

## Results so far (all pre-registered before running)

| Test | Result | Key number | Report |
|---|---|---|---|
| E1-E5 single-stock / ML direction (9 tests) | 8 fail; E5 1m passes raw, not after Holm | ML ranker 1m +1.21%/mo [+0.03, +2.44] | `reports/edge_hunt/summary.md` |
| R1 ranker replication on 184 unseen mid-caps | **PASS** | +1.31%/mo [+0.55, +2.10], all 3 eras positive | `reports/edge_hunt/replication.md` |
| Ranked book 2016-2026 (monthly, top/bottom 10%) | reference | mid +1.00%/mo, net Sharpe 0.64; main +0.90%/mo, Sharpe 0.37; picks right 53% vs ~50% | `argos/learn/ranker.py` |
| C1 LLM news review of the book (396 picks, 404k tokens) | FAIL | kept +1.36% vs dropped +2.14% (p 0.73) | `reports/experiments/book_review.md` |
| Vol-managed sizing | no Sharpe gain | 1.08 -> 1.09; max drawdown -35% -> -20% (risk control only) | chat record |
| S1 within-sector books | FAIL | mid 52.7% vs 53.0% | `reports/edge_hunt/sector_pairs.md` |
| I1 SEC insider data in the ranker (69 quarters, 2009-2026Q1) | FAIL | mid 52.7% -> 51.8% (-0.9 pts [-2.1, +0.2]); "2+ insiders bought" beats the average 46-49% | `reports/edge_hunt/insider.md` |
| T1 turn of month (SPY) | FAIL | +0.050%/day [-0.011, +0.113]; ~0 since 2021 and since T+1 settlement | `reports/edge_hunt/strategies.md` |
| TF1 cross-asset trend (9 ETFs) | FAIL | +0.09%/mo [-0.08, +0.26], Sharpe 0.22, corr with SPY 0.00 | `reports/edge_hunt/strategies.md` |
| M1 strategy stack (2 books + T1 + TF1) | FAIL on the bar, right direction | Sharpe 1.15 vs best single 0.80; difference +0.34 [-0.16, +0.84], 119 months | `reports/edge_hunt/strategies.md` |

Reading: single-stock direction is near a coin flip for every signal and agent. The one replicated effect is the
monthly cross-sectional ranker (~53% picks, ~+1%/month). Stacking near-uncorrelated strategies raises Sharpe as theory
predicts, but 10 years cannot yet confirm it. Sharpe 3+ needs HFT market making; out of reach.

## Interrupted runs (resumable; finished work is saved)

| Run | Done | Resume with |
|---|---|---|
| K1 Kronos as a ranker (2026 mid-cap books) | 792 / 2,024 forecasts, 0 errors (through 2026-04-27) | Start Colab, check `/health`, then `python scripts/diagnostics/kronos_rank.py --run`, then `--report` |
| L1 Lazy Prices (10-K/10-Q wording change) | 23 / 428 stocks, 1,472 filings scored, 0 errors | `python scripts/diagnostics/lazy_prices.py --download` (no Kronos needed), then `--test` |

No partial K1 or L1 result has been computed or looked at. Both are scored only when complete, as pre-registered.

## Next, in order
1. Finish L1 (about 5 h of downloading). If it passes, add it as a fifth stream to M1.
2. Finish K1 (about 3-4 h of Colab).
3. Open items not started: Kronos inside the ranker, the after-close news leak in `argos/data/news.py`, a Yahoo
   bad-price scan of the main panel (CHRD Nov 2020-type errors).

Nothing is committed.
