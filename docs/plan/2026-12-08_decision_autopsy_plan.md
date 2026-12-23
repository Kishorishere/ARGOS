# Decision autopsy: why Argos says HOLD when the stock moves, and the plan to fix and measure it

Written 2026-12-08, about one week before the final defence. Scope: the 212 baseline journals in
`logs/decisions/nasdaq_focus/{NVDA,TSLA,ORCL,KO}` (weekly, 2024-01-02 → 2024-12-31,
argos `55e0a05`, openai/gpt-4o agents and gpt-4o-mini judge). Prices come from `data/cache/ohlcv/*_2026-12-04.pkl`.
All numbers below come from zero-token analysis of the journals. The trace scripts are in the session scratchpad;
Phase 1 step 1 commits them as `scripts/decision_forensics.py`.

---

## Part A: What the journals show (the "why")

### A0. What the "82 % / 84 % directional accuracy" in `argos_nasdaq_report.html` measures

The report's figure is **final-decision sign accuracy at h = 5 on BUY days only** (HOLD excluded). It is not a Kronos number.

| ticker | BUYs right on sign | 95 % CI | always-up on all 53 weeks | one-sided p vs always-up | BUYs that reached +5 % |
|---|---:|---:|---:|---:|---:|
| NVDA | 14/17 = 82 % | 57–96 % | 62 % | 0.07 | 7/17 |
| KO | 8/10 = 80 % (report: 9/11, includes the one SELL) | 44–97 % | 49 % | 0.05 | **0/10** |

It covers 32 % (NVDA) and 19 % (KO) of weeks. It counts +0.1 % as a win. Its CI includes the always-up base rate
on NVDA. Under the desk metric (Part B) these same decisions score 52 % at 1 week, against 56 % for always-HOLD.

### A1. 90 % of HOLDs come from one hidden switch: the risk LLM sets size to 0 without vetoing

| HOLD source | count | share of 178 HOLDs |
|---|---:|---:|
| Formal risk veto (rule-majority) | 16 | 9 % |
| **No veto, but risk LLM set `max_position_size = 0.0`** | **161** | **90 %** |
| PM chose HOLD with room to buy | 1 | 1 % |

- The rule-majority veto (`_finalize` in `argos/nodes/risk_manager.py`) was built to stop "one grumpy
  LLM = no trade". A zero size cap gets around it: the PM prompt says "you CANNOT exceed max_position_size",
  so a zero cap forces HOLD. The PM's own dissent notes say so: *"max position size 0.0 … acts as a de
  facto veto, despite no explicit veto being issued."*
- The risk prompt at `55e0a05` (`prompts/risk_manager.md`, rule 5) tells it to *"Be conservative. The
  cost of a false positive (bad trade) is higher than a false negative (missed trade)."* This rule is the
  asymmetry behind the failure you described: missed 5 % weeks are free and a bad trade is expensive, so the
  safe answer is always 0.
- Rate of zero size cap: TSLA 98 %, ORCL 89 %, KO 79 %, NVDA 68 %.
- **NVDA:** the judge picked bull **53/53**, the fundamentals analyst said bullish 53/53 and the risk manager
  never formally vetoed, yet 36/53 decisions were HOLD. Of the 19 NVDA weeks that gained ≥ 5 %, 11 were HOLD, and in **all 11 the risk cap was 0**.

### A2. What drives the zero size cap: a negatively biased Kronos number and bearish technicals

| condition | P(risk cap = 0) |
|---|---:|
| Kronos predicted move < 0 | **93 %** (113/122) |
| Kronos predicted move > 0 | 75 % |
| Technicals = bearish | **93 %** |
| Technicals = bullish | 38 % |
| Bear confidence ≥ bull confidence | **100 %** |

- **Kronos as deployed is a coin flip with a down-bias.** It used 64-bar (about 3-month) context, 5 samples and a
  10-bar path. Its sign accuracy is **47 %** at 5 days and **47 %** at 20 days (n = 194). Mean predicted move:
  NVDA −3.9 %, TSLA −5.1 %, ORCL −2.4 %, in a year when all three rose. It predicted −23 % for NVDA on
  2024-02-27 (the realized move was +9 % in 5 days). `kronos_client.py` itself notes that the magnitude is "empirically off
  by 5-14x". The risk LLM still quoted those raw −20 % figures as its main reason for a zero cap.
- **The technicals analyst reads "overbought" as "bearish".** It said bearish on 66–77 % of dates for
  NVDA/TSLA/ORCL in a rising year, usually citing RSI > 70 or Stoch > 90 *during a confirmed uptrend*. That is a
  mean-reversion reading applied in a momentum regime.
- **Open question for you:** the "90 % directional accuracy from Kronos at long horizons" is **not** in these
  journals: 1-month expected-return sign accuracy is 56 % and the 1-month ensemble is 52 %. Where was the 90 % measured (context length, horizon, tickers, dates)? Phase 2 has to reconcile this.


### A2b. Root cause of the Kronos bear bias: it reverts to the mean of its input window (measured 2026-12-08, 0 LLM tokens)

Live Kronos-small on Colab, `/forecast_paths` with 30 seeded paths and h = 5. 3 tickers × 7 dates of 2024, plus synthetic series.

- The predicted 5-day move is driven by *how far the last close sits above the mean of the context window*.
  The correlation is **−0.79 at 64 bars and −0.94 at 256 bars** (slope −0.18 and −0.36 % of predicted move per 1 % of gap).
- **Synthetic pure uptrend** (+0.4 %/day): Kronos predicts −0.4 % with 64 bars and **−8.4 % with 256 bars, P(up) = 0.00**.
  A pure downtrend gives **+17.3 %**. A flat random walk that ended low gives +4.0 % with P(up) = 1.00.
- On real data the sign accuracy is 43 % (64 bars) and **24–29 % (256 bars)**. Mean predicted move: −3 % (64 bars) and −10 % (256 bars), against +1.9 %
  realized. NVDA 2024-06-18 at 256 bars: predicted −46.9 %, realized −6.8 %.
- `amount = 0` (what Argos sends) versus `amount = volume × price` changes nothing material.
- **Consequence:** on any trending stock Kronos systematically predicts a reversal. Through the risk manager that becomes the size-0 cap
  (A1/A2). Raising the context to 256/512, as proposed in F5, would make this **worse**. F5 is replaced by Day-2 grid D2.

**D2 (Day 2, 0 tokens):** model {small, base} × context {32, 64, 128, 256} × treatment {raw, gap-debiased (slope fitted on
2023 only, walk-forward), vol-only (path dispersion re-centred at zero drift)}. Score with the Part-B zone metrics on 2024 dev dates.
Kronos stays in the desk only in the form that beats always-HOLD on zone accuracy. If no form does, that is a reportable negative result.

### A3. Two of the three analysts have no data in backtests

- Fundamentals and sentiment prompts say "Search for…", but no search or grounding runs (errata #1). GPT-4o
  answers from memory. Results: KO fundamentals neutral 52/53, ORCL 45/53, TSLA 49/53. NVDA is bullish 53/53, quoting
  stale or wrong figures (e.g. "$7.19B revenue" on 2024-05-14, a 2022 number).
- On NVDA this is also **look-ahead risk**: the model knows NVDA was the 2024 winner. The only upstream
  signal with precision above the base rate ("fundamentals bullish", 30 % vs 19 %) is that NVDA effect.

### A4. When it does BUY, the position is too small to matter

- The PM proposed a mean size of 0.33. The Kelly sizer replaced it with a **median of 0.31 % of equity** (conviction
  multiplier ≈ 0.35 × quarter-Kelly). This is why Argos returned +2 % on NVDA while buy-and-hold returned +179 %. Even a
  correct call cannot show up in PnL, so the decision metric and the PnL metric must be reported separately.

### A5. First-pass metric (superseded by Part B)

Thresholds: 1d ±2 %, 1w ±5 %, 1m ±10 %, 1y ±15 %. Long-only entry mode: BUY is correct iff the move ≥ +θ;
HOLD is correct iff the move < +θ.

| horizon | Argos | always-HOLD | always-BUY | UP-moves captured by a BUY | BUY precision |
|---|---:|---:|---:|---:|---:|
| 1 day (2 %) | 74.1 % | **83.5 %** | 16.5 % | 7/35 | 7/33 |
| 1 week (5 %) | 71.2 % | **80.7 %** | 19.3 % | 7/41 | 7/33 |
| 1 month (10 %) | 67.5 % | **75.0 %** | 25.0 % | 9/53 | 9/33 |
| 1 year (15 %) | 26.4 % | 21.7 % | **78.3 %** | 22/166 | 22/33 |

**Warning about the 85 % target:** ~70 % of weeks are FLAT under ±5 % (KO: 52 of 53). An
always-HOLD bot already scores 80.7 % at 1 week, so tuning prompts "until accuracy > 85 %" will converge on a system
that never trades and fails the trader. The target has to be stated as metrics that a do-nothing
policy cannot reach (Part B).

### A6. No single upstream signal turns ≥ 5 % weeks into good BUYs

Acting directly on each signal (zero tokens, same 212 dates; base rate of a ≥ 5 % week = 19.3 %):

| policy | BUYs | UP captured (5d) | precision (5d) |
|---|---:|---:|---:|
| Argos actual | 33 | 7/41 | 21 % |
| judge = bull | 117 | 26/41 | 22 % |
| bull − bear ≥ 0.2 | 45 | 14/41 | 31 % |
| fundamentals bullish (≈ NVDA memory) | 66 | 20/41 | 30 % |
| Kronos move > 0 | 72 | 14/41 | 19 % |
| ensemble 1w p_up > 0.6 | 88 | 17/41 | 19 % |
| technicals bullish | 32 | 3/41 | 9 % |

**Reading:** there are two problems, and fixing only one is not enough.
1. **The decision layer throws information away**: the zero size cap and the asymmetric risk prompt. Fixing it raises UP-capture
   (e.g. 7/41 → ~14–26/41).
2. **The information layer carries little signal at these thresholds**: Kronos at 64 bars, analysts without data, and technicals
   biased bearish. Precision stays near the base rate until the inputs improve.

The defence story is this diagnosis plus a measured before/after on the desk metric in Part B.

---

## Part B: Desk evaluation spec (3-band, situational)

### B1. Bands per horizon
Each horizon *h* has a **HOLD band** ±b_h and a **critical move** ±c_h (b_h < c_h). The realized return r_h falls in one of five
zones:

| zone | condition | correct call |
|---|---|---|
| UP | r ≥ +c | **BUY** |
| GRAY+ | +b ≤ r < +c | see B2 |
| FLAT | −b < r < +b | **HOLD** |
| GRAY− | −c < r ≤ −b | see B2 |
| DOWN | r ≤ −c | **SELL** |

Return is close-to-close from the decision close. **Path rule (desk realism):** for BUY/SELL, the trade is also
graded through the horizon by daily high and low. Hitting the stop (the opposite critical level, or the profile stop) before the
target is a failure even if the close at h lands in the right zone. The labeler records both a *close-only* and a *path*
label, and both are reported.

### B2. Gray zone (≈ 30 % of observations): **decided: soft** (2026-12-08)
Scoring is **soft**. HOLD is acceptable, a trade in the right direction is acceptable (it made money but missed the target),
and a trade in the wrong direction is a failure. Also reported: gray excluded, and gray strict (HOLD only).

### B3. Metrics, per ticker × horizon, always next to always-HOLD / always-BUY / always-SELL / random-at-same-mix
1. **3-class accuracy** under B2.
2. **3×3 confusion matrix** (call × zone) with **per-zone recall** (UP-capture, DOWN-capture, FLAT-respect) and **macro-F1**.
   Macro-F1 is the headline, because a majority-class policy cannot score well on it.
3. **Costly errors**, counted separately: *wrong-way* trades (BUY → DOWN, SELL → UP) and *missed big moves* (HOLD → UP/DOWN).
   The first is the trader's worst outcome.
4. **Coverage–accuracy curve** on the PM's stated probability (selective prediction): accuracy when acting only on the top-k %.
   The "85 %" target is read as accuracy at a stated coverage, with a bootstrap CI.
5. **Calibration** of the PM's per-zone probabilities (Brier, reliability diagram).
6. **Trade PnL per decision** (unit size, after 0.10 % round-trip cost), kept separate from the NAV/Kelly figure.

**Current system (212 journals, SELL was forbidden at that time):**

| horizon (b / c) | Argos, gray soft | always-HOLD | Argos, gray excluded | always-HOLD |
|---|---:|---:|---:|---:|
| 1d (0.8 / 2) | 64.6 % | 67.9 % | 51.4 % | 53.4 % |
| 1w (2 / 5) | 65.1 % | 69.8 % | 52.1 % | 55.6 % |
| 1m (4 / 10) | 61.3 % | 65.1 % | 48.0 % | 50.0 % |
| 1y (8 / 15) | 28.3 % | 21.7 % | 20.5 % | 12.6 % |

This is the "before" row: under every scoring variant it is below always-HOLD at 1d, 1w and 1m.

### B4. Default band matrix (researched; used for backtests, overridable)

| horizon | HOLD band ±b | critical ±c | basis |
|---|---:|---:|---|
| 1 day | 0.8 % | 2 % | Day-trader targets cluster at 0.5–2 %/day. SPY median \|r\| is 0.5 % and QQQ 0.7 %. |
| 1 week (5 bars) | 2 % | 5 % | Swing targets of 3–15 % over 2–10 days, with "take half at +5 %" a common rule. SPY median \|r\| 1.2 %, QQQ 1.7 %. |
| 1 month (21 bars) | 4 % | 10 % | Position-trading targets of 6–20 %. SPY median \|r\| 2.8 %, QQQ 3.8 %. |
| 1 year (252 bars) | 8 % | 15 % | Your table: 8–12 % passive, 12–20 % skilled active. SPY median \|r\| 16 %. |

b ≈ 0.4 × c at every horizon. That ratio keeps the FLAT zone near "noise" for an index-like name.

**Fixed-% bands do not mean the same thing for every ticker** (2015–2026, share of 1-week windows):

| ticker | FLAT (±2 %) | UP (≥ +5 %) | DOWN (≤ −5 %) |
|---|---:|---:|---:|
| KO | 68 % | 2 % | 2 % |
| SPY | 73 % | 2 % | 2 % |
| ORCL | 48 % | 10 % | 9 % |
| NVDA | 28 % | 24 % | 15 % |
| TSLA | 23 % | 25 % | 21 % |

A real desk sizes targets to the instrument (ATR or volatility multiples, as in the triple-barrier labeling of López de Prado).
**Decided (2026-12-08):** fixed % is the **primary score and trader-facing default**. A **vol-scaled mode**, c_h = k × σ_h(ticker, as-of, 60-bar)
and b_h = 0.4 × c_h with k chosen so SPY reproduces the fixed matrix, runs as a second scoring of the same decisions. That costs 0 tokens.

### B5. Trader profile: where bands live and how they are asked for
- `data/trader_profiles/<name>.json` with `{horizon: {hold_band_pct, critical_pct, stop_pct}}`, `mode: fixed | vol_scaled`,
  `updated_at`, and `source: default | trader`. A schema in `argos/schemas.py`. It is journalled into every record (`trader_profile`
  plus its hash) so any decision can be re-scored or re-run.
- **Backtest run:** the profile is fixed, chosen by a `--profile` flag (default = B4 matrix). It is never asked for, and is printed in `_print_plan()`.
- **Analyze run (live):** the trader supplies a **horizon (or target exit date)** and the expected % for it.
  - **First Analyze ever**, or no saved profile: the UI or CLI shows the default matrix and asks *"What % move do you expect / need over
    this horizon?"* for the horizon(s) being analysed. The trader accepts or edits, and the answer is saved.
  - **Later Analyzes:** the saved profile is used silently. The run card shows the bands in use with an "edit targets" control.
  - **Re-ask** only when (a) the trader picks a horizon with no saved band, or (b) the profile is older than a staleness window (proposal: 30 days).
  - Touchpoints: `server/routers/analyze.py` (`AnalyzeRequest` gains `profile` / overrides), a `server/routers/settings.py` endpoint,
    a profile form in the frontend, and the `Settings` model in `argos/positions/models.py`, or a sibling model.
- **The same bands enter the decision**, so the system is told what it is graded on (Part C, F3).

---

## Part C: Making it decide like a desk (fixes, each an ablation arm)

| id | change | where |
|---|---|---|
| F0 | **SELL is a first-class entry action** (decided: SELL when flat = **open a short**, sized, stop above). Entry mode stops forbidding SELL. Manage mode keeps HOLD/SELL. | `portfolio_manager.py` intent block, `schemas.FinalDecision`, `simulate.py` (short PnL) |
| F1 | **No hidden veto**: risk `max_position_size = 0` without a veto counts as a veto vote and goes through the rule majority. Otherwise the size is floored. | `risk_manager._finalize` |
| F2 | The risk prompt's "FP costlier than FN" rule is replaced by the profile's explicit costs (wrong-way > missed big move > gray miss). | `prompts/risk_manager.md` (llm arm) |
| F3 | **The PM is given the bands and asked for zone probabilities**: P(UP), P(FLAT), P(DOWN) per requested horizon. Action = arg-max subject to a cost rule (trade only if P(target zone) − P(opposite zone) clears the profile threshold). The probabilities are journalled and scored for calibration. | `prompts/portfolio_manager.md`, `schemas.FinalDecision` |
| F4 | No LLM sees raw Kronos `predicted_move_pct`. They get **Kronos P(UP/FLAT/DOWN zone)**, counted from sample paths against the profile bands. | `technicals.py`, debate, risk, PM builders |
| F5 | Kronos: context 64 → 256/512, samples 5 → 30. Zone probabilities from the paths. | `KRONOS_CONTEXT_BARS`, `KRONOS_UNCERTAINTY_SAMPLES`, `kronos_client.py` |
| F6 | Technicals: overbought in a confirmed uptrend is a momentum signal, not a bearish one (regime-conditional). Mirror rule for oversold in downtrends. | `technicals_rules.py` |
| F7 | Fundamentals from as-of EDGAR XBRL (`argos/fundamentals/us_xbrl.py`). Sentiment is *unavailable* in backtests unless a dated news source exists. No answering from model memory. | analysts |
| F8 | **Horizon desks**: see Part C2. | graph, prompts, journal, evaluator |

### C2. Horizon desks: one shared data pass, separate reasoning per horizon (decided 2026-12-08)

Each horizon is driven by different things. A 1-day move is news, flow and the gap. A 1-year move is earnings, cash flow, valuation and
dividends. So each horizon gets its **own analysis**. The **data** is fetched once, because fetching the same filings four
times adds cost without adding information.

```
                 ┌─ shared data layer (once per ticker-date, mostly 0 tokens) ─────────────────────┐
                 │ OHLCV + indicators (1d/1w/1m timeframes) · Kronos sample paths (1/5/21 bars)  │
                 │ as-of XBRL fundamentals · dated news/events · earnings & ex-div calendar     │
                 │ regime/breadth · trader profile (bands for each horizon)                      │
                 └───────────────────────────────────────────────────────────────────────────────┘
                        │                │                 │                  │
                  1-day desk        1-week desk       1-month desk       1-year desk
                  (only run if the trader/backtest requests that horizon)
```

Each desk has its own **evidence brief**, which decides what is admitted and in what priority. It also has its own bull/bear debate and PM.
The judge is optional per desk, and risk rules are checked against that desk's stop and hold period.

| desk | primary evidence | secondary | excluded or down-weighted | Kronos |
|---|---|---|---|---|
| 1 day | news/events of the last 24–48 h, overnight gap, 1-bar Kronos, intraday-range ATR, short momentum (RSI-2/5) | earnings or macro print *tomorrow* | fundamentals, valuation | P(zone) at 1 bar |
| 1 week | daily technicals, catalysts inside 5 sessions (earnings, ex-div, guidance), sector/regime | news of the last week, Kronos 5-bar | multi-year valuation | P(zone) at 5 bars |
| 1 month | trend and momentum (weekly timeframe), earnings inside the window, revisions, sector rotation | Kronos 21-bar, breadth | single-day news | P(zone) at 21 bars |
| 1 year | as-of fundamentals: revenue/EPS growth, margins, FCF, valuation vs history, dividend policy, balance sheet, macro regime | long-term trend (SMA200, 52-wk) | daily technicals, daily news | **not used** (no validated 252-bar Kronos) |

- The analysts stop issuing a single "bullish/bearish" verdict. They return **dated, horizon-tagged evidence** (facts and numbers
  with a source and as-of date), and each desk weighs it. This removes the generic "fundamentals bullish 53/53" call that
  meant nothing for a 1-week trade.
- The desk output per horizon has the action (BUY/HOLD/SELL), P(UP), P(FLAT), P(DOWN) against that horizon's bands, the expected % move,
  the stop, the target, and the evidence it relied on. It is presented as: *"1 week: expected +3.1 % (band ±2 / critical ±5); P(UP) 0.41 · P(FLAT) 0.38 ·
  P(DOWN) 0.21 → HOLD"*.
- **Analyze run:** the trader picks the horizon, or a target exit date that is mapped to the nearest horizon, and only that desk runs.
  The "all horizons" view is optional and runs all four desks over the same shared data.
- **Backtest:** each desk is its own arm, scored only on its own bands. Cadence: 1d and 1w desks on weekly-sampled dates. 1m desk
  on weekly dates (overlapping windows, so CIs use block bootstrap). **1y desk:** overlapping 252-bar windows give about 2 independent years
  in 2024–2025, so it is reported **descriptively only**, with no accuracy claim at this sample size.
- **Cost:** the shared layer is about 0–2 LLM calls (evidence extraction). Each desk is about 3 calls (bull, bear, PM). One horizon is about the same as today;
  all four horizons are about 2.5–3× today.

The 2024 baseline journals were produced with gpt-4o. All new arms use the **cheaper pinned model**, so a
**re-baseline arm** (the `55e0a05` prompts, run with the cheap model) is required. Otherwise a model change confounds every comparison.

---

## Part D: Schedule (defence ≈ 2026-12-15)

**Day 1 (12-09), 0 LLM tokens.**
1. `scripts/decision_forensics.py` plus `argos/eval/desk_metric.py`: the zone labeler (close and path), the B3 metrics, bootstrap CIs, and
   McNemar tests for paired arms (reuse `compare_debate_arms.py`). Output `reports/autopsy/`.
2. Trader-profile schema, loader and default file. Journal the profile.
3. Zero-token arms on the 212 journals: F1 (rule part), F6 (rules re-run on journalled snapshots), and the vol-scaled re-score.
4. Add a direct `openai` provider to `model_router.py` (HEAD has only OpenAI-compatible providers). Pin the snapshot ID. Run one smoke call.

**Day 2 (12-10), Colab, 0 LLM tokens.**
5. Kronos-only walk-forward on the 4 tickers, daily, 2023-06 → 2025-11, context {64, 256, 512} × samples {5, 30}. Score the B3 metrics on
   Kronos zone probabilities. This decides F4/F5. Run `curl $KRONOS_ENDPOINT_URL/health` first.

**Day 2–3 (12-10/11), horizon desks.** Evidence-brief builder per horizon, horizon-tagged analyst output schema, desk prompts, and graph routing by requested horizon. Unit tests with stub LLMs.

**Day 3 (12-11), replay on dev (2024 dates).**
6. `scripts/replay_decision.py`: reuse the journalled analysts, debate and judge, and re-run **risk + PM** only. Arms:
   `rebaseline-cheap` · `F0+F1` · `F0+F1+F2+F3` · `+F4`. This isolates the decision-layer fixes. The horizon desks need fresh
   evidence, so they are tested in the fresh runs: **1w desk first** (the user's example, and the most zone variety), then 1d, then 1m. Pinned model, cache off, prompts journalled, budget stop.
7. Analyze-flow profile prompt (B5): backend and UI form.

**Day 4 (12-12), lock.** Choose the arm on dev and write the choice and its reason here **before** any test run.

**Days 4–5 (12-12/13), held-out test, fresh full pipeline.** 2025 weekly dates (after the pinned model's training cutoff;
verify for the exact snapshot). 1 ticker × 10 dates per chunk, order TSLA → ORCL → KO → NVDA, locked arm vs re-baseline,
paired dates. Kronos health is checked before each chunk.

**Day 6 (12-14), write-up.** Figures: the HOLD-attribution waterfall, the confusion matrices before and after, the coverage–accuracy curve,
and the per-ticker band feasibility table. Every number is reported as it comes out, including negatives.

---

## Part E: Budget
- **Model:** the cheaper OpenAI tier (proposal: `gpt-4o-mini`, pinned snapshot). Its training cutoff is earlier than the 2024 dev dates, which
  also reduces memory leakage on dev. Verify that the snapshot is still served on the key on Day 1.
- **Cap:** `DAILY_TOKEN_BUDGET=2000000`, with `PER_DECISION_TOKEN_CAP` set from the measured median × 1.5 after the first chunk.
- **Planned use** (estimates; `_print_plan()` prints the real ones before each run):

| step | ≈ tokens | days |
|---|---:|---|
| Replay, 4 arms × 212 decisions × ~8k | ~6.8M | Day 3–4 (2M/day → spread over 3–4 days, or 2 tickers first) |
| Fresh test, 1w desk: 2 arms × 4 tickers × 20 dates × ~13k | ~2.1M | Days 4–5 |
| Fresh test, 1d + 1m desks: locked arm × 4 tickers × 10 dates × ~8k × 2 | ~0.6M | Day 5 |

The 2M/day cap binds the replay. Order of work: dev replay on TSLA + NVDA first (the most UP/DOWN zones), then ORCL + KO.

---

## Part F: Kronos hosting (decided 2026-12-08: Colab + ngrok static domain)

The local machine is ruled out (memory limits). Setup:
- **Colab:** `Kronos_Colab_Server.ipynb` cell 6 connects ngrok on the static domain stored in the Colab secret `NGROK_DOMAIN`.
  The URL is the same in every session, so `.env` `KRONOS_ENDPOINT_URL=https://<domain>` is set once.
- **Client:** `kronos_client` sends `ngrok-skip-browser-warning`.
- **Runner:** `run_nasdaq_backtest.py` never silently stubs forecasts.
  - It does a fresh health check at start and before every date. If Kronos is down it prints a `KRONOS DOWN` banner and exits with code **75**.
  - If the tunnel dies mid-decision, the record goes to `<ticker>/_aborted/` (kept for audit, not in the journal) and the run exits 75.
  - Resume = the same command; finished dates are skipped.
  - `--allow-kronos-stub` is the explicit opt-out, used for the kronos_stub ablation arm only.
- **Workflow:** on exit 75, Claude reports it. The user re-runs the notebook and Claude re-runs the command.
- Still planned for Day 2: a `/forecast_paths` endpoint (N seeded sample paths in one request) plus batch precompute into
  `data/cache/kronos/`, so 30-sample forecasts don't need 30 round trips over ngrok.

---

## Part G: Session plan for 2026-12-08 (≈4–5 h of Colab, Kronos-base on CPU)

**Decided:** Kronos-**base** (≈102M, the largest public Kronos) on a Colab **CPU** runtime (`Kronos_Colab_CPU.ipynb`, port 8765
inside the VM, same ngrok domain). Kronos-base runs are their own arm: nothing is mixed with the Kronos-small journals.
The CPU timing from notebook cell 8 sets the sizes below.

Kronos is one serialized resource, so jobs that use it run **one at a time, in this order**:

| # | job | Kronos load | LLM tokens (Luna) | output |
|---|---|---|---|---|
| K1 | Desk baseline (HEAD) on RKLB, weekly 2026-06-01 → 2026-11-23 (~26 dates, after Luna's cutoff), pre-gate off | 5 short calls/decision | ~26 × 15k ≈ 0.4M | `logs/decisions/rklb_luna_head_kbase/` |
| K2 | Kronos-base grid on RKLB, weekly 2024-12 → 2026-11 (~100 dates), contexts 64 and 256 | 200 × 30-path requests | 0 | `logs/kronos_grid/RKLB/*Kronos-base*` |
| K3 | Same grid, contexts 32 / 128 / 512 | 300 requests | 0 | same |
| K4 | SMCI (mirror case: net down-trend) grid, context 64 | ~100 requests | 0 | `logs/kronos_grid/SMCI/` |

In parallel, with no Kronos needed:
- **C1.** Decision-layer fixes as switchable arms, each with tests:
  - F0: SELL from flat = short
  - F1: no hidden size-0 veto
  - F3: bands and zone probabilities in the PM
  - F4: Kronos zone probabilities instead of the raw move
- **C2.** `scripts/replay_decision.py` re-runs risk + PM on the K1 journals for each arm (evidence held fixed). About 2 calls × 26 × 3 arms ≈ 0.5M tokens.
- **C3.** Forensics and the Kronos-grid report after every job.

Estimated LLM spend today ≈ 1M tokens, under the 2M/day cap.

---

## Part H: Pre-registered candidate for out-of-sample testing (locked 2026-12-08, before any SMCI data)

Chosen on RKLB (26 weekly dates, 2026-06-01 → 2026-11-23, Kronos-base CPU, gpt-6-luna,
`reports/replay_decision/rklb_kbase/summary.md`) as the arm with the fewest wrong-way trades:

**F013** = `PM_ACTIONS=long_short` + `RISK_VETO_SCOPE=hard` + `PM_BANDS=default_swing` + `PM_DECISION_RULE=zone_bayes`

RKLB, in-sample, 1w: 62% soft accuracy vs 42% original (paired +5/−0, exact McNemar p=0.06), always-SELL 58%.
That is 1 of 18 arm×horizon comparisons, so it is suggestive only.

**SMCI test protocol (fixed in advance):**
- Desk run: `PREGATE_ENABLED=0`, weekly, 2026-06-01 → 2026-08-24 (13 dates), then 2026-08-31 → 2026-11-23 if the first chunk is clean.
- Replay arms L0 (legacy re-sample) and F013 only. Secondary arms (F0, F01, F013h) are reported as exploratory.
- Primary metric: 1w soft accuracy, F013 vs original, paired exact McNemar. Also reported:
  - wrong-way trades,
  - UP and DOWN capture,
  - always-HOLD/BUY/SELL on the same dates.
- Every outcome is reported, including a null or negative one.

### Part H outcome (2026-12-08)
- **Pre-registered F013 on SMCI, 1w:** 27% vs 27% original (+2/−2, p=1.0). It did not replicate.
- **Cause:** RISK_VETO_SCOPE=hard promoted the earnings-inside-20-session-hold warning to a hard veto (8 of 13 SMCI chunk-1 dates).
- **Exploratory, new hypothesis to confirm on a third stock:** F013h-llm, i.e. F013 + `RISK_HOLD=horizon`, with the PM's own action rather than zone_bayes.
- Pooled result: `reports/autopsy/two_stock_pooled.md`.

---

## Part I: Pre-registration for the third stock (locked 2026-12-08, before any CRWD decision was run)

**Ticker: CRWD.**
- Chosen from a price-only screen (`yfinance`, 2026-06-01 → 2026-11-23, weekly):
  - 10 weeks ≥ +5%, 10 weeks ≤ −5%, 1 flat; net +7%; weekly SD 9.5%.
  - The most balanced high-volatility name screened.
- RKLB and SMCI both fell in this window, so a bearish-only policy could tie always-SELL there. On CRWD it cannot.
- No agent output was looked at in the selection.

**Hypothesis arm `F3h`:**
`PM_ACTIONS=long_short` + `RISK_VETO_SCOPE=hard` + `RISK_HOLD=horizon` + `PM_BANDS=default_swing` + `PM_DECISION_RULE=llm`.
This is the exploratory "F013h-llm" from RKLB+SMCI, now run as an arm whose final action is the PM's own.

**Protocol:**
- Desk run: `PREGATE_ENABLED=0`, weekly, 2026-06-01 → 2026-08-24, then 2026-08-31 → 2026-11-23 if clean.
- Same code and config as the RKLB/SMCI runs (Kronos-base, gpt-6-luna, `FUND_YOY_EXPLICIT` off).
- Replay arms: L0 (re-sample), **F3h (primary)**, F013h (secondary).

**Primary test:** 1w soft accuracy, F3h vs the original journals, paired exact McNemar, α = 0.05.

**Secondary tests, reported whatever their outcome:**
- (a) F3h vs always-SELL and vs always-BUY on the same dates.
- (b) UP capture and DOWN capture separately.
- (c) Wrong-way trades.

**Success** = F3h beats the original (primary) **and** beats the better of always-BUY/always-SELL at 1w. Anything less is reported as such.

### Part I interim outcome: CRWD chunk 1 (n=13), 2026-12-08. NEGATIVE.
**1w (6 UP, 5 DOWN):**

| policy | soft acc | wrong-way trades | note |
|---|---:|---:|---|
| F3h (hypothesis) | 8% | 3 | sold 4 times: 3 into UP weeks (+5.2%, +5.6%, +12.5%), 1 into a FLAT week; no correct trade |
| original | 15% | 1 | |
| always-BUY | 54% | | |
| always-SELL | 38% | | |

- Primary test: F3h vs original, +0/−1, p=1.0. The success criterion fails on both counts.
- Interpretation, to be confirmed with chunk 2 (n=26 per protocol): on RKLB/SMCI the decision-layer fixes looked good because they release a bearish lean that matched a falling window. On a balanced stock the same lean shorts rallies. The fixes are directionally neutral plumbing; the direction comes from upstream, and upstream is bearish regardless of what the stock does.
- Report: `reports/replay_decision/crwd_kbase/summary.md`.

## Part J: Brain v2 pre-registration (locked 2026-12-11, before any Brain v2 decision was run)

**Why.** Brain forensics on the 65 dev decisions (`reports/autopsy/brain_forensics/summary.md`), all preliminary:
- sentiment matched the PAST week 83% and the NEXT week 37%;
- fundamentals had a filing inside the 1w look-back on 12% of decisions;
- with balanced evidence the bear won 94%, because the bull and bear prompts lower confidence under different conditions;
- the Kronos direction score saturates at a 2% forecast (86% of decisions), and every forecast is labelled "WIDE uncertainty";
- Kronos read against the stock's own volatility: |z| < 0.25 hit 44% (n=18), |z| >= 0.25 hit about 64% (n=47).

**Switches** (argos/desk_arms.py; defaults are legacy; tests in tests/test_brain_arms.py):
- `BRAIN_KRONOS=tier`: z = Kronos 5-day forecast / the stock's 60-session 5-day sd. Below 0.25 → ignore, below 0.75 → hint, else strong. The tier text replaces the raw block for the debaters and the PM. The cuts were set on dev dates only.
- `BRAIN_FUND=horizon_gate`: below a 63-day horizon, fundamentals abstain without an LLM call unless a 10-Q/10-K was filed within ceil(h×7/5) calendar days. The debaters do not see the numbers.
- `BRAIN_NEWS=priced_in`: every headline shows the stock's move since publication, plus a priced-in rule.
- `DEBATE_PROMPT_SET=symmetric`: the existing A3 template; the bull still speaks first.

**Arms**, on NEW dates only: CRWD 2026-08-31 → 11-23 (13) and AMZN 2026-06-01 → 11-23 (26), n = 39.
- `L`: legacy desk journals.
- `F3h`: decision layer only. Replay of the risk manager and PM on the L journals, with PM_ACTIONS=long_short, RISK_VETO_SCOPE=hard, RISK_HOLD=horizon, PM_BANDS=default_swing, PM_DECISION_RULE=llm.
- `B2` (primary): the full desk run live with all four brain switches plus the F3h decision layer. Kronos-base is the same seeded endpoint as L, so the forecasts should be identical (to be checked).
- Leave-one-out arms (B2 minus one switch) only if the budget allows. Reported either way.

**AMZN selection:** a price-only screen of 8 large caps on 2026-12-11. AMZN had 13 up and 13 down weeks, net −3%, a weekly sd of 5.8% and 11 flat weeks. Chosen because neither always-BUY nor always-SELL can win, and it is calmer than the dev stocks. No agent output was looked at.

**Primary test:** 1w soft accuracy, B2 vs F3h, paired exact McNemar, α = 0.05. This isolates the brain.

**Success** = B2 beats F3h (primary) **and** beats the best of always-BUY, always-SELL and always-HOLD on the same 39 dates.

**Secondary, reported whatever the outcome:**
- B2 vs L;
- UP capture and DOWN capture separately;
- wrong-way trades;
- bear > bull rate and corr(bull − bear gap, next 1w move);
- sentiment agreement with the past vs the next week;
- per ticker.

n = 39, so preliminary whatever the outcome. Kronos device: CUDA (the dev set ran on CPU), same model and weights.

**Part J amendment (2026-12-11, before any paired B2 decision):**
- A one-date smoke test (CRWD 2026-08-31, kept in `logs/decisions/crwd_brain_v2_smoke_livekronos/`) showed that the seeded CUDA Kronos is not deterministic: −8.73% vs −9.02% against L.
- B2 therefore runs with `KRONOS_REPLAY_ROOT`=the L journals and reuses L's exact forecast. L and B2 then differ only in the brain and decision switches.
- The smoke-test decision is excluded from scoring.

### Part J outcome (2026-12-11, n=39 new dates). NEGATIVE on the pre-registered test.

| arm | 1w soft acc |
|---|---:|
| L (legacy, holds 38/39) | 59% |
| F3h | 51% |
| **B2** | **49%** |
| always-HOLD | 59% |
| always-BUY | 33% |
| always-SELL | 38% |

- Primary test, B2 vs F3h: +4/−5, p=1.0. B2 does not beat the best baseline (always-HOLD at 59%).
- By ticker:
  - CRWD: B2 38%, F3h 31%, L 23%, always-SELL 54%.
  - AMZN: B2 54%, F3h 62%, L 77% (the calm stock rewards abstention).
- The brain switches changed behaviour but not accuracy:
  - with priced-in, sentiment abstained on all 39 dates;
  - the bull/bear gap still does not predict the next week (corr +0.08);
  - B2 traded 19 times and was wrong-way on 5.
- The dev-set "bear always wins" finding did not replicate in L on these dates (bear > bull 36%). The dev-set bear lean was regime-specific.
- Exploratory: Kronos strong-tier-only, no LLM, scored 64% (see reports/brain_v2/summary.md). It is a hypothesis for the next test.

## Part K: Kronos strong-tier rule, no LLM (pre-registered 2026-12-11, before any Part K forecast)

**Why.** Part J's exploratory finding: strong-tier Kronos was right 64% on the dev set and 64% on the 39 Part J dates; trading only on it scored 64% against 59% for always-HOLD. It was not pre-registered, so this is its test.

**Rule** (`scripts/kronos_rule_test.py`; nothing tuned since Part J):
- z = Kronos 5-day forecast ÷ the stock's 60-session 5-day sd. Cuts 0.25/0.75 as set on 2026-12-11.
- STRONG (|z| ≥ 0.75): BUY if z > 0, SELL if z < 0. Otherwise HOLD. No LLM.
- The Kronos call is the desk's own: Kronos-base, 64-bar context, 5 samples, pred_len 10, on the desk's OHLCV window.

**Tickers:** all 7 untested names from the 2026-12-11 price screen: MSFT, GOOGL, AAPL, META, COST, AVGO, NFLX. Taking all of them avoids picking. This is a mega-cap and quality-retail universe, so it says nothing about small caps.

**Dates:** weekly 2026-06-01 → 2026-11-23, 26 per ticker, n = 182.

**Primary test:**
- 1w soft accuracy (default_swing 2%/5%) of the rule vs always-HOLD, paired exact McNemar, α = 0.05.
- **Success** = p < 0.05 **and** the rule beats the best of always-HOLD/BUY/SELL.

**Secondary, reported whatever the outcome:**
- strong-tier direction hit rate (binomial vs 50%);
- the hint+strong rule;
- per ticker;
- UP/DOWN capture;
- wrong-way trades.

**Caveats fixed in advance:**
- These stocks are calmer than the dev set, so STRONG may fire rarely, and a low trade count limits power.
- CUDA Kronos is not bit-deterministic; one run per date, journalled.

### Part K outcome (2026-12-11, n=182, 7 tickers). NEGATIVE.

| policy | 1w soft acc |
|---|---:|
| strong-tier rule | 70% [63%, 77%] (21 buy / 143 hold / 18 sell) |
| always-HOLD | 76% |
| always-BUY | 29% |
| always-SELL | 34% |

- Rule vs always-HOLD: +9/−20, p=0.061. The rule is **worse** than holding.
- Strong-tier direction right 22/39 = 56%, binomial p=0.52, against 64% on the dev set and on Part J. The earlier 64% did not replicate: it was noise.
- The rule is worse than always-HOLD on every ticker except META (tie). COST: 77% vs 100% (p=0.03).
- Secondary hint+strong rule: 51%.
- Conclusion across Parts H–K: no component tested (decision layer, Brain v2, Kronos tier) shows 1-week directional skill on unseen data. On these dates the best measured policy is to abstain.

Report: `reports/kronos_rule/summary.md`.

### Part I final outcome (2026-12-11, CRWD n=26 as pre-registered). NEGATIVE.

| arm | 1w soft acc |
|---|---:|
| F3h | 19% [4–35] (0 buy / 18 hold / 8 sell; 5 wrong-way) |
| original | 19% |
| always-BUY | 50% |
| always-SELL | 46% |
| always-HOLD | 19% |

- Primary test: +1/−1, p=1.0. Both success criteria fail.
- Report: `reports/replay_decision/crwd_kbase/summary.md`.

**Erratum to the Part K rationale:**
- On the dev set the STRONG tier (|z| ≥ 0.75) was right 57% (8/14), not 64%. The 64% was the hint-or-strong rate (|z| ≥ 0.25, n=47).
- The Part J strong-tier rate was 64% (9/14).
- The rule and test were unaffected; only the motivating number was misquoted.

## Part L: Kronos rank information, confirmatory test (pre-registered 2026-12-11, before any Part L forecast)

**Why.** Parts I–K scored Kronos only through a thresholded rule against always-HOLD accuracy. An exploratory look at the continuous forecast (`scripts/diagnostics/kronos_ic.py`, `reports/signal_census/kronos_ic.md`, written after Part K failed) found that on the 286 forecasts already journalled (11 tickers, weekly 2026-06-01 → 2026-11-23):
- pooled Spearman rank correlation of the 5-day forecast with the realised 5-bar return: +0.238, 95% CI [+0.081, +0.377] with dates resampled;
- positive in 10 of 11 tickers, +0.200 on the Part K tickers alone, +0.227 after removing ticker and date means;
- top forecast quintile: mean next-week return +2.81%, bottom four quintiles all negative.

This was not pre-registered and comes from one 26-week window in which the 11 tickers fell 10.8% on average. It is a lead, not a result. This part is its test.

**Forecasts** (`scripts/kronos_rule_test.py --log kronos_rank --by-date`, zero LLM tokens): the desk's own Kronos call, unchanged since Part K (Kronos-base, 64-bar context, 5 samples, pred_len 10, the desk's OHLCV window, `swing_horizon_pct` = the 5-day forecast).

**Tickers (24).**
- The 11 already forecast: MSFT, GOOGL, AAPL, META, COST, AVGO, NFLX, SMCI, RKLB, CRWD, AMZN.
- 13 new, taken by rule so nothing is picked: the first 13 S&P 100 constituents in the alphabetical Wikipedia list fetched 2026-12-11 (`data/cache/signal_panel/universe_raw.json`) that were never run through Argos or Kronos, have no `.` or `-` in the symbol and have at least 400 daily bars before 2025-09-01: ABBV, ABT, ACN, ADBE, AMAT, AMD, AMGN, AMT, ANET, AXP, BA, BAC, BKNG.

**Dates.**
- **W2 (primary): weekly 2025-09-01 → 2026-05-25, 39 dates × 24 tickers = 936 forecasts.** All dates are after the public release of the Kronos weights (August 2025). SPY rose 19.5% over W2 and the 11 old tickers rose 34.6% on average, so W2 is the opposite regime to the window that produced the lead.
- W1-new (secondary): weekly 2026-06-01 → 2026-11-23 for the 13 new tickers, 338 forecasts. Same window as the lead, unseen tickers.

**Primary test (W2, all 24 tickers).** Pooled Spearman rank correlation between the Kronos 5-day forecast (%) and the realised 5-bar close-to-close return (%). 95% CI from 2,000 resamples of whole dates (seed 0), so stocks in the same week stay together.
- **Success = the lower CI bound is above 0.**

**Secondary, reported whatever the outcome:**
1. Mean per-date cross-sectional rank IC with a t-test across dates.
2. Rank correlation after removing ticker and date means.
3. Next-week return by forecast quintile (z = forecast ÷ the stock's 60-session 5-day sd); top minus bottom quintile with a date-resampled CI.
4. A fixed directional rule: long if z ≥ +0.5, short if z ≤ −0.5 (round numbers near the 20th/80th percentiles of the exploratory set, −0.56/+0.46; fixed now). Direction hit rate against 50% and mean signed return per trade, date-resampled CI.
5. Weekly books: sign book and top-third/bottom-third, mean and t across weeks.
6. Kronos against simple reversal features on the same rows (−RSI14, −z20, −distance from the 64-bar mean, −5-day return): each one's rank correlation, the partial rank correlation of Kronos given all four, and of each given Kronos.
7. Old 11 tickers and new 13 separately; W1-new on its own.
8. Rank correlation with the 21-bar return.
9. Desk metric for continuity: soft accuracy of rule 4 against always-HOLD. The exploratory analysis shows why this is expected to lose even with real rank information (a trade is scored correct only on a ≥ 2% move the right way; HOLD is scored correct on any move inside 5%).

**What each outcome means (fixed now).**
- Success: Kronos rank is a measured, replicated signal on two regimes. The desk is rebuilt around it (weights, evidence and scoring), and that rebuilt desk gets its own pre-registered test.
- Failure (CI includes 0): the June–November 2026 result was specific to that window. It is reported as a negative result and Kronos stays a low-weight hint.

**Caveats fixed in advance.**
- CUDA Kronos is not bit-deterministic; one run per date, journalled.
- The 24 tickers are today's large caps (survivors). This says nothing about small caps.
- W2 and W1 are adjacent 9- and 6-month windows; two regimes are not all regimes.
- No costs are charged in the rank statistics; the books in secondary 5 are reported gross and are not a trading claim.

### Part L addendum G: move-size gate with Kronos direction (exploratory, written 2026-12-11 13:02 NST with 317 of 1,274 forecasts collected, before any Part L forecast was compared with a realised return)

**Why.** Two zero-token results from the same day point at one combination:
- `reports/signal_census/ml.md`: a walk-forward model cannot call next-week direction (AUC 0.52, no better than always-up) but it can call move size (AUC 0.79 for a move beyond 5%).
- The desk metric scores HOLD correct with probability 1 − P(big move) and a trade correct only on a move of at least 2% the right way. So a trade is worth taking only where a big move is likely, and only if the direction call has skill.

**Inputs, all fixed before unblinding.**
- Move-size probabilities from `data/cache/signal_panel/ml_oos.pkl`, horizon 1w, strictly out of sample (2025 rows from a model trained through 2024, 2026 rows from a model trained through 2025): `p_up` = P(r ≥ +2%), `p_dn` = P(r ≤ −2%), `p_big` = P(|r| ≥ 5%). Joined to each forecast on the last session on or before the forecast date.
- Direction: the sign of the Kronos forecast (`swing_horizon_pct`).
- Assumed direction accuracy q = 0.55, a round number below the 58% seen on the exploratory set.

**Policy G.** Trade in Kronos's direction when q × (p_up + p_dn) > 1 − p_big, otherwise HOLD. This is the metric's own break-even: expected score of a trade against expected score of HOLD.
**Policy G+.** As G, and also |z| ≥ 0.5 (the threshold of secondary 4).

**Reported on W2 (and on W1-new separately), whatever the outcome:**
1. Desk soft accuracy of G and G+ minus always-HOLD on the same rows, 95% CI from 2,000 date resamples (seed 0).
2. Controls inside the same gate: always-BUY, always-SELL, and the model's own direction (BUY if p_up > p_dn else SELL). Kronos earns credit only if G beats all three.
3. On the trades: share of rows traded, direction right, scored correct, mean signed return (gross).

**Reading.** G above always-HOLD with the CI above 0 and above all three controls would be the first desk-metric result here that depends on a direction forecast. Anything else is a null for this combination. Either way it is exploratory: the gate model and the threshold were chosen today, on one universe of survivors.

### Part L outcome (2026-12-11, W2 n=936, 24 tickers, 39 dates). NEGATIVE.

**Primary.** Pooled rank correlation between the Kronos 5-day forecast and the realised 5-bar return on W2: **−0.051, 95% CI [−0.147, +0.052]** (2,000 date resamples, seed 0). The lower bound is not above 0. The pre-registered success criterion fails.

**Secondaries, as listed above (all W2 unless stated):**
1. Per-date cross-sectional rank IC: −0.027, t = −0.64 over 39 dates, positive on 41% of dates.
2. After removing ticker and date means: +0.012 [−0.083, +0.107].
3. Next-week return by forecast quintile, most bearish to most bullish: +1.14%, +0.82%, +0.77%, −0.22%, +0.63%. Top minus bottom: −0.56 pts [−2.48, +1.17].
4. Fixed rule (long if z ≥ +0.5, short if z ≤ −0.5): 469 trades of 936. Direction right 246/469 = 52.5% [47.6, 57.1], binomial p = 0.31. Mean signed return −0.26% per trade [−1.15, +0.53], gross. Longs 54% right (+0.75%), shorts 51% right (−0.90%).
5. Weekly books, gross: top third minus bottom third −0.76% a week (t = −1.17); sign book −0.34% (t = −1.27); holding every stock long +0.63% (t = 1.55).
6. Simple reversal features on the same rows have no rank information either (−0.057 to −0.003). Kronos correlates +0.44 to +0.68 with them. Kronos given all four: −0.053 (naive p = 0.10).
7. The 11 tickers of the exploratory set on new dates: +0.001 [−0.140, +0.135]. The 13 new tickers: −0.097 [−0.204, +0.008]. W1-new (338 forecasts, the 13 new tickers on the lead's own window, 2026-06-01 → 2026-11-23): −0.027 [−0.162, +0.098]; fixed rule direction right 81/183 = 44.3%; after removing ticker and date means +0.097 [−0.043, +0.220]. The unseen tickers show nothing on the window that produced the lead.
8. Against the 21-bar return: +0.024 [−0.071, +0.121].
9. Desk metric: the fixed rule scores 51% against 72% for always-HOLD.

**Data notes.**
- All 1,274 forecasts were collected (936 W2 + 338 W1-new) in one day over an ngrok tunnel that dropped four times; the clients were restarted or waited and resumed, and no forecast was stubbed.
- 8 of the 936 W2 forecasts (12 of all 1,274) were built from 2–4 samples because the tunnel dropped calls (the desk's own client proceeds with the samples it has). Without them: −0.050 [−0.147, +0.052], n = 928. Not pre-registered; reported for transparency.
- Kronos was bearish on 59% of W2 forecasts; SPY rose 19.5% over W2 and 50% of stock-weeks were up.

**Addendum G on W2 (exploratory). NULL.**

| policy | 1w soft acc | minus always-HOLD, pts [95% CI] | trades | direction right |
|---|---:|---|---:|---:|
| always-HOLD | 72.3% | | 0 | |
| G: Kronos sign inside the gate | 72.6% | +0.3 [−1.8, +2.5] | 89 | 47% |
| G+: also \|z\| ≥ 0.5 | 72.3% | +0.0 [−1.5, +1.4] | 46 | 41% |
| control: always-BUY inside the gate | 72.9% | +0.5 [−1.5, +2.7] | 89 | 55% |
| control: always-SELL inside the gate | 72.3% | +0.0 [−1.9, +1.9] | 89 | 45% |
| control: the model's own direction inside the gate | 73.0% | +0.6 [−1.4, +2.7] | 89 | 58% |

- G is not above always-HOLD and beats none of the three controls (G minus always-BUY −0.2 [−1.8, +1.5]; minus always-SELL +0.3 [−1.1, +1.9]; minus the model's direction −0.3 [−1.7, +1.1]).
- On W1-new (338 rows, gate open on 12%, 42 trades): G +0.0 [−3.3, +3.3], direction right 52%; G+ +0.0 [−2.4, +2.1]; always-BUY −2.4 [−5.6, +1.2]; always-SELL −0.3 [−3.6, +3.0]; the model's own direction −0.9 [−5.0, +3.3]. Null.

**Reading (as fixed in advance).** Failure: the June–November 2026 result was specific to that window. It is reported as a negative result and Kronos stays a low-weight hint. The desk is not rebuilt around Kronos.

Report: `reports/kronos_rank/summary.md`. Scoring script: `scripts/diagnostics/kronos_rank_report.py`. The wider investigation of where forward information is (move size, not direction) is in `BRAIN_V3_INVESTIGATION.md`.
