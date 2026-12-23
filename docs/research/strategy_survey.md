# Strategy families: documented performance, decay, and feasibility for a weekly/monthly US-equity desk

Date: 2026-12-12. Literature and public data only. No backtest from this repo was run for this note. It extends `docs/research/2026-12-11_signal_literature.md` and `docs/research/direction_edge_sources.md`.

**How to read.** Every number comes from the primary source linked in its line, with the table, section or page where it appears. **WP** means a working-paper or preprint version, not the typeset article. **†** means the number was verified in one of the two earlier notes and not re-opened today. **Mine** means my arithmetic on a primary dataset (Kenneth French data library files built from the 202610 CRSP update; AQR's TSMOM factor file, data to May 2026), not a claim made in a paper. **Not fetched** means the source could not be read, so no number is given. Sharpe ratios (SR) are annualized and **before costs** unless marked "net".

**Feasibility tiers.** **A** = testable now on our data (Yahoo OHLCV for about 430 US large and mid caps 2009-2026 plus SPY/QQQ/VIX, Yahoo earnings dates and rating changes, SEC EDGAR including Form 4 and XBRL, Finnhub headlines) at zero cost. **B** = needs data that is free or cheap; the source is named. **C** = not feasible at our cadence, data or scale.

---

## 0. Summary

| Family | Mechanism | Best documented number | Since publication, or recent | Tier |
|---|---|---|---|---|
| Market making / HFT | Liquidity provision plus speed | Median HFT firm SR 4.3, E-mini, Aug 2010-Aug 2012 ([Baron et al. 2014][bbk14] Sec. IV) | Profits are ranked by relative latency ([Baron et al. 2017][bbhk] abstract) | C |
| RSI, MACD, technical rules | Behavioural (trend, overreaction) | Buy signals beat sell signals on the DJIA 1897-1986 ([BLL][bll]) | Best rule as of 1986 earns 2.8%, p = 0.322, in 1987-1996 ([STW][stw] Sec. V) | A |
| Alternative data | Slow diffusion of information that is costly to process | 10-K/10-Q "non-changers minus changers" 34-58 bp/month value-weighted, 1995-2014 ([Lazy Prices][lazy]) | LLM news signal: value-weighted SR 0.559, negative at 5 bp cost ([LLT][llt])† | A (EDGAR text), B |
| Basis trade | Financing and balance-sheet arbitrage | Repo haircuts of about 2% allow about 50-to-1 leverage ([OFR brief][ofr]) | Stressed in March 2020 ([OFR brief][ofr]) | C |
| Value | Risk premium or behavioural | HML SR 0.51, Jul 1963-Dec 1991 (Mine, [French][ff]) | HML SR -0.10, 2007-Oct 2026 (Mine) | A |
| Statistical arbitrage | Liquidity provision to temporary mispricing | PCA residual reversal SR 1.44 net of 5 bp/trade, 1997-2007 ([Avellaneda & Lee][al] abstract) | 0.9 in 2003-2007 (same); pairs 0.86 → 0.24%/month ([Do & Faff 2010][df10]) | A |
| Carry | Risk premium (crash and liquidity risk) | Diversified carry SR 1.49; single classes 0.6-0.9 ([Koijen et al.][kmpv] Table 2, WP) | Not measured here | C |
| Mean reversion (short-term reversal) | Liquidity provision | ST_Rev SR 1.03, 1965-1989 (Mine, [French][ff]) | ST_Rev SR 0.04, 2010-Oct 2026 (Mine); net -1.28%/month ([Novy-Marx & Velikov][nmv] Table 3) | A (failed for us) |
| Forced flows | Price pressure from trades not driven by information | S&P 500 addition +7.4% in the 1990s ([Greenwood & Sammon][gs]) | Under 1% in the past decade (same) | A (calendar), B (index, flows), C (option pinning) |
| Trend (time-series momentum) | Under-reaction, then delayed over-reaction; hedging demand | 58 futures, SR above 1, 1985-2009 ([MOP][mop]) | AQR's series: SR 1.41 in 1985-2009, 0.38 in 2012-May 2026 (Mine, [AQR][aqrts]) | B |
| Signal stacking | Weak signals with low correlation; trades that net out | Neural net, value-weighted long-short SR 1.35 gross ([GKX][gkx])† | Since 2003, 2 of 94 characteristics are independent determinants ([GHZ][ghz]) | A |

Decay baseline for every family below: across 97 published predictors, "portfolio returns are 26% lower out-of-sample and 58% lower post-publication" ([McLean & Pontiff][mcp])†.

---

## 1. Market making

**Mechanism.** The market maker earns the bid-ask spread as payment for supplying immediacy. It loses to informed flow (adverse selection) and carries inventory risk. Speed is the main way to limit both.

**Evidence.**
- E-mini S&P 500 futures, Aug 2010-Aug 2012: the median HFT firm has SR 4.3 and a four-factor alpha of 22.02% a year. Passive (liquidity-providing) HFTs have SR 5.85, Mixed 5.26 and Aggressive 4.29. The paper cites Menkveld (2013) for an equity market maker with SR 9.35 ([Baron, Brogaard & Kirilenko 2014][bbk14], abstract and Sec. IV, WP).
- 25 large Swedish stocks, Jan 2010-Dec 2014: median HFT firm SR 1.61, 90th percentile 11.1, 10th percentile -1.47 (Table 2). Better relative latency, including after a colocation upgrade, improves performance (abstract) ([Baron et al. 2017][bbhk], WP).
- Virtu's IPO filing: "only one losing trading day during the period depicted, a total of 1,238 trading days" (1 Jan 2009 to 31 Dec 2013; [Virtu S-1][virtu], Prospectus Summary).

**Needs.** Colocation, direct feeds, queue position, microsecond latency and intraday risk systems. Capacity is set by quoted size, and the business is winner-takes-all ([Baron et al. 2014][bbk14], abstract).

**Tier C.** We have daily bars, a retail broker and a weekly decision loop. A retail limit order sits at the back of the queue and gets adversely selected.

## 2. RSI, MACD and other technical rules

**Mechanism.** Trend-chasing and overreaction. The rules are functions of past returns, so whatever they capture is momentum or reversal under another name.

**Evidence.**
- [Brock, Lakonishok & LeBaron (1992)][bll], DJIA 1897-1986: moving-average and trading-range-break rules; "Buy signals consistently generate higher returns than sell signals" (abstract).
- [Sullivan, Timmermann & White (1999)][stw] expand to the full rule universe and correct for data snooping with White's Reality Check. On the 1987-1996 hold-out, the best rule (a 5-day moving average) earns a 2.8% mean return with nominal p = 0.322, "scant evidence that technical trading rules were of any economic value" (Sec. I and V, WP).
- [Bajgrowicz & Scaillet (2012)][bs], DJIA 1897-2011, false-discovery-rate control: the best rules cannot be picked in advance, and low transaction costs remove the in-sample performance (abstract).
- Ours: within-stock rank IC between -0.03 and -0.07, i.e. weak mean reversion. This matches the literature reading that these indicators are reversal proxies.

**Tier A.** Test (one run, then stop): compute RSI(14), MACD histogram and Bollinger %B at the Friday close, ranked **cross-sectionally** across the 430 names, not within each stock. Trade a weekly decile long-short and charge 10 bp per one-way trade. Benchmark: a plain 1-week reversal sort on the same universe. Pass only if the indicators add rank IC beyond reversal with t > 3 ([HLZ][hlz]). The expected result is that they add nothing.

## 3. Alternative data

**Mechanism.** Information that is costly to collect or parse reaches prices slowly. Examples are textual changes buried in long filings, satellite or card data, and web traffic. The edge is an information-processing cost, so it shrinks as the data becomes cheap.

**Evidence.**
- **Lazy Prices** ([Cohen, Malloy & Nguyen][lazy], all 10-K/10-Q on EDGAR, 1995-2014; JF 2020, WP text read). Long "non-changers", short "changers": 34-58 bp/month, up to 7% a year. Value-weighted returns run up to 58 bp/month (t above 3). In the risk-factor section the 5-factor alpha is over 188 bp/month. Returns "accrue over months", and turnover is "very modest" because positions change only around filing dates.
- LLM-scored headlines: value-weighted SR 0.559, turning negative at 5 bp cost. The authors' own Sharpe series decays from 6.54 to 1.22 ([LLT][llt] Table 1, OA7)†. Large-cap news is "complete after one day" ([Ke, Kelly & Xiu][kkx])†.
- Satellite and parking-lot data: **not fetched**, no number given.

**Needs.** EDGAR full text is free and we already pull it. Paid panels (card, satellite) are **C** for us. Lazy Prices has low turnover and works value-weighted, so it is not a microcap effect.

**Tier A (EDGAR text), B (Finnhub at higher resolution; paid panels C).** Test: for each 10-K and 10-Q of our 430 names, compute cosine similarity to the same firm's prior same-form filing, overall and for Item 1A (risk factors), dated to the EDGAR acceptance time. At each month-end, go long the top similarity quintile and short the bottom, value-weighted, held 3 months in overlapping cohorts. Benchmark: the equal-weighted universe. Charge 10 bp per one-way trade. Expect McLean-Pontiff decay, so pre-register a pass at about 15-25 bp/month (Mine: 34-58 bp × 0.42).

## 4. Basis trade

**Mechanism.** Pay financing and balance-sheet costs to capture a near-arbitrage spread between a cash asset and its future, for example cash Treasuries against Treasury futures, or an index basket against index futures. Profits are tiny per unit and are levered up.

**Evidence.** The Treasury basis trade is profitable only with leverage. With haircuts "of around 2 percent ... traders could in principle achieve 50-to-1 leverage", and it carries margin and repo-rollover risk that bit in March 2020 ([Barth & Kahn, OFR Brief 20-01][ofr]). No Sharpe ratio from a primary source was found.

**Needs.** Futures, repo financing, a prime broker and daily margin. Capacity is large, but only with a balance sheet.

**Tier C.** We have no futures or repo access, and the return per unit of capital is essentially zero without 20-50x leverage.

## 5. Value

**Mechanism.** Either a distress or duration risk premium, or extrapolation errors that overprice growth.

**Evidence.**
- US stocks, Jan 1972-Jul 2011: value P3-P1 SR 0.29 and value factor SR 0.26; the 50/50 value-momentum combo has SR 0.63 (P3-P1) and 0.86 (factor) ([Asness, Moskowitz & Pedersen][amp] Table I, Panel A).
- HML from the French library (Mine): SR 0.35 for Jul 1926-Oct 2026, 0.51 for Jul 1963-Dec 1991 (Fama-French's original sample), 0.25 for 1992-2026, -0.10 for 2007-2026 and -0.03 for 2010-2026 (t = -0.13). The premium "is weak among the largest stocks" ([Israel & Moskowitz][im])† and "much lower in the second half" of 1963-2019 ([Fama & French 2021][ff21])†.
- Net of costs, value-weighted, Jul 1963-Dec 2013: value earns 0.47%/month gross and 0.42% net, but its four-factor net alpha is -0.02%. Turnover is 2.91%/month. Size, profitability and value have the largest capacity, over $100bn a side for size and profitability and about half that for value ([Novy-Marx & Velikov][nmv] Table 3, Sec. 1, WP).

**Needs.** Fundamentals with point-in-time lags. XBRL on EDGAR covers 2009 onward, which matches our window. The horizon is monthly to annual. Capacity is the highest of any family here.

**Tier A.** Test: book-to-market and earnings yield from XBRL, using filing date plus 1 day. Monthly decile long-short over the 430 names, value-weighted. Benchmark: French HML over the same months. Charge 10 bp per one-way trade. Prior: about zero over 2009-2026 (HML SR -0.03 since 2010, Mine). Use it as a low-turnover **input to the ranker**, not as a standalone book.

## 6. Statistical arbitrage (pairs, residual reversal)

**Mechanism.** Buy the cheap and sell the rich leg of close substitutes, or of factor-model residuals. The return pays for liquidity provision and convergence risk.

**Evidence.**
- Pairs, daily data 1962-2002: up to 11% a year annualized excess return on self-financing pair portfolios, "typically exceeding conservative transaction cost estimates" ([Gatev, Goetzmann & Rouwenhorst][ggr] abstract).
- Decay: top-20-pair excess return 0.86%/month (1962-1988), 0.37% (1989-2002), 0.24% (2003-2009); arbitrage risk explains "up to 70 percent" of the drop ([Do & Faff 2010][df10] abstract). Industry-relative reversal is "largely unprofitable after 2002" ([Do & Faff 2012][dofaff])†.
- PCA and sector-ETF residual mean reversion, US stocks above $1bn, 60-day estimation window, 5 bp per trade: PCA SR 1.44 for 1997-2007 but 0.9 for 2003-2007; ETF version 1.1 with "similar degradation after 2002"; ETF version with volume information 1.51 for 2003-2007 ([Avellaneda & Lee][al] abstract, Sec. 1, Tables 4-10, WP). The holding period is days, rebalanced daily.
- Within-industry residual reversal for analyst-covered stocks, 1982-2009: 1.34%/month, 0.54% after costs ([Da, Liu & Schaumburg][dls])†.

**Needs.** Daily prices, a factor model (PCA on our own panel, or free sector SPDR ETFs from Yahoo) and borrow for the short side. Capacity is moderate. The few high-frequency strategies that survive effective spreads have capacity of "only a few hundred million dollars" ([Novy-Marx & Velikov][nmv] Sec. 1).

**Tier A.** Test: regress each stock's daily return on the first 5 PCA factors of the 430-name panel (rolling 60 days). Signal = z-score of the 5-day cumulative residual. Weekly rebalance, long the bottom decile and short the top. Use a buy/hold band: enter at decile 1/10, exit beyond decile 3/8, the [Novy-Marx & Velikov][nmv] mitigation. Charge 10 bp per one-way trade (twice Avellaneda-Lee's assumption). Benchmark: our failed raw weekly reversal. Variant: trade only when VIX is above its trailing median ([Nagel][nagelwp])†.

## 7. Carry

**Mechanism.** You are paid the expected return that holds if prices do not move: interest differential, roll yield or dividend yield. The compensation is for crash risk; carry downturns "coincide with global recessions and liquidity crises" ([Koijen et al.][kmpv] abstract).

**Evidence.** Within each asset class, current-carry SR ranges from 0.62 (commodities) to 0.93 (equity index futures). Fixed income runs from 1991 and equities from 1988, both to 2011. A diversified all-class carry portfolio has SR 1.49, against 0.75 for a diversified passive long. Equity carry is defined from index futures, not from single-stock dividend yields ([Koijen, Moskowitz, Pedersen & Vrugt][kmpv] Table 2 and its discussion, WP July 2012; published JFE 2018).

**Needs.** Futures curves, FX forwards and bond yields across countries; monthly rebalance; large capacity.

**Tier C.** We trade US single stocks only, and the documented carry trade is cross-asset. A single-stock dividend-yield sort is testable (A) but is a value/quality tilt and not the strategy measured. Its sole use is as one more feature for the ranker.

## 8. Mean reversion (short-term reversal)

**Mechanism.** Liquidity provision. Demand shocks push prices away from value, and the contrarian is paid to absorb them, more so when volatility is high ([Nagel][nagelwp])†.

**Evidence.**
- French ST_Rev, monthly (Mine): SR 0.63 for 1926-2026 and 1.03 for 1965-1989, then 0.14 for 1990-2026 and 0.04 for 2010-2026 (t = 0.18). All gross.
- Daily contrarian strategy over all stocks: SR 53.87 in 1995 before costs, on about 4,781 names rebalanced daily. Average daily return fell from 1.38% (1995) to 0.44% (2000) to 0.13% (2007 to August) ([Khandani & Lo][kl] Table 2, p. 14, WP).
- Net, value-weighted, 1963-2013: short-run reversal earns 0.37%/month gross, has 90.9% monthly turnover, pays 1.65% in costs and nets -1.28%/month (t = -6.02) ([Novy-Marx & Velikov][nmv] Table 3, Panel C).
- Large-cap weekly reversal nets 22-59 bp/week (2000-2009) only with a turnover-limiting rule ([de Groot et al.][dghzwp])†.

**Tier A, already failed for us**, consistent with the -1.28%/month net figure. Do not re-test the plain form. The only remaining variants are the residual and banded version in Section 6 and a VIX-conditioned version, each run once.

## 9. Forced flows

**Mechanism.** Index funds, pension payouts, fund redemptions and option hedgers trade for reasons unrelated to information. Whoever provides liquidity, or trades ahead of predictable flows, collects the price impact.

**Evidence.**
- **Index rebalancing.** The S&P 500 addition abnormal return fell "from an average of 7.4% in the 1990s to less than 1% over the past decade". Deletions were 0.1% in 2010-2020, and other index families show a similar decline ([Greenwood & Sammon][gs] abstract, WP March 2024; JF 2025).
- **Turn of month.** Since the 1995 move to T+3 settlement, the CRSP value-weighted return is -17 bp over T-8 to T-4 and +77 bp over T-3 to T+3. Abnormal returns are -37 bp and +48 bp ([Etula et al.][etula] text around Figure 4, RFS 2020). For 1926-2005, investors "received no reward for bearing market risk except at turns of the month", and the pattern holds in 31 of 35 countries ([McConnell & Xu][mx] abstract). The settlement-day mechanism shifted when the US moved to T+1 on 28 May 2024 ([SEC][sec29]).
- **Fund flows.** 1980-2004: a strategy that shorts stocks likely to be fire-sold and buys ahead of forced purchases "earns average annual abnormal returns well over 15%". The tradeable long-short version is 4.8% (t = 0.8) to 10.9% (t = 1.79) ([Coval & Stafford][cs] introduction p. 4 and Table 5.a discussion, WP).
- **Option expiry.** Stock prices cluster at strikes on expiration dates ([Ni, Pearson & Poteshman][npp], JFE 2005). The abstract and effect sizes were **not fetched**, so no number is given.

**Needs.** Index announcements from S&P Dow Jones Indices press releases (free), Russell preliminary lists (free), 13F and N-PORT holdings on EDGAR (free, quarterly and monthly), and options open interest (not free).

**Tier: turn-of-month A; index changes B; fund flows B; option pinning C.** Test (turn of month): long SPY from the close of T-4 to the close of T+3, otherwise T-bills, 2009-2026. Report pre- and post-T+1 separately. Charge 10 bp per switch. Benchmark: SPY buy-and-hold, compared on SR and on return per day invested. Test (index changes, B): event study of S&P 500 additions announced 2010-2026, from announcement to effective date, against SPY. The prior is under 1%.

## 10. Trend following (time-series momentum)

**Mechanism.** Initial under-reaction followed by delayed over-reaction. Hedgers pay speculators ([MOP][mop] abstract). It pays off in extreme markets (the "smile").

**Evidence.**
- 58 futures and forwards, 1985-2009: every contract has a positive 12-month TSMOM return and 52 are significant at 5%. The diversified portfolio has SR "greater than one". The 1966-1985 out-of-sample period has SR 1.1 ([Moskowitz, Ooi & Pedersen][mop] Introduction, Fig. 2 and the 1966-1985 paragraph; JFE 2012).
- 67 markets, 1880-2016: positive in every decade; average per-market SR about 0.4 gross; the paper reports results net of simulated costs and 2-and-20 fees ([Hurst, Ooi & Pedersen][hop] Exhibits 1-3, JPM 2017).
- Post-publication (Mine, [AQR TSMOM factor file][aqrts], gross): all-asset SR 1.41 for Jan 1985-Dec 2009, 0.40 for 2010-May 2026, 0.38 for 2012-2026 and 0.24 for 2017-2026. The equity-index sleeve alone is 0.83 before 2010 and 0.09 after.
- Challenge: asset-by-asset regressions "reveal little evidence of TSM", and the strategy's performance is "virtually the same" as one based on historical sample means ([Huang, Li, Wang & Zhou][hlwz] abstract, JFE 2020).

**Needs.** Cross-asset futures in the original; daily or monthly ETF closes as proxies. Monthly rebalance and low turnover. Capacity is very large (CTAs run tens of billions).

**Tier B.** Free ETF proxies from Yahoo (SPY, EFA, EEM, IEF, TLT, GLD, DBC, UUP and others, about 2007-2026) and AQR's free factor file as a reference series. Test: 12-month sign of excess return, volatility-scaled to 10% per asset, monthly rebalance, 10 bp per one-way trade. Benchmarks: (i) an equal-risk long-only portfolio of the same ETFs, i.e. the [Huang et al.][hlwz] "sample mean" control, and (ii) AQR's TSMOM over the same months. A single-asset SPY 10-month trend overlay is A, using data we already hold.

## 11. Signal stacking

**Mechanism.** Weak, weakly correlated predictors combine into a stronger composite, and trades across signals partly cancel, so the stack costs less to trade than its parts.

**Evidence.**
- Neural network on 94 characteristics, value-weighted long-short SR 1.35 before costs at roughly 120%/month turnover ([GKX][gkx])†.
- Transaction costs **raise** the number of jointly significant characteristics from 6 to 15, because "trades in the underlying stocks required to rebalance different characteristics often cancel out" ([DeMiguel et al.][dmnu] abstract, RFS 2020).
- Against: for non-microcaps, 1980-2014, 12 characteristics are independent determinants, but "return predictability sharply fell in 2003". Since then two are, and hedge returns are statistically indistinguishable from zero ([Green, Hand & Zhang][ghz] abstract, RFS 2017).

**Needs.** A wide feature panel and a point-in-time discipline. Monthly or weekly. Capacity depends on turnover.

**Tier A, and our best existing asset** (the +1%/month ranker). Test: add the families above as features: residual-reversal z-score, Lazy Prices similarity, XBRL value and profitability, turn-of-month flag and index-event flag. Weekly ranking with the buy/hold band. Run a leave-one-family-out ablation (the CLAUDE.md ablation rule) and report SR with a deflated Sharpe ratio across every configuration tried.

---

## 12. "Sharpe 3+": who reaches it, and why we cannot

| Strategy | SR | Sample | Why out of reach |
|---|---|---|---|
| Median E-mini HFT firm | 4.3; passive HFT 5.85 | Aug 2010-Aug 2012 ([Baron et al. 2014][bbk14] Sec. IV) | Colocation, microsecond latency, winner-takes-all |
| Top-decile Swedish HFT | 11.1 (median 1.61) | 2010-2014 ([Baron et al. 2017][bbhk] Table 2) | Same; note the median is not 3+ |
| Equity market maker cited by Baron et al. | 9.35 | Menkveld (2013), as cited in [Baron et al. 2014][bbk14] | Same |
| Virtu (whole firm) | 1 losing day in 1,238 | 2009-2013 ([S-1][virtu]) | Market-making franchise; capacity limited by spread capture |
| Daily contrarian, all stocks | 53.87 gross | 1995 ([Khandani & Lo][kl] p. 14) | Gross of costs on 4,781 names; the authors call it "broad-based market-making" |
| PCA stat-arb, best years | above 2.0 in 2000-2002 | [Avellaneda & Lee][al] Table 6 | Daily, about 1,000 names; decayed to 0.9 by 2003-2007 |
| Medallion fund | **Not fetched** (SSRN 3504766 returned 403) | — | — |

The pattern: SR above 3 comes from **many independent, very short bets** whose daily P&L is close to a deterministic spread capture. Capacity is small: "only a few hundred million dollars" for the high-frequency anomalies that survive costs ([Novy-Marx & Velikov][nmv] Sec. 1), and quote size for HFT. A weekly or monthly book on 430 correlated names has far fewer independent bets and pays a 10 bp cost on every one. Published equity factors sit at 0.3-1.0.

**Realistic ranges** (all gross, long-short unless noted):

| Horizon | Documented SR | Source |
|---|---|---|
| Monthly single factors, US | Market 0.45 (1926-2026); HML 0.35; UMD 0.45; ST_Rev 0.63. Since 2010: market 0.86, HML -0.03, UMD 0.22, ST_Rev 0.04 | Mine, [French][ff] |
| Monthly multi-signal, US stocks | Value-momentum combo 0.86 (1972-2011); NN stack 1.35 | [AMP][amp] Table I; [GKX][gkx]† |
| Monthly cross-asset | Global value-momentum combo factor 1.59 (1972-2011); diversified carry 1.49; TSMOM above 1 before 2010 and 0.38 after | [AMP][amp] Table I Panel D; [Koijen et al.][kmpv]; Mine, [AQR][aqrts] |
| Daily or weekly stat-arb, net | 0.9-1.5 (1997-2007), falling | [Avellaneda & Lee][al] |

**Deflating our own Sharpe.**
- [Harvey, Liu & Zhu][hlz] (RFS 2016): a new factor needs t > 3.0 (abstract). For monthly data, t = SR × √years, so 17 years of data needs SR above about 0.73 for t = 3 (Mine).
- [Harvey & Liu][hl] (JPM 2015): the usual 50% haircut is "only a rule of thumb". For SR below 0.4 the haircut is "almost always more than and sometimes much larger than 50%". For SR above 1.0 it is "at most 25%" (p. 19). Their worked example: SR 0.912 falls to 0.438 under BHY, a 52.0% haircut (Exhibit 5).
- [Bailey & López de Prado][dsr] (JPM 2014, WP): the deflated Sharpe ratio adjusts for the number of trials, the variance of trial Sharpes, sample length and non-normality. In their worked example, an SR of 2.5 over 5 years of daily data is rejected at 95% because of the number of trials. It would have passed with N = 46 (Sec. "A numerical example").
- Expected maximum SR of N **zero-skill** strategies, using their Eq. 1 with trial-Sharpe variance 1/T (Mine): T = 10 years gives 0.50 (N = 10), 0.80 (N = 100), 1.03 (N = 1,000). T = 17 years gives 0.38, 0.61, 0.79. Any configuration search on our 2009-2026 panel needs its winning SR compared against this row.

---

## 13. Ranked shortlist for us

Each "expected net SR" below is my judgment from the cited figures after McLean-Pontiff decay and our 10 bp cost. None is a measured result.

1. **Signal stacking on the existing ranker (A).** Sources: 1.35 gross NN stack ([GKX][gkx])†; costs favour stacking ([DeMiguel et al.][dmnu]); post-2003 non-microcap single signals about zero ([GHZ][ghz]). Expected net SR **0.3-0.8**. It fits because the ranker already earns about +1%/month net and rank IC 0.04 out of sample. *First test:* compute the deflated SR of the current ranker, with N = every configuration tried so far. Then run the leave-one-family-out ablation in Section 11.
2. **Residual (stat-arb) reversal with a buy/hold band (A).** Sources: PCA residuals net SR 1.44 → 0.9 by 2003-2007 ([Avellaneda & Lee][al]); large-cap weekly reversal net positive only with turnover control ([de Groot et al.][dghzwp])†; the plain version nets -1.28%/month ([NMV][nmv]). Expected net SR **0-0.6**, and very possibly about zero after 2010 (ST_Rev 0.04, Mine). It fits our weekly cadence, needs daily OHLCV only, and the negative indicator ICs we measured point the same way. *First test:* the Section 6 design, run once with fixed parameters, plain reversal as the baseline arm, and the VIX-conditioned variant as the only second arm.
3. **Lazy Prices from EDGAR, with an LLM diff (A).** Sources: 34-58 bp/month value-weighted, 1995-2014 ([Lazy Prices][lazy]). Expected after decay about 15-25 bp/month, SR **0.2-0.5**. It fits because we already ingest EDGAR, turnover is low (cheap for us), and the effect is present value-weighted. An LLM agent can classify *what* changed in Item 1A, which gives the agents a measurable role that is not direction-calling. *First test:* the Section 3 design, first with plain cosine similarity, then with LLM-labelled change type as a second arm.
4. **Cross-asset trend on free ETFs (B).** Sources: TSMOM SR 1.41 before 2010, 0.38 for 2012-2026 (Mine, [AQR][aqrts]); weak per-asset evidence ([Huang et al.][hlwz]). Expected net SR **0.2-0.5**, with the main value as a crisis diversifier for the equity long-short. It fits our monthly cadence, has low turnover, and the data is free. *First test:* the Section 10 design against the equal-risk long-only control.
5. **Turn-of-month exposure timing (A, cheap).** Sources: +48 bp abnormal over T-3 to T+3 per month since 1995 ([Etula et al.][etula]). No net SR is published. It is a one-afternoon test on SPY that we already hold, and the T+1 change gives a natural pre/post split. *First test:* the Section 9 design.

**Not shortlisted:** market making, basis and carry (C); plain short-term reversal, PEAD, revision drift and insider buying (already failed); standalone value (about zero since 2007, Mine); S&P index-inclusion events (under 1% in the last decade, [Greenwood & Sammon][gs]); RSI/MACD (a relabelled reversal; run the one test in Section 2 and stop).

---

## Not fetched or unverified

- Medallion (Cornell, SSRN 3504766): 403, no number given. Menkveld (2013) SR 9.35 is cited second-hand through Baron et al.
- Ni, Pearson & Poteshman (2005): abstract not available, no effect size given. McConnell & Xu (2008): abstract only; the daily-return figures were not read.
- Satellite and alternative-data papers: not fetched.
- All "Mine" Sharpe ratios are gross factor returns with no costs. French factors span all CRSP stocks, not our 430 names.

[bbk14]: https://www.cftc.gov/sites/default/files/idc/groups/public/@economicanalysis/documents/file/oce_riskandreturn0414.pdf
[bbhk]: https://www.cb.cityu.edu.hk/ef/doc/GRU/WPS/GRU%232017-018%20Baron%20et%20al.pdf
[virtu]: https://www.sec.gov/Archives/edgar/data/1592386/000104746914002070/a2218589zs-1.htm
[bll]: https://ideas.repec.org/a/bla/jfinan/v47y1992i5p1731-64.html
[stw]: https://www.fmg.ac.uk/sites/default/files/2020-11/dp303.pdf
[bs]: https://ideas.repec.org/a/eee/jfinec/v106y2012i3p473-491.html
[lazy]: https://dash.harvard.edu/server/api/core/bitstreams/48b75045-2a9a-463a-b168-f41ca002078c/content
[llt]: https://arxiv.org/abs/2304.07619v6
[kkx]: https://doi.org/10.3386/w26186
[ofr]: https://www.financialresearch.gov/briefs/files/OFRBr_2020_01_Basis-Trades.pdf
[ff]: https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html
[amp]: https://w4.stern.nyu.edu/facdir/lpederse/papers/ValMomEverywhere.pdf
[im]: https://ideas.repec.org/a/eee/jfinec/v108y2013i2p275-301.html
[ff21]: https://doi.org/10.1093/rapstu/raaa021
[nmv]: https://mysimon.rochester.edu/novy-marx/research/ToAatTC.pdf
[ggr]: https://ideas.repec.org/a/oup/rfinst/v19y2006i3p797-827.html
[df10]: https://econpapers.repec.org/RePEc:taf:ufajxx:v:66:y:2010:i:4:p:83-95
[dofaff]: https://doi.org/10.2139/ssrn.1707125
[al]: https://math.nyu.edu/~avellane/AvellanedaLeeStatArb20090616.pdf
[dls]: https://www3.nd.edu/~zda/Reversal.pdf
[nagelwp]: https://doi.org/10.3386/w17653
[kmpv]: https://w4.stern.nyu.edu/facdir/lpederse/papers/Carry.pdf
[kl]: https://web.mit.edu/Alo/www/Papers/august07.pdf
[dghzwp]: https://efmaefm.org/0EFMAMEETINGS/EFMA%20ANNUAL%20MEETINGS/2011-Braga/papers/0259_update.pdf
[gs]: https://dash.harvard.edu/server/api/core/bitstreams/a6521969-9113-4987-a523-c66fa908d420/content
[etula]: https://acris.aalto.fi/ws/portalfiles/portal/40965155/hhz054.pdf
[mx]: https://rpc.cfainstitute.org/research/financial-analysts-journal/2008/equity-returns-at-the-turn-of-the-month
[sec29]: https://www.sec.gov/newsroom/press-releases/2023-29
[cs]: https://www.newyorkfed.org/medialibrary/media/research/conference/2005/liquidity/Coval_Stafford.pdf
[npp]: https://ideas.repec.org/a/eee/jfinec/v78y2005i1p49-87.html
[mop]: https://w4.stern.nyu.edu/facdir/lpederse/papers/TimeSeriesMomentum.pdf
[hop]: https://fairmodel.econ.yale.edu/ec439/hurst.pdf
[aqrts]: https://www.aqr.com/Insights/Datasets/Time-Series-Momentum-Factors-Monthly
[hlwz]: https://econpapers.repec.org/RePEc:eee:jfinec:v:135:y:2020:i:3:p:774-794
[gkx]: https://doi.org/10.1093/rfs/hhaa009
[dmnu]: https://ideas.repec.org/a/oup/rfinst/v33y2020i5p2180-2222..html
[ghz]: https://ideas.repec.org/a/oup/rfinst/v30y2017i12p4389-4436..html
[mcp]: https://doi.org/10.1111/jofi.12365
[hlz]: https://people.duke.edu/~charvey/Research/Published_Papers/P118_and_the_cross.PDF
[hl]: https://people.duke.edu/~charvey/Research/Published_Papers/P120_Backtesting.PDF
[dsr]: https://www.davidhbailey.com/dhbpapers/deflated-sharpe.pdf
