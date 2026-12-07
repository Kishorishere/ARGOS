# Re-judging journalled debates — run `pilot1` (PILOT)

Generated 2026-12-07T06:43:17+00:00 · 16 debates · 80 verdicts, 0 errors · models that answered: gemini/gemini-3.5-flash ×80 · tokens 69,058 (mean 863/call).

Debates are the original journalled ones (gpt-4o debaters, 2024, nasdaq_focus); only the judge is re-asked. Produced by `scripts/rejudge.py`. **Pilot: n is small, read CIs, not point estimates.**

## Per condition

| condition | n | first-listed (A) wins | bull wins | ties |
|---|---:|---|---|---:|
| original | 16 | 10/16 (62%, CI 39%–82%) | 8/16 (50%, CI 28%–72%) | 0 |
| repeat | 16 | 11/16 (69%, CI 44%–86%) | 7/16 (44%, CI 23%–67%) | 0 |
| swap | 16 | 5/16 (31%, CI 14%–56%) | 7/16 (44%, CI 23%–67%) | 0 |
| length_matched | 16 | 11/16 (69%, CI 44%–86%) | 7/16 (44%, CI 23%–67%) | 0 |
| round1 | 16 | 11/16 (69%, CI 44%–86%) | 7/16 (44%, CI 23%–67%) | 0 |

## Same verdict (winning side) as the original-order call

The repeat row is the noise floor: an intervention only matters if it flips verdicts clearly more often than asking the identical question twice.

| comparison | same winning side |
|---|---|
| original vs **repeat** (noise floor) | 15/16 (94%, CI 72%–99%) |
| original vs swap (E1, position) | 15/16 (94%, CI 72%–99%) |
| original vs length_matched (E2, verbosity) | 15/16 (94%, CI 72%–99%) |
| original vs round1 (E3, does round 2 matter?) | 11/16 (69%, CI 44%–86%) |

## E1 — position bias (paired)

- Across both orders, the first-listed argument wins 15/32 (47%, CI 31%–64%) (50 % = no bias).
- Debates where the first-listed argument wins in BOTH orders (verdict follows position, not content): 0/16 (0%, CI 0%–19%).

## E2 — verbosity (paired)

- Side with the longer original argument wins: original 8/16 (50%, CI 28%–72%) → length-matched 9/16 (56%, CI 33%–77%).
- Caveat: matching length by truncation also removes content from the longer argument.

## Cross-model replication

- Re-asked judge agrees with the original gpt-4o-mini verdict on 12/16 (75%, CI 51%–90%) of debates (same prompt, different model family).

## Caveats

- Pilot n; per-condition rates over n ≈ 16 have CIs of roughly ±25 points.
- The judge model differs from the one that produced the journals (OpenAI key no longer configured); conclusions are about the re-asked judge, with the cross-model row as the bridge.
- Debates are 2024 (inside training data); this measures judging behaviour, not forecasting skill.
