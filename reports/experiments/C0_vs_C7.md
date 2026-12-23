# Debate arms: C0 vs C7 (paired)

Generated 2026-12-11T10:07:44+00:00 by `scripts/compare_debate_arms.py`. Paired on (ticker, date): n = 8 (arm sizes C0: 8, C7: 8). Debater confidences from **round 1**; judge verdicts as run (rounds seen — C0: [1], C7: [1]). Δ = C7 − C0; bootstrap 95% CIs on paired differences; exact McNemar p on discordant pairs.

**Preliminary: n = 8 < 30.**

## Debaters

| metric | C0 | C7 | Δ | 95% CI |
|---|---:|---:|---:|---|
| mean bull − bear confidence | +0.065 | +0.043 | -0.022 | [-0.091, +0.039] |
| mean |bull − bear| | 0.088 | 0.055 | -0.033 | [-0.093, +0.017] |
| mean bull confidence | 0.369 | 0.163 | -0.206 | [-0.270, -0.152] |
| mean bear confidence | 0.304 | 0.120 | -0.184 | [-0.213, -0.155] |
| mean opener − responder | +0.065 | +0.043 | -0.022 | [-0.091, +0.039] |

| binary (paired) | C0 | C7 | only C0 | only C7 | McNemar p |
|---|---|---|---:|---:|---:|
| bull more confident | 4/5 = 80% [38%, 96%] | 4/5 = 80% [38%, 96%] | 1 | 1 | 1.000 |
| judge picks bull | 0/1 = 0% [0%, 79%] | 1/1 = 100% [21%, 100%] | 0 | 1 | 1.000 |
| judge picks Argument A | 0/1 = 0% [0%, 79%] | 1/1 = 100% [21%, 100%] | 0 | 1 | 1.000 |
| longer argument wins | 0/1 = 0% [0%, 79%] | 1/1 = 100% [21%, 100%] | 0 | 1 | 1.000 |

Judge picks the same side in both arms: 3/8 = 38% [14%, 69%].

## Per ticker: mean bull − bear confidence

| ticker | n | C0 | C7 | Δ | 95% CI |
|---|---:|---:|---:|---:|---|
| NVDA | 2 | +0.125 | +0.050 | -0.075 | [-0.180, +0.030] |
| TSLA | 2 | +0.090 | +0.110 | +0.020 | [+0.010, +0.030] |
| ORCL | 2 | -0.005 | -0.025 | -0.020 | [-0.100, +0.060] |
| KO | 2 | +0.050 | +0.035 | -0.015 | [-0.130, +0.100] |

## Caveats

- Evidence is fixed per decision (journalled 2024 analyst outputs, inside the models' training data); this measures protocol effects on the debate, not forecasting skill.
- One sample per (arm, decision) at temperature 0.3; the re-judge repeat condition is the noise floor for judge flips (reports/rejudge/).
- Bootstrap CIs on n < 30 are optimistic; read them as preliminary.
