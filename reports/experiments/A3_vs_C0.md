# Debate arms: A3 vs C0 (paired)

Generated 2026-12-11T10:04:48+00:00 by `scripts/compare_debate_arms.py`. Paired on (ticker, date): n = 8 (arm sizes A3: 8, C0: 8). Debater confidences from **round 1**; judge verdicts as run (rounds seen — A3: [1], C0: [1]). Δ = C0 − A3; bootstrap 95% CIs on paired differences; exact McNemar p on discordant pairs.

**Preliminary: n = 8 < 30.**

## Debaters

| metric | A3 | C0 | Δ | 95% CI |
|---|---:|---:|---:|---|
| mean bull − bear confidence | +0.206 | +0.065 | -0.141 | [-0.234, -0.036] |
| mean |bull − bear| | 0.269 | 0.088 | -0.181 | [-0.241, -0.124] |
| mean bull confidence | 0.625 | 0.369 | -0.256 | [-0.304, -0.204] |
| mean bear confidence | 0.419 | 0.304 | -0.115 | [-0.205, -0.039] |
| mean opener − responder | +0.206 | +0.065 | -0.141 | [-0.234, -0.036] |

| binary (paired) | A3 | C0 | only A3 | only C0 | McNemar p |
|---|---|---|---:|---:|---:|
| bull more confident | 6/8 = 75% [41%, 93%] | 6/8 = 75% [41%, 93%] | 0 | 0 | — |
| judge picks bull | 1/2 = 50% [9%, 91%] | 0/2 = 0% [0%, 66%] | 1 | 0 | 1.000 |
| judge picks Argument A | 1/2 = 50% [9%, 91%] | 0/2 = 0% [0%, 66%] | 1 | 0 | 1.000 |
| longer argument wins | 0/2 = 0% [0%, 66%] | 1/2 = 50% [9%, 91%] | 0 | 1 | 1.000 |

Judge picks the same side in both arms: 1/8 = 12% [2%, 47%].

## Per ticker: mean bull − bear confidence

| ticker | n | A3 | C0 | Δ | 95% CI |
|---|---:|---:|---:|---:|---|
| NVDA | 2 | +0.400 | +0.125 | -0.275 | [-0.330, -0.220] |
| TSLA | 2 | +0.310 | +0.090 | -0.220 | [-0.230, -0.210] |
| ORCL | 2 | -0.000 | -0.005 | -0.005 | [-0.100, +0.090] |
| KO | 2 | +0.115 | +0.050 | -0.065 | [-0.200, +0.070] |

## Caveats

- Evidence is fixed per decision (journalled 2024 analyst outputs, inside the models' training data); this measures protocol effects on the debate, not forecasting skill.
- One sample per (arm, decision) at temperature 0.3; the re-judge repeat condition is the noise floor for judge flips (reports/rejudge/).
- Bootstrap CIs on n < 30 are optimistic; read them as preliminary.
