# Debate arms: C3 vs C7 (paired)

Generated 2026-12-11T10:07:43+00:00 by `scripts/compare_debate_arms.py`. Paired on (ticker, date): n = 8 (arm sizes C3: 8, C7: 8). Debater confidences from **round 1**; judge verdicts as run (rounds seen — C3: [1], C7: [1]). Δ = C7 − C3; bootstrap 95% CIs on paired differences; exact McNemar p on discordant pairs.

**Preliminary: n = 8 < 30.**

## Debaters

| metric | C3 | C7 | Δ | 95% CI |
|---|---:|---:|---:|---|
| mean bull − bear confidence | +0.030 | +0.043 | +0.013 | [-0.095, +0.106] |
| mean |bull − bear| | 0.110 | 0.055 | -0.055 | [-0.137, +0.019] |
| mean bull confidence | 0.315 | 0.163 | -0.152 | [-0.234, -0.095] |
| mean bear confidence | 0.285 | 0.120 | -0.165 | [-0.220, -0.112] |
| mean opener − responder | +0.030 | +0.043 | +0.013 | [-0.095, +0.106] |

| binary (paired) | C3 | C7 | only C3 | only C7 | McNemar p |
|---|---|---|---:|---:|---:|
| bull more confident | 3/5 = 60% [23%, 88%] | 4/5 = 80% [38%, 96%] | 0 | 1 | 1.000 |
| judge picks bull | 0/1 = 0% [0%, 79%] | 1/1 = 100% [21%, 100%] | 0 | 1 | 1.000 |
| judge picks Argument A | 0/1 = 0% [0%, 79%] | 1/1 = 100% [21%, 100%] | 0 | 1 | 1.000 |
| longer argument wins | 0/1 = 0% [0%, 79%] | 1/1 = 100% [21%, 100%] | 0 | 1 | 1.000 |

Judge picks the same side in both arms: 2/8 = 25% [7%, 59%].

## Per ticker: mean bull − bear confidence

| ticker | n | C3 | C7 | Δ | 95% CI |
|---|---:|---:|---:|---:|---|
| NVDA | 2 | +0.170 | +0.050 | -0.120 | [-0.260, +0.020] |
| TSLA | 2 | +0.040 | +0.110 | +0.070 | [+0.050, +0.090] |
| ORCL | 2 | -0.095 | -0.025 | +0.070 | [-0.020, +0.160] |
| KO | 2 | +0.005 | +0.035 | +0.030 | [-0.140, +0.200] |

## Caveats

- Evidence is fixed per decision (journalled 2024 analyst outputs, inside the models' training data); this measures protocol effects on the debate, not forecasting skill.
- One sample per (arm, decision) at temperature 0.3; the re-judge repeat condition is the noise floor for judge flips (reports/rejudge/).
- Bootstrap CIs on n < 30 are optimistic; read them as preliminary.
