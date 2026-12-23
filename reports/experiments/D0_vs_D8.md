# Debate arms: D0 vs D8 (paired)

Generated 2026-12-11T10:43:39+00:00 by `scripts/compare_debate_arms.py`. Paired on (ticker, date): n = 8 (arm sizes D0: 8, D8: 8). Debater confidences from **round 1**; judge verdicts as run (rounds seen — D0: [1], D8: [1]). Δ = D8 − D0; bootstrap 95% CIs on paired differences; exact McNemar p on discordant pairs.

**Preliminary: n = 8 < 30.**

## Debaters

| metric | D0 | D8 | Δ | 95% CI |
|---|---:|---:|---:|---|
| mean bull − bear confidence | +0.011 | +0.031 | +0.020 | [-0.126, +0.151] |
| mean |bull − bear| | 0.139 | 0.031 | -0.108 | [-0.206, +0.001] |
| mean bull confidence | 0.328 | 0.131 | -0.196 | [-0.325, -0.085] |
| mean bear confidence | 0.316 | 0.100 | -0.216 | [-0.253, -0.180] |
| mean opener − responder | +0.011 | +0.031 | +0.020 | [-0.126, +0.151] |

| binary (paired) | D0 | D8 | only D0 | only D8 | McNemar p |
|---|---|---|---:|---:|---:|
| bull more confident | 0/1 = 0% [0%, 79%] | 1/1 = 100% [21%, 100%] | 0 | 1 | 1.000 |
| judge picks bull | — | — | 0 | 0 | — |
| judge picks Argument A | — | — | 0 | 0 | — |
| longer argument wins | — | — | 0 | 0 | — |

Judge picks the same side in both arms: 5/8 = 62% [31%, 86%].

## Per ticker: mean bull − bear confidence

| ticker | n | D0 | D8 | Δ | 95% CI |
|---|---:|---:|---:|---:|---|
| NVDA | 2 | +0.230 | +0.000 | -0.230 | [-0.350, -0.110] |
| TSLA | 2 | -0.110 | +0.125 | +0.235 | [+0.180, +0.290] |
| ORCL | 2 | -0.015 | +0.000 | +0.015 | [-0.140, +0.170] |
| KO | 2 | -0.060 | +0.000 | +0.060 | [+0.040, +0.080] |

## Caveats

- Evidence is fixed per decision (journalled 2024 analyst outputs, inside the models' training data); this measures protocol effects on the debate, not forecasting skill.
- One sample per (arm, decision) at temperature 0.3; the re-judge repeat condition is the noise floor for judge flips (reports/rejudge/).
- Bootstrap CIs on n < 30 are optimistic; read them as preliminary.
