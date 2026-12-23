# Part N: the LLM reads the week's news on top of the move-size forecast

Pre-registered in BRAIN_V3_INVESTIGATION.md section 6b. One-week horizon; outcomes from the decision close to five sessions later. Brier: mean squared error of the three probabilities (rise of 2% or more, fall of 2% or more, move of 5% or more), lower is better. Soft accuracy: BUY right at +2% or more, SELL at -2% or less, HOLD inside +/-5%. Intervals: 95%, whole dates resampled.

## Run health

| arm | rows ok | errors | tokens | per row | answering models | changed the numbers | changed the decision |
|---|---:|---:|---:|---:|---|---:|---:|
| N1 | 81 | 0 | 97,810 | 1,207 | {'openai/gpt-6-luna': 81} | 5 | 0 |
| N0 | 81 | 0 | 61,998 | 765 | {'openai/gpt-6-luna': 81} | 0 | 0 |
| R | 81 | 0 | 26,390 | 325 | {'openai/gpt-6-luna': 81} |  |  |

## Forecast and decisions against the model, same rows

| arm | rows | dates | Brier, model | Brier, arm | arm minus model [95% CI] | always-HOLD | rule on the model's numbers | rule on the arm's numbers | arm minus rule, points [95% CI] |
|---|---:|---:|---:|---:|---|---:|---:|---:|---|
| N1 | 81 | 27 | 0.1937 | 0.1939 | +0.0001 [-0.0003, +0.0005] | 82.7% | 82.7% | 82.7% | +0.0 [+0.0, +0.0] |
| N0 | 81 | 27 | 0.1937 | 0.1937 | -0.0001 [-0.0004, +0.0002] | 82.7% | 82.7% | 82.7% | +0.0 [+0.0, +0.0] |

**What the headlines add (N1 minus N0, 81 rows):** Brier +0.0002 [+0.0000, +0.0005]; soft accuracy +0.0 [+0.0, +0.0] points.

**Recall probe (R, 81 rows):** claims to remember the week in 0; gives a direction in 0, right 0 of 0 (always-up on the same rows: 0 of 0).

**Recall probe, positive controls (23 famous weeks of 2024-2025, each control ticker's biggest move of the year):** claims to remember 14; gives a direction in 14, right 13.

## Every row where N1 changed the numbers

| ticker | date | event named | cited | model rise/fall/5% | N1 rise/fall/5% | decision model to N1 | move % |
|---|---|---|---|---|---|---|---:|
| CMCSA | 2026-06-29 | Announced plan to separate NBCUniversal and Sky into a standalone public company; the announcement has already driven a  | H17 H22 H29 H63 | 0.39/0.35/0.34 | 0.39/0.35/0.34 | hold to hold | -2.0 |
| CMCSA | 2026-07-06 | Sky's agreement to acquire ITV's media and entertainment business for up to $2.1 billion, announced today | H1 H5 H8 H9 | 0.42/0.29/0.25 | 0.46/0.34/0.30 | hold to hold | +2.5 |
| CMCSA | 2026-11-09 | News published today that Comcast plans to cut more than 1,000 jobs in its connectivity and platforms divisions as it se | H1 | 0.35/0.27/0.18 | 0.35/0.31/0.21 | hold to hold | +4.4 |
| XEL | 2026-11-02 | Xcel's announced $2 billion convertible notes offering and new $6 billion at-the-market equity program | H2 H3 H5 | 0.24/0.19/0.10 | 0.24/0.19/0.10 | hold to hold | +1.1 |
| XEL | 2026-11-09 | Xcel's proposed $2 billion convertible notes offering and its 780 MW AI data-center development plan, including reported | H1 H5 H9 H10 | 0.31/0.19/0.10 | 0.31/0.19/0.10 | hold to hold | +1.3 |
