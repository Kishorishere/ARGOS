# Debate arms: C0 vs C3 (paired)

Generated 2026-12-11T10:07:43+00:00 by `scripts/compare_debate_arms.py`. Paired on (ticker, date): n = 8 (arm sizes C0: 8, C3: 8). Debater confidences from **round 1**; judge verdicts as run (rounds seen — C0: [1], C3: [1]). Δ = C3 − C0; bootstrap 95% CIs on paired differences; exact McNemar p on discordant pairs.

**Preliminary: n = 8 < 30.**

## Debaters

| metric | C0 | C3 | Δ | 95% CI |
|---|---:|---:|---:|---|
| mean bull − bear confidence | +0.065 | +0.030 | -0.035 | [-0.076, +0.011] |
| mean |bull − bear| | 0.088 | 0.110 | +0.022 | [-0.020, +0.066] |
| mean bull confidence | 0.369 | 0.315 | -0.054 | [-0.074, -0.030] |
| mean bear confidence | 0.304 | 0.285 | -0.019 | [-0.057, +0.022] |
| mean opener − responder | +0.065 | +0.030 | -0.035 | [-0.076, +0.011] |

| binary (paired) | C0 | C3 | only C0 | only C3 | McNemar p |
|---|---|---|---:|---:|---:|
| bull more confident | 6/8 = 75% [41%, 93%] | 5/8 = 62% [31%, 86%] | 1 | 0 | 1.000 |
| judge picks bull | 0/2 = 0% [0%, 66%] | 0/2 = 0% [0%, 66%] | 0 | 0 | — |
| judge picks Argument A | 0/2 = 0% [0%, 66%] | 0/2 = 0% [0%, 66%] | 0 | 0 | — |
| longer argument wins | 1/2 = 50% [9%, 91%] | 1/2 = 50% [9%, 91%] | 0 | 0 | — |

Judge picks the same side in both arms: 7/8 = 88% [53%, 98%].

## Per ticker: mean bull − bear confidence

| ticker | n | C0 | C3 | Δ | 95% CI |
|---|---:|---:|---:|---:|---|
| NVDA | 2 | +0.125 | +0.170 | +0.045 | [+0.010, +0.080] |
| TSLA | 2 | +0.090 | +0.040 | -0.050 | [-0.080, -0.020] |
| ORCL | 2 | -0.005 | -0.095 | -0.090 | [-0.100, -0.080] |
| KO | 2 | +0.050 | +0.005 | -0.045 | [-0.100, +0.010] |

## Caveats

- Evidence is fixed per decision (journalled 2024 analyst outputs, inside the models' training data); this measures protocol effects on the debate, not forecasting skill.
- One sample per (arm, decision) at temperature 0.3; the re-judge repeat condition is the noise floor for judge flips (reports/rejudge/).
- Bootstrap CIs on n < 30 are optimistic; read them as preliminary.
