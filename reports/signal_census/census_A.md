# Signal census (zero tokens)

Panel: 183,402 stock-weeks, 244 liquid US stocks (today's S&P 100 plus large Nasdaq and volatile names: survivors), 882 weekly as-of dates 2010-01-15 to 2026-12-07. Source: Yahoo daily bars, earnings history and rating changes. Every feature uses only data available at the as-of close.

## A. What it takes to beat always-HOLD on the desk metric

Soft scoring: HOLD is correct whenever the move stays inside the critical level; a BUY is correct only when the move is at least the HOLD band in its direction. Shares below are of all stock-weeks in the group.

**1w: HOLD band 2%, critical 5%**

| Group | n | always-HOLD right | always-BUY right | always-SELL right | perfect-direction, always trades | precision a trade needs |
|---|---:|---:|---:|---:|---:|---:|
| all 244 stocks | 183,158 | 79% | 31% | 24% | 55% | > 79% |
| calm third (by 60d vol) | 60,780 | 91% | 25% | 18% | 43% | > 91% |
| volatile third (by 60d vol) | 61,343 | 63% | 37% | 32% | 69% | > 63% |
| Part K megacaps (7) | 5,963 | 80% | 33% | 23% | 57% | > 80% |
| desk tickers (11) | 8,325 | 75% | 35% | 25% | 60% | > 75% |
| desk tickers, 2026-06 to 2026-11 | 286 | 63% | 32% | 38% | 70% | > 63% |

**1m: HOLD band 4%, critical 10%**

| Group | n | always-HOLD right | always-BUY right | always-SELL right | perfect-direction, always trades | precision a trade needs |
|---|---:|---:|---:|---:|---:|---:|
| all 244 stocks | 182,426 | 77% | 36% | 23% | 59% | > 77% |
| calm third (by 60d vol) | 60,537 | 90% | 30% | 17% | 48% | > 90% |
| volatile third (by 60d vol) | 61,097 | 61% | 41% | 30% | 71% | > 61% |
| Part K megacaps (7) | 5,942 | 77% | 41% | 20% | 61% | > 77% |
| desk tickers (11) | 8,292 | 72% | 42% | 23% | 65% | > 72% |
| desk tickers, 2026-06 to 2026-11 | 264 | 64% | 31% | 36% | 67% | > 64% |

- *Perfect-direction, always trades* is a forecaster who knows the SIGN of every move and trades all of them. It still scores below always-HOLD, because most moves are too small to count for a trade and small enough to count for HOLD.
- *Precision a trade needs*: on the weeks it trades, the share of moves that reach the band in its direction must exceed the share that stay inside the critical level. The metric therefore rewards knowing the SIZE of the move at least as much as its sign.

