# Part J: Brain v2 on new dates (pre-registered 2026-12-11)

n = 39 paired decisions (CRWD 13, AMZN 26); missing pairs: L 39, F3h 39, B2 39. Preliminary (n < 40). 1w bands 2.0%/5.0%, soft gray.


## all (n=39; zones {'FLAT': 11, 'DOWN': 9, 'UP': 7, 'GRAY-': 6, 'GRAY+': 6})

| policy | soft acc | 95% CI | UP capture | DOWN capture | wrong-way | buy/hold/sell |
|---|---:|---|---:|---:|---:|---|
| L (legacy) | 59% | [44%, 74%] | 0% | 0% | 0 | 1/38/0 |
| F3h (decision layer only) | 51% | [33%, 67%] | 0% | 11% | 5 | 2/29/8 |
| B2 (brain v2 + F3h) | 49% | [33%, 64%] | 14% | 33% | 5 | 4/20/15 |
| always BUY / SELL / HOLD | 33% / 38% / 59% | | | | | |

Primary B2 vs F3h: {'b_better': 4, 'a_better': 5, 'p_exact': 1.0}. Secondary B2 vs L: {'b_better': 4, 'a_better': 8, 'p_exact': 0.3877}.

**Pre-registered success: NO** (B2 49% vs F3h 51%, best baseline 59%).

## CRWD (n=13; zones {'DOWN': 5, 'UP': 5, 'GRAY-': 2, 'GRAY+': 1})

| policy | soft acc | 95% CI | UP capture | DOWN capture | wrong-way | buy/hold/sell |
|---|---:|---|---:|---:|---:|---|
| L (legacy) | 23% | [0%, 46%] | 0% | 0% | 0 | 0/13/0 |
| F3h (decision layer only) | 31% | [8%, 54%] | 0% | 20% | 2 | 0/9/4 |
| B2 (brain v2 + F3h) | 38% | [15%, 62%] | 0% | 60% | 2 | 0/6/7 |
| always BUY / SELL / HOLD | 46% / 54% / 23% | | | | | |

Primary B2 vs F3h: {'b_better': 2, 'a_better': 1, 'p_exact': 1.0}. Secondary B2 vs L: {'b_better': 3, 'a_better': 1, 'p_exact': 0.625}.

## AMZN (n=26; zones {'FLAT': 11, 'GRAY+': 5, 'DOWN': 4, 'GRAY-': 4, 'UP': 2})

| policy | soft acc | 95% CI | UP capture | DOWN capture | wrong-way | buy/hold/sell |
|---|---:|---|---:|---:|---:|---|
| L (legacy) | 77% | [62%, 92%] | 0% | 0% | 0 | 1/25/0 |
| F3h (decision layer only) | 62% | [42%, 77%] | 0% | 0% | 3 | 2/20/4 |
| B2 (brain v2 + F3h) | 54% | [35%, 69%] | 50% | 0% | 3 | 4/14/8 |
| always BUY / SELL / HOLD | 27% / 31% / 77% | | | | | |

Primary B2 vs F3h: {'b_better': 2, 'a_better': 4, 'p_exact': 0.6875}. Secondary B2 vs L: {'b_better': 1, 'a_better': 7, 'p_exact': 0.0703}.

## Brain diagnostics, L vs B2 (same dates)

| | L | B2 |
|---|---:|---:|
| mean bull / bear confidence | 0.42 / 0.34 | 0.34 / 0.35 |
| bear more confident than bull | 36% | 56% |
| corr(bull-bear gap, next 1w move) | -0.11 | +0.08 |
| judge bull / bear / tie | 6/7/26 | 4/8/27 |
| sentiment matches PAST week | 67% (n=21) | n=0 |
| sentiment matches NEXT week | 38% (n=21) | n=0 |
| mean tokens / decision | 15,549 | 14,425 |

Kronos forecast identical in L and B2 on 100% of dates (seeded endpoint check).

## Exploratory, not pre-registered: the Kronos tier alone, no LLM (same 39 dates)

| | n | direction right |
|---|---:|---:|
| tier ignore | 8 | 62% |
| tier hint | 17 | 53% |
| tier strong | 14 | 64% (dev set: about 64%) |

| rule-only policy | soft acc | buy/hold/sell |
|---|---:|---|
| trade only on STRONG tier, else hold | 64% | 4/25/10 |
| trade on hint or strong | 56% | 11/8/20 |

- "Strong only" beats L (59%, which equals always-HOLD) and B2 (49%). It was chosen after seeing the dev set but before these dates, and it was not the pre-registered primary. Treat it as a hypothesis for the next test, not a result.
- The LLM layers on top of the same Kronos tier traded more (19 trades) and scored lower.
