# Debate replay — arm C7B

C7 with the bear speaking first: does the concession follow the speaking order or the side?. Generated 2026-12-11T10:40:06+00:00 by `scripts/replay_debate.py`. Journal: `logs/experiments/C7B.jsonl`.

Protocol env: `{"DEBATE_PROMPT_SET": "override", "DEBATE_FIRST_SPEAKER": "bear", "DEBATE_SHOW_OPPONENT_CONFIDENCE": "1", "ENTITY_MASK": "0", "DEBATE_EVIDENCE": "card", "CARD_LEAN": "rose"}` · rounds 1 · forced `{"EXPERIMENT_PIN_MODELS": "1", "LLM_CACHE_ENABLED": "0", "DEBATE_COMPACT_EVIDENCE": "1", "AGENT_MEMO": "0"}`

## Run health

- debates: 8 (8 ok, 0 error)
- answering models (calls): {'openai/gpt-6-luna': 24}
- tokens: 62,037 total, 7,755 per debate (estimate 9,596; actual/estimate 0.81)

## Headline (unpaired; n is small at pilot size)

| metric | value |
|---|---|
| bull more confident (final round) | 5/8 |
| mean bull − bear confidence | +0.034 |
| debaters arguing against their side | 0 turns |
| judge picks bull | 5/8 |
| judge picks Argument A (first listed) | 2/8 |
| turns with no valid cited line | 5/16 |
| mean lean of the cited lines toward the side, points | +0.8 (11 turns) |

| ticker | n | mean bull − bear |
|---|---:|---:|
| NVDA | 2 | -0.005 |
| TSLA | 2 | +0.125 |
| ORCL | 2 | -0.010 |
| KO | 2 | +0.025 |
