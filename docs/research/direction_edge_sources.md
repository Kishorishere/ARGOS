# Where is a documented direction edge, and what did the high-accuracy systems measure?

Date: 2026-12-12. Literature only, no data from this repo. It complements `docs/research/2026-12-11_signal_literature.md`.

**How to read.** Every number is quoted from the primary source linked at the end of its line, with the table or section where it appears. **WP** = working-paper or preprint version, not the typeset article. **†** = verified in the 2026-12-11 note and not re-opened today. **Mine** = my arithmetic, not a paper claim. **Not fetched** = the source could not be read, so no number is given. Returns are before costs unless stated.

---

## 1. Advertised LLM trading-agent systems

### 1a. What the headline papers actually tested

| System | Test window | Assets | Decisions | LLM (cutoff) | Costs | Headline vs baseline |
|---|---|---|---|---|---|---|
| **TradingAgents** ([2412.20138v7][ta]) | 1 Jan-29 Mar 2024 (Sec. 5.1-5.2) | 5 named (AAPL, NVDA, MSFT, META, GOOGL); Table 1 shows only AAPL, GOOGL, AMZN | Not stated. About 61 trading days x 3 tickers (mine) | gpt-4o-mini, gpt-4o, o1-preview (Sec. 4.3). OpenAI lists an Oct 2023 cutoff for [gpt-4o][oai4o] and [gpt-4o-mini][oai4omini], so the test is **after** that cutoff | Not mentioned | AAPL return 26.62%, Sharpe 8.21, vs buy-and-hold -5.23%, Sharpe -1.29. GOOGL Sharpe 6.39 vs 1.35. AMZN Sharpe 5.60 vs 3.53 (Table 1). The authors say the Sharpe "exceeds our expected empirical range" (footnote, Sec. 6.1.2). No significance test |
| **FinMem** ([2311.13743v2][finmem]) | Train 17 Aug 2021-5 Oct 2022; test 6 Oct 2022-10 Apr 2023 (Sec. 5.1) | TSLA, NFLX, AMZN, MSFT, COIN | Daily, about 6 months; count not stated | GPT-4-Turbo, temperature 0.7. Snapshot not named; OpenAI lists a Dec 2023 cutoff for [gpt-4-turbo][oai4t]. The test is **before** that cutoff | Not mentioned | TSLA 61.78% (Sharpe 2.68) vs buy-and-hold -18.63% (-0.54); MSFT 23.26% (1.44) vs 14.69% (0.84) (Table 2, mean of 5 runs, Wilcoxon test marked) |
| **FinAgent** ([2402.18485][finagent]) | Train 1 Jun 2022-1 Jun 2023; test 1 Jun 2023-1 Jan 2024 (Sec. 5.1, Table 3) | AAPL, AMZN, GOOGL, MSFT, TSLA, ETHUSD | Daily, about 7 months; count not stated | "GPT-4" (App. F); snapshot not named, so cutoff cannot be pinned | "Commission fee" named in the reward, rate not given | TSLA annual return 92.27% (Sharpe 2.01) vs buy-and-hold 37.4% (0.72); on AAPL, LightGBM's Sharpe 1.47 beats FinAgent's 1.43 (Table 4) |
| **FinCon** ([2407.06567][fincon]) | Train 3 Jan-4 Oct 2022; test 5 Oct 2022-10 Jun 2023 (Sec. 4.1) | 8 stocks (TSLA, AMZN, NIO, MSFT, AAPL, GOOG, NFLX, COIN); 2 three-stock portfolios | Daily, about 8 months | GPT-4-Turbo, temperature 0.3. Test **before** the Dec 2023 gpt-4-turbo cutoff | Not mentioned | TSLA 82.87% (Sharpe 1.97) vs buy-and-hold 6.43% (0.15); MSFT 31.63% (1.54) vs 27.86% (1.23) (Table 2). Portfolio 1 Sharpe 3.27 vs equal-weight 0.49 (Table 3) |

Pattern: 3 to 8 large-cap stocks, windows of 3 to 8 months, no costs, no confidence intervals. FinMem and FinCon test inside the LLM's training window.

### 1b. Re-tests and post-cutoff benchmarks

- **FINSABER** ([2505.07078v6][finsaber]) re-ran FinMem and FinAgent with GPT-4o-mini and GPT-4o. It charged $0.0049/share with a $0.99 minimum per order. On FinMem's own window (Oct 2022-Apr 2023) FinMem beats buy-and-hold on TSLA, Sharpe 0.927 vs -0.342 (Table 2). On 2004-2024 the order flips, e.g. NFLX buy-and-hold 0.622, FinMem 0.293, FinAgent -0.511 (Table 3). On historical S&P 500 constituents, delisted names included ("Random Five", 91 symbols): buy-and-hold 0.315, FinMem -0.253, FinAgent 0.094 (Table 4). Buy-and-hold vs FinMem p = 3.0e-6 (Table 5). FinAgent's best alpha, +6.571%, has p = 0.345 (Table 6). By regime: bull/bear Sharpe 0.61/-0.28 for buy-and-hold, 0.12/-0.38 for FinAgent, -0.19/-0.97 for FinMem (Sec. 7).
- **Profit Mirage** ([2510.07920v1][pm]): five agent frameworks on GPT-4o (cutoff "October 2023"), NASDAQ-100 constituents. Comparing Q2-Q3 2021 (pre-cutoff, market +13.79%) with Q3-Q4 2024 (post-cutoff, market +13.35%), Sharpe falls by 51.48% (QuantAgent) to 62.23% (FinCon); TradingAgents' Sharpe falls 55.68% (Sec. 2.1.3, Fig. 1). The paper's own method is evaluated on 6 assets with no significance tests (Table 3).
- **DeepFund** ([2505.11065v2][deepfund]), live 17 Mar-17 Apr 2025 (24 trading days), on AAPL, AXP, BAC, KO and CVX, with every model's cutoff before the window (Table 2). Only Grok 3 mini made money, +1.1%. GPT-4.1 lost 5.9%, Claude 3.7 Sonnet 3.7%, DeepSeek-V3 5.7%. The S&P 500 fell 6.91% (Table 3). No trading fees (Limitations).
- **StockBench** ([2510.02209v2][stockbench]), 3 Mar-30 Jun 2025, 82 trading days, 20 DJIA stocks, 14 LLMs. The best return is 2.5% (Qwen3-235B-Think) vs 0.4% for the passive equal-weight baseline, which ranks 12th of 14 (Table 2). No trading costs (Sec. 7) and no significance tests.
- **LiveTradeBench** ([2511.03628v1][ltb]), live 18 Aug-24 Oct 2025, 50 trading days, 15 large caps, 21 LLMs. The best is GPT-4.1, return 6.25% and Sharpe 2.64; the worst is Qwen3-235B-Thinking, 1.78% and 0.60 (Table 2). No buy-and-hold row and no fees.

### 1c. Look-ahead and memorization tests

- **Lopez-Lira, Tang & Zhu** ([2504.14765v2][lltz]), GPT-4o, cutoff Oct 2023. Next-day direction of the S&P 500 level: 80.58% correct before the cutoff (N = 8,488), 45.70% after (N = 292) (Table 2A). META daily direction: 99.26% correct before the cutoff (Table 4A). Before the cutoff the model gives a headline's year correctly 98.45% of the time; after, 28.81% (Table 3). With a fake pre-2010 cutoff set only in the system prompt, GDP-growth accuracy is 98.00%, i.e. the model still recalls (Table 6). Abstract: "Post-cutoff, we observe no recall."
- **Glasserman & Lin** ([2309.17322][glin]), GPT-3.5-Turbo with headlines rebalanced daily. In-sample 2015-Sep 2021, the long-short earns 25.08 bp/day on original headlines and 30.97 bp/day with company names replaced. Out of sample Oct 2021-Dec 2022 the figures are 16.32 vs 11.09, difference not significant (p = 0.23) (Table 3). Their reading is that the in-sample effect is distraction rather than look-ahead.
- **Gao, Jiang & Yan** ([2512.23847][gjy]): a recall-based "Lookahead Propensity" is "materially positive" in-sample and near zero after the cutoff. Headline-return predictive power is larger for high-propensity firm-dates, and this is "no longer significant" post-cutoff (abstract only; no coefficient fetched).
- **DatedGPT** ([2603.11838v2][datedgpt]): 1.3B-parameter models with annual cutoffs from 2013 to 2024. On 61,000+ firm-day headlines, the leak-free Sharpe is 3.20. Models whose training data covers the outcome period earn a look-ahead premium of "26.4 b.p. per standard deviation", significant at 1% (abstract).
- **He et al., ChronoGPT** ([2502.21206v3][chrono]): with point-in-time training, next-day news Sharpe is "comparable to a much larger Llama model"; the authors call look-ahead bias "modest" (abstract; no Sharpe value fetched).

---

## 2. LLMs reading news: Lopez-Lira & Tang

Source: [2304.07619v6][llt].

- **Setup.** gpt-4-0314, cutoff Sep 2021, temperature 0. Test window Oct 2021-May 2024, after the cutoff. 4,123 firms and 159,137 firm-headline-days, about 85% of CRSP common stocks (Sec. 4-5).
- **Horizon.** Next day. Overnight news is traded open to close the same day; after-hours news, next open to next close. Rebalanced daily (Sec. 6.2).
- **Effect size.** Drift coefficient 0.161 (t = 6.80); a switch from negative to positive news equals 32.2 bp of drift (Table 2A). Long-short 0.34%/day, 58% hit rate, Sharpe 2.97 (Table 1). The short leg carries most of it: 26 bp/day vs 8 bp for the long leg (Sec. 6.1).
- **Size.** The base coefficient is 0.087 (t = 4.09) and the small-firm interaction 0.404 (t = 4.75) (Table 2A, col. 6). Value-weighted Sharpe is 0.559 at zero cost and -0.398 at 5 bp (Table OA7)†.
- **Costs.** Equal-weighted Sharpe 1.29 at 10 bp; unprofitable at 20 bp (Fig. 4, App. F).
- **Decay.** Sharpe 6.54 (2021Q4), 3.68 (2022), 2.33 (2023), 1.22 (Jan-May 2024) (Introduction).
- **Follow-ups after the cutoff.** Glasserman & Lin's out-of-sample window (above) shrinks to 16 bp/day with scraped headlines and 6 bp/day with Thomson Reuters on S&P 500 names (Table 3). News-driven large-cap moves are "complete after one day" in a newswire study (WP, [Ke, Kelly & Xiu][kkx])†. No replication on 2025-2026 data was found.

---

## 3. Time-series foundation models on stock returns

**Kronos, own claims** ([2508.02739v1][kronos]):
- **Pretraining and test.** "over 12 billion K-line records from 45 global exchanges"; tests start in July 2024 (App. D).
- **Headline.** Price-series RankIC is 93% above the leading TSFM (abstract).
- **US return forecasting.** On NASDAQ (XNAS), Kronos-L has IC 0.0639 and RankIC 0.0601. Zero-shot Chronos-L has IC 0.0572; PatchTST trained from scratch has 0.0569 (Tables 16-17).
- **Horizon.** Daily bars with a 40-bar look-back and 12-bar horizon (Table 8).
- **What is missing.** No hit rate or directional accuracy is reported. The only trading test is on Chinese A-shares, CSI 300, at 0.15% cost per trade: excess return 0.2193, IR 1.4177 (Table 10). In that test zero-shot Chronos-L is negative (-0.0659).
- **README** ([repo][kronosrepo]). No accuracy figures. The backtest "lacks transaction costs, slippage, and market impact modeling" and is a demonstration. Context window 512 for small and base models.

**Independent evaluations on returns:**
- **Rahimikia, Ni & Wang** ([2511.18578v1][rnw]): daily excess returns of US stocks, 10,171 securities, 18.1M out-of-sample observations, 2001-2023 (Table 3).
  - Zero-shot results with a 512-day window: Chronos-large R²oos -1.37% with direction accuracy "just above 51%"; TimesFM-500M -2.80%, "just below 50%".
  - CatBoost: -0.03% and 51.16% accuracy (Sec. 5.1.1). Zero-shot TSFMs trail the tree ensembles at every window.
  - Fine-tuning mostly hurts. Pretraining from scratch on financial data helps; the scaled Chronos-small reaches 51.74% accuracy (Sec. 5).
  - The no-cost long-short Sharpe values (CatBoost 6.79) are daily-rebalanced equal-weight figures.
- **Noguer i Alonso & Franklin** ([2606.27100][naf]): AAPL, AMZN, GOOG, JPM, META against a random walk. "Gains over the random-walk benchmark were small and sparse." Diebold-Mariano rejects equal-or-worse accuracy only for Chronos on AMZN and Moirai-2.0 on GOOG. TSFMs are "not reliable sources of statistically robust alpha" (abstract).
- **Upadhyay** ([2611.12141v1][upadhyay])†: NQ/ES futures at 5-120 minutes. 0 of 160 model cells beat a no-change forecast. No independent one-week single-stock test of Kronos was found.

---

## 4. Documented short-horizon predictability in US large caps

Key distinction: almost every result below is a **cross-sectional long-short** (rank many stocks, buy the top, short the bottom). It is not a forecast of one stock's time-series direction.

| Effect | Horizon | Effect size | Large caps / recent / after costs |
|---|---|---|---|
| **Short-term reversal** | 1 week-1 month | Weekly, 1962-1986: prior-week losers +0.86 to 1.24%/week (WP, [Lehmann][lehwp])† | Daily contrarian return 1.38% (1995) falling to 0.13% (2007); largest size decile 0.04%/day ([Khandani & Lo][kl])†. 500 largest stocks: net 30-50 bp/week only with a turnover limit; a plain weekly sort on the 1,500 largest nets -66 to -104 bp/week (WP, [de Groot et al.][dghzwp])†. Rises with the VIX: "close to 1% per day" in 1998 and 2000/01 (WP, [Nagel][nagelwp])†. One-month reversal is about zero (-2 bp/month) in the low-turnover half of the 500 largest stocks (WP, [Medhat & Schmeling][ms])†. Cross-sectional |
| **Industry momentum** | 1-12 months | Industry momentum "remain[s] highly profitable" after size, value and stock-momentum controls; stock momentum is "significantly less profitable" once industry momentum is controlled ([Moskowitz & Grinblatt abstract][mg]) | **Not fetched**: the effect sizes and the one-month numbers are in the full text, which could not be read. Cross-sectional across industries |
| **Post-earnings drift** | 60 days | "since 2006 ... fail to positively predict post-announcement returns over 60 days for all-but-microcap stocks" (WP, [Martineau][martineaupre])† | Value-weighted surprise long-short earns 0.04%/month in the most liquid stocks vs 2.43% in the least liquid; costs absorb 70-100% ([Chordia et al.][csss])†. The separate earnings-announcement premium is 61 bp/month value-weighted for 1973-2004 (WP, [Frazzini & Lamont][fl])† |
| **Analyst revisions** | Days-months | Consensus portfolios earn >4%/yr gross, net "not reliably greater than zero" (WP, [Barber et al.][blmtwp])† | Post-revision drift "no longer significantly different from zero" in 2003-2010 ([Altinkilic et al.][ahy])† |
| **Market timing** | 1 month | Monthly out-of-sample R² of valuation and rate predictors for the S&P 500: -0.66% to 0.32% unrestricted, -0.45% to 0.43% with sign restrictions, 0.24% to 0.97% with steady-state restrictions (Table 2, WP [Campbell & Thompson][ct]). A 0.43% R² is worth about 43 bp/month at unit risk aversion (Sec. 4, WP) | Predictors did poorly in- and out-of-sample "for 30 years" ([Welch & Goyal][wg])†. Using GKX's NN3 to time the S&P 500 lifts its Sharpe from 0.51 to 0.71 by the R² formula, or by 0.26 under the Campbell-Thompson strategy, 1987-2016 (Sec. 2.4.1, Table 6, [GKX][gkx]). Drawdown state: "Fourteen of the 15 worst momentum returns occur when the lagged two-year market return is negative" (WP, [Daniel & Moskowitz][dmwp])† |
| **Gu-Kelly-Xiu ML** | 1 month | About 30,000 US stocks; test window 1987-2016. Monthly R²oos peaks at 0.40% (NN3); OLS-3 0.16% (Sec. 2.2, Table 1). Top-1,000 stocks: trees and neural nets 0.52-0.70% (Sec. 2.2) | Value-weighted NN4 decile long-short: 2.3%/month, Sharpe 1.35; equal-weighted 2.45 (Sec. 2.4.2, Table 7). Turnover 110-130%/month (Table 8). No costs deducted. Later work finds the profits fall considerably without microcaps, distressed firms and high-volatility periods and with costs ([Avramov, Cheng & Metzker][acm], abstract; numbers not fetched, SSRN refused). Cross-sectional |

Scale (mine): a monthly R² of 0.4-0.7% implies a forecast-return correlation of about 0.06-0.08. Rahimikia et al.'s best daily model is right 51.16% of the time. Our LightGBM's direction AUC of 0.52 on 126k stock-weeks is in the same range as these published bests.

---

## 5. What this implies for a weekly single-stock desk

1. **The high LLM-agent numbers come from short windows on a few stocks, with no costs and no significance tests.** TradingAgents' Sharpe 8.21 rests on one quarter and three tickers (Table 1, [TA][ta]). FinMem and FinCon test inside GPT-4-Turbo's training window ([FinMem][finmem], [FinCon][fincon], [OpenAI][oai4t]). Over 2004-2024 with costs, buy-and-hold beats FinMem, p = 3.0e-6 ([FINSABER][finsaber] Table 5). A near-coin-flip post-cutoff result matches the literature; it does not contradict it.
2. **Pre-cutoff accuracy is mostly recall.** GPT-4o calls S&P 500 daily direction correctly 80.58% of the time before its cutoff and 45.70% after ([LLTZ][lltz] Table 2). Only post-cutoff tests count. Prompt-level date fences do not work (Table 6).
3. **The cleanest LLM edge is next-day news, concentrated in small caps.** It is 34 bp/day equal-weighted, but the value-weighted Sharpe is 0.559 and turns negative at 5 bp ([LLT][llt] Table 1, OA7†). By the authors' own Sharpe series it decayed from 6.54 to 1.22. For a weekly large-cap desk, news is priced before the decision.
4. **A TSFM gives a rank signal, not direction calls.** Kronos's best US figure is a cross-sectional IC of 0.064 at a 12-day horizon, with no hit rate reported ([Kronos][kronos] Table 16). Independent zero-shot TSFMs get about 50-51% daily direction and negative R² ([RNW][rnw] Sec. 5). Kronos is more plausible as a ranking input across many stocks than as a one-stock BUY/SELL.
5. **Every documented short-horizon edge is a cross-sectional spread and needs breadth.** GKX's best large-stock R² is 0.52-0.70%/month, and its Sharpe 1.35 comes from a value-weighted long-short of thousands of names before about 120%/month turnover costs ([GKX][gkx]). A desk making one independent call per stock-week cannot collect that breadth. Ranking a universe and trading the spread (or only the extremes) is the design these papers support.
6. **The most plausible weekly signals are reversal conditioned on state and on turnover.** Reversal is the only effect measured at one week. In large caps it survives net of costs only with a turnover limit (30-50 bp/week, [de Groot et al.][dghzwp]†) and it rises with the VIX ([Nagel][nagelwp]†). That makes selective abstention outside high-volatility states a design the literature supports, not an excuse.
7. **Large-cap PEAD and analyst-revision drift are not live signals.** PEAD has failed outside microcaps since 2006 ([Martineau][martineaupre]†), and revision drift is about zero since 2003 ([Altinkilic et al.][ahy]†). Feeding them to an LLM committee is not expected to add direction skill.
8. **Market-level timing is weak but documented.** Monthly out-of-sample R² is at most about 1% even with theory restrictions ([Campbell & Thompson][ct] Table 2). The usable form is position sizing or exposure, not a per-stock direction call.

[ta]: https://arxiv.org/abs/2412.20138v7
[finmem]: https://arxiv.org/abs/2311.13743v2
[finagent]: https://arxiv.org/abs/2402.18485
[fincon]: https://arxiv.org/abs/2407.06567
[oai4o]: https://developers.openai.com/api/docs/models/gpt-4o
[oai4omini]: https://developers.openai.com/api/docs/models/gpt-4o-mini
[oai4t]: https://developers.openai.com/api/docs/models/gpt-4-turbo
[finsaber]: https://arxiv.org/abs/2505.07078v6
[pm]: https://arxiv.org/abs/2510.07920v1
[deepfund]: https://arxiv.org/abs/2505.11065v2
[stockbench]: https://arxiv.org/abs/2510.02209v2
[ltb]: https://arxiv.org/abs/2511.03628v1
[lltz]: https://arxiv.org/abs/2504.14765v2
[glin]: https://arxiv.org/abs/2309.17322
[gjy]: https://arxiv.org/abs/2512.23847
[datedgpt]: https://arxiv.org/abs/2603.11838v2
[chrono]: https://arxiv.org/abs/2502.21206v3
[llt]: https://arxiv.org/abs/2304.07619v6
[kkx]: https://doi.org/10.3386/w26186
[kronos]: https://arxiv.org/abs/2508.02739v1
[kronosrepo]: https://github.com/shiyu-coder/Kronos
[rnw]: https://arxiv.org/abs/2511.18578v1
[naf]: https://arxiv.org/abs/2606.27100
[upadhyay]: https://arxiv.org/abs/2611.12141v1
[lehwp]: https://doi.org/10.3386/w2533
[kl]: https://web.mit.edu/Alo/www/Papers/august07.pdf
[dghzwp]: https://efmaefm.org/0EFMAMEETINGS/EFMA%20ANNUAL%20MEETINGS/2011-Braga/papers/0259_update.pdf
[nagelwp]: https://doi.org/10.3386/w17653
[ms]: https://openaccess.city.ac.uk/id/eprint/31278/1/MS_short_term_mom_v27.pdf
[mg]: https://ideas.repec.org/a/bla/jfinan/v54y1999i4p1249-1290.html
[martineaupre]: https://osf.io/z7k3p
[csss]: https://doi.org/10.2469/faj.v65.n4.3
[fl]: https://doi.org/10.3386/w13090
[blmtwp]: https://www.gsb.stanford.edu/faculty-research/working-papers/can-investors-profit-prophets-consensus-analyst-recommendations
[ahy]: https://ideas.repec.org/a/eee/jfinec/v119y2016i2p371-398.html
[ct]: https://dash.harvard.edu/bitstream/handle/1/2622619/Campbell_Predicting.pdf
[wg]: https://doi.org/10.1093/rfs/hhm014
[gkx]: https://doi.org/10.1093/rfs/hhaa009
[dmwp]: https://doi.org/10.3386/w20439
[acm]: https://doi.org/10.1287/mnsc.2022.4449
