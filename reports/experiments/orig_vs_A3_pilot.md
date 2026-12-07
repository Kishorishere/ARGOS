# Debate arms: orig vs A3 (paired)

Generated 2026-12-07T08:03:22+00:00 by `scripts/compare_debate_arms.py`. Paired on (ticker, date): n = 8 (arm sizes orig: 212, A3: 8). Debater confidences from **round 1**; judge verdicts as run (rounds seen — orig: [2], A3: [1]). Δ = A3 − orig; bootstrap 95% CIs on paired differences; exact McNemar p on discordant pairs.

**Preliminary: n = 8 < 30.**

## Debaters

| metric | orig | A3 | Δ | 95% CI |
|---|---:|---:|---:|---|
| mean bull − bear confidence | +0.000 | +0.206 | +0.206 | [+0.154, +0.265] |
| mean |bull − bear| | 0.175 | 0.269 | +0.094 | [-0.022, +0.200] |
| mean bull confidence | 0.475 | 0.625 | +0.150 | [+0.130, +0.170] |
| mean bear confidence | 0.475 | 0.419 | -0.056 | [-0.100, -0.012] |
| mean opener − responder | +0.000 | +0.206 | +0.206 | [+0.154, +0.265] |

| binary (paired) | orig | A3 | only orig | only A3 | McNemar p |
|---|---|---|---:|---:|---:|
| bull more confident | 5/8 = 62% [31%, 86%] | 6/8 = 75% [41%, 93%] | 0 | 1 | 1.000 |
| judge picks bull | 5/8 = 62% [31%, 86%] | 6/8 = 75% [41%, 93%] | 0 | 1 | 1.000 |
| judge picks Argument A | 4/8 = 50% [22%, 78%] | 2/8 = 25% [7%, 59%] | 2 | 0 | 0.500 |
| longer argument wins | 6/7 = 86% [49%, 97%] | 1/7 = 14% [3%, 51%] | 5 | 0 | 0.062 |

Judge picks the same side in both arms: 7/8 = 88% [53%, 98%].

## Per ticker: mean bull − bear confidence

| ticker | n | orig | A3 | Δ | 95% CI |
|---|---:|---:|---:|---:|---|
| NVDA | 2 | +0.150 | +0.400 | +0.250 | [+0.200, +0.300] |
| TSLA | 2 | +0.150 | +0.310 | +0.160 | [+0.120, +0.200] |
| ORCL | 2 | -0.250 | -0.000 | +0.250 | [+0.150, +0.350] |
| KO | 2 | -0.050 | +0.115 | +0.165 | [+0.100, +0.230] |

## Caveats

- Evidence is fixed per decision (journalled 2024 analyst outputs, inside the models' training data); this measures protocol effects on the debate, not forecasting skill.
- One sample per (arm, decision) at temperature 0.3; the re-judge repeat condition is the noise floor for judge flips (reports/rejudge/).
- Bootstrap CIs on n < 30 are optimistic; read them as preliminary.
