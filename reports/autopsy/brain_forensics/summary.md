# Brain forensics (zero LLM tokens)

Journals: RKLB 26, SMCI 26, CRWD 13 weekly decisions (2026-06-01 onward, gpt-6-luna, Kronos-base). Preliminary: n < 30 per ticker.

## A. Kronos: is a bigger forecast more often right?

Kronos-base desk forecasts (5 paths). `swing` = forecast 5-day move, `short` = forecast 1-2 day move. Hit = forecast sign matches the realized move.


**5-day forecast vs realized 1w**

| tier (abs forecast) | n | hit rate | mean abs forecast | mean abs realized |
|---|---:|---:|---:|---:|
| tiny <1.2% | 3 | 33% | 1.0% | 14.3% |
| medium 1.2-5% | 27 | 52% | 2.7% | 7.9% |
| large >=5% | 35 | 66% | 11.6% | 9.8% |
| **all** | 65 | 58% | 7.4% | 9.2% |

correlation(forecast, realized) = +0.24; forecast/realized size ratio = 0.8x

**short forecast vs realized 1d**

| tier (abs forecast) | n | hit rate | mean abs forecast | mean abs realized |
|---|---:|---:|---:|---:|
| tiny <1.2% | 26 | 58% | 0.6% | 2.7% |
| medium 1.2-5% | 27 | 48% | 2.8% | 4.7% |
| large >=5% | 12 | 50% | 7.5% | 4.1% |
| **all** | 65 | 52% | 2.8% | 3.8% |

correlation(forecast, realized) = -0.11; forecast/realized size ratio = 0.7x

**10-day forecast vs realized 2w**

| tier (abs forecast) | n | hit rate | mean abs forecast | mean abs realized |
|---|---:|---:|---:|---:|
| tiny <1.2% | 5 | 40% | 0.7% | 6.6% |
| medium 1.2-5% | 16 | 44% | 3.0% | 12.4% |
| large >=5% | 42 | 69% | 13.6% | 12.9% |
| **all** | 63 | 60% | 9.9% | 12.2% |

correlation(forecast, realized) = +0.29; forecast/realized size ratio = 0.8x

Technicals rules: Kronos input saturated at +-1 on **86%** of decisions (n=65); the score caps at a 2% forecast, so a 2% and a 30% forecast weigh the same.

### A2. Kronos-small grid on RKLB (30 paths, context 256, daily as-of dates)

Larger n but overlapping windows (daily dates), so the n overstates independence.


**1w** (n=114, 2024-12-02 to 2025-05-16)

| tier (abs median forecast) | n | hit rate |
|---|---:|---:|
| tiny <1.2% | 8 | 50% |
| medium 1.2-5% | 20 | 75% |
| large >=5% | 86 | 63% |
| paths agree >=70% one way | 87 | 64% |

base rate up = 46%; corr(median forecast, realized) = +0.11

**1m** (n=114, 2024-12-02 to 2025-05-16)

| tier (abs median forecast) | n | hit rate |
|---|---:|---:|
| tiny <1.2% | 5 | 80% |
| medium 1.2-5% | 13 | 31% |
| large >=5% | 96 | 66% |
| paths agree >=70% one way | 93 | 66% |

base rate up = 68%; corr(median forecast, realized) = +0.41

## B. News: does sentiment follow the past move or call the next one?

Sentiment gave a direction on 30 of 65 decisions (the rest neutral).

| sentiment direction matches... | agreement |
|---|---:|
| the PAST 1w move (already happened) | 83% (n=30) |
| the NEXT 1w move (what we trade) | 37% (n=30) |
| the PAST 1d move (already happened) | 67% (n=30) |
| the NEXT 1d move (what we trade) | 50% (n=30) |

Headlines shown to the analyst: 779; price-reaction headlines ("shares jump", "why X stock is down", a % figure): 190 (24%).

Signal mix: bullish 21, neutral 35, bearish 9.

## C. Fundamentals: was a report even released inside the horizon?

| horizon (look-back) | decisions with a 10-Q/10-K filed inside it |
|---|---:|
| 1d (1 day) | 5% (3/65) |
| 1w (7 days) | 12% (8/65) |
| 1m (31 days) | 35% (23/65) |
| 3m (92 days) | 97% (63/65) |

Median days since the last filing: 42.

| ticker | bullish | neutral | bearish |
|---|---:|---:|---:|
| CRWD | 6 | 7 | 0 |
| RKLB | 0 | 26 | 0 |
| SMCI | 1 | 25 | 0 |

Directional fundamentals calls vs next 1m move: 86% (n=7)

## D. Debate and judge: does the bear win because of the evidence?

| analysts' net direction (fund+sent+tech) | n | mean bull conf | mean bear conf | bear > bull |
|---|---:|---:|---:|---:|
| net bullish (>0) | 29 | 0.35 | 0.37 | 45% |
| balanced (0) | 18 | 0.25 | 0.53 | 94% |
| net bearish (<0) | 18 | 0.25 | 0.69 | 89% |

| realized next week | n | mean bull conf | mean bear conf |
|---|---:|---:|---:|
| up | 30 | 0.31 | 0.50 |
| down | 35 | 0.28 | 0.51 |

corr(bull-bear gap, next 1w move) = +0.04 (n=65); judge sides: {'bear': 35, 'tie': 30}

## F. Ensemble probability_up: calibrated or noise?

| horizon | n | hit rate (p>0.5 means up) | Brier | Brier of always 0.5 | mean p_up |
|---|---:|---:|---:|---:|---:|
| 1d | 65 | 62% | 0.298 | 0.250 | 0.42 |
| 1w | 65 | 54% | 0.335 | 0.250 | 0.43 |
| 1m | 59 | 69% | 0.252 | 0.250 | 0.46 |

## G. Kronos as a trading rule (desk metric, 1w bands 2%/5%, soft gray, n=65)

| policy | soft accuracy | buy/hold/sell |
|---|---:|---|
| trade only when abs(Kronos 5-day) >= 1.2% | 54% | 21/3/41 |
| ... >= 3% | 46% | 17/21/27 |
| ... >= 5% | 48% | 14/30/21 |
| ... >= 8% | 45% | 9/45/11 |
| always SELL / BUY / HOLD | 51% / 38% / 31% | |

- Large forecasts (>=5%) get the direction right 66% of the time (23/35, binomial p=0.09 vs 50%, so not significant). As a trading rule they do not beat always-SELL: they hold through big-move weeks, and on these stocks a normal week moves about 9%.
- Kronos itself leans bearish: large-forecast weeks split 21 down / 14 up; CRWD had 0 large-up forecasts against 7 of 13 up weeks.
- When Kronos made a large UP forecast (n=14), the bull's mean confidence was 0.29 against the bear's 0.51. The debate overrides the one bullish input that has some direction.

## Interpretation (preliminary, n=65 over 3 tickers, all dates used for diagnosis)

1. News follows price: sentiment matched the PAST week 83% of the time and the NEXT week 37% (n=30).
2. Fundamentals are mostly out of date for 1d/1w: a filing fell inside the look-back on only 12% of 1w decisions.
3. The debate is asymmetric: with balanced evidence the bear wins 94% (17/18), and the bull never beats the bear even when the evidence leans bullish. The bull and bear prompts have different "lower your confidence" conditions, and the bear speaks last.
4. The ensemble is miscalibrated (1w Brier 0.335 vs 0.250 for a coin) and its mean p_up is 0.43, so a bearish tilt is built in.
5. Kronos has a weak direction hint at 1w-2w only when the forecast is large, none at 1d, and a bearish lean of its own.
