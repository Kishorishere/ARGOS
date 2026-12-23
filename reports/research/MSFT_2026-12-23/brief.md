# MSFT research brief, as of 2026-12-23 (20-day horizon)

![chart](chart.png)

## Technical values
| close | RSI 14 | Bollinger lower / middle / upper | %B | 20-day return |
|---:|---:|---|---:|---:|
| 458.76 | 46.1 | 414.17 / 461.27 / 508.37 | 0.47 | -5.3% |

### Technicals analyst
signal: bullish · confidence: 0.567

Rule-based synthesis (no LLM). Daily indicator skew +0.48 (net +2.31 of bull 3.57 / bear 1.26, 10 signals fired), multi-timeframe confluence +0.15, Kronos unavailable → score +0.36 vs ±0.15 → bullish. Confidence 0.57 (no Kronos → cap 0.60).

## Kronos forecast
```
"not available"
```

Fundamentals and news: not run (horizon under 63 days).


## Both sides
### Bull case
position: buy · confidence: 0.567

**Strongest evidence:** MACD histogram flipped positive to 1.157 with regular bullish divergences on both RSI and MACD, signaling momentum exhaustion in the downtrend.

The fundamentals and sentiment analysts were dropped for the short 20-day horizon, leaving the technical analyst to provide the complete signal. The technical assessment yields a bullish signal with a composite net bias of +2.31 (3.57 bull vs 1.26 bear across 10 signals). Specifically, the MACD(12,26,9) histogram just flipped positive to 1.157, accompanied by regular bullish divergences in RSI (price lower low, oscillator higher low) and MACD. Furthermore, cumulative volume is rising with an OBV slope of 4,752,120, and the multi-timeframe confluence adds +0.15. Although the price is below the EMA200 (468.88) at a last close of 458.76 and a shooting star candlestick fired, the short-term momentum shift and bullish divergence setup provide a credible case for a tactical bounce over the 20-day horizon. Confidence is capped at 0.57 due to the absence of the Kronos forecast.

### Bear case
position: sell · confidence: 0.433

**Strongest evidence:** Price remains in a clear multi-month downtrend trading below the EMA200 (468.88) at a last close of 458.76 (-2.16%), accompanied by a bearish shooting star candlestick and a bear-ringer score of 1.00.

The bear case centers on the larger trend structure. MSFT trades below its 200-day EMA (468.88) and 50-day EMA (481.95), operating firmly within a downtrend regime. The ADX at 27.33 confirms active trend strength in this direction. A bearish shooting star candlestick recently fired with a bear-ringer score of 1.00, signaling rejection at higher levels near resistance (461.21). Additionally, CMF(20) is -0.125, showing sustained institutional outflow. Although the technical analyst's rule-based model leans slightly bullish due to momentum oscillators crossing over, the broader technical posture remains encumbered by overhead resistance and structural weakness. Confidence is kept low at 0.43 due to conflicting short-term momentum shifts like the MACD histogram crossover.

## Risk advisor
- Price is below the 200-day EMA (468.88 vs 458.76 close) in an active downtrend regime.
- A bearish shooting star candlestick and bear-ringer score of 1.00 indicate strong overhead resistance.
- CMF(20) is negative at -0.125, showing sustained capital outflow despite rising OBV slope.
- Realized volatility is high at 37.7% annualized, increasing downside gap risk.
- Bull and bear agents conflict on the weight of short-term momentum vs. structural downtrend.

**Suggested maximum position:** 2.0% of portfolio  
**Suggested horizon:** 20 trading days  
**Confidence:** 0.53

While there are bullish MACD histogram flips and RSI divergences suggesting a tactical bounce, the broader downtrend structure, negative CMF, and overhead resistance warrant a small position size of 2% for a 20-day horizon.

## Decision: yours
Argos does not say buy or sell. In our tests, single-stock direction calls were about 50% right overall (40% to 82% depending on stock and period).

## Errors in this run
- kronos_unavailable: health check failed: 404 Client Error: Not Found for url: https://breeze-estimate-tinfoil.ngrok-free.dev/health