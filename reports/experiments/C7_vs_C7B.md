# Debate arms: C7 vs C7B (paired)

Generated 2026-12-11T10:43:39+00:00 by `scripts/compare_debate_arms.py`. Paired on (ticker, date): n = 8 (arm sizes C7: 8, C7B: 8). Debater confidences from **round 1**; judge verdicts as run (rounds seen — C7: [1], C7B: [1]). Δ = C7B − C7; bootstrap 95% CIs on paired differences; exact McNemar p on discordant pairs.

**Preliminary: n = 8 < 30.**

## Debaters

| metric | C7 | C7B | Δ | 95% CI |
|---|---:|---:|---:|---|
| mean bull − bear confidence | +0.043 | +0.034 | -0.009 | [-0.041, +0.027] |
| mean |bull − bear| | 0.055 | 0.059 | +0.004 | [-0.024, +0.032] |
| mean bull confidence | 0.163 | 0.194 | +0.031 | [-0.015, +0.079] |
| mean bear confidence | 0.120 | 0.160 | +0.040 | [+0.010, +0.069] |
| mean opener − responder | +0.043 | -0.034 | -0.076 | [-0.159, +0.001] |

| binary (paired) | C7 | C7B | only C7 | only C7B | McNemar p |
|---|---|---|---:|---:|---:|
| bull more confident | 4/5 = 80% [38%, 96%] | 5/5 = 100% [57%, 100%] | 0 | 1 | 1.000 |
| judge picks bull | 4/4 = 100% [51%, 100%] | 4/4 = 100% [51%, 100%] | 0 | 0 | — |
| judge picks Argument A | 1/4 = 25% [5%, 70%] | 1/4 = 25% [5%, 70%] | 0 | 0 | — |
| longer argument wins | 4/4 = 100% [51%, 100%] | 1/4 = 25% [5%, 70%] | 3 | 0 | 0.250 |

Judge picks the same side in both arms: 7/8 = 88% [53%, 98%].

## Per ticker: mean bull − bear confidence

| ticker | n | C7 | C7B | Δ | 95% CI |
|---|---:|---:|---:|---:|---|
| NVDA | 2 | +0.050 | -0.005 | -0.055 | [-0.060, -0.050] |
| TSLA | 2 | +0.110 | +0.125 | +0.015 | [-0.030, +0.060] |
| ORCL | 2 | -0.025 | -0.010 | +0.015 | [-0.050, +0.080] |
| KO | 2 | +0.035 | +0.025 | -0.010 | [-0.020, +0.000] |

## Caveats

- Evidence is fixed per decision (journalled 2024 analyst outputs, inside the models' training data); this measures protocol effects on the debate, not forecasting skill.
- One sample per (arm, decision) at temperature 0.3; the re-judge repeat condition is the noise floor for judge flips (reports/rejudge/).
- Bootstrap CIs on n < 30 are optimistic; read them as preliminary.
