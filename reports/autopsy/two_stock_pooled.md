# Two-stock pooled result (RKLB + SMCI, 52 weekly decisions, 2026-06-01 → 2026-11-23)

Desk: HEAD pipeline, gpt-6-luna (reasoning low), Kronos-base, PREGATE_ENABLED=0, profile default_swing, soft gray.
Replays: risk rules + PM re-run on journalled evidence (`scripts/replay_decision.py`). F013 was pre-registered on RKLB
(docs/plan Part H); F013h was chosen after SMCI chunk 1 and is EXPLORATORY. Preliminary: n=52, two stocks, one period.

## 1d (n=52; UP 17 · GRAY+ 4 · FLAT 5 · GRAY- 3 · DOWN 23)

| policy | soft acc [95% CI] | macro-F1 | UP capture | DOWN capture | wrong-way | B/H/S | McNemar vs original (+/−, p) |
|---|---|---:|---:|---:|---:|---|---|
| original | 23 [13–35] | 0.07 | 0% | 0% | 0 | 0/52/0 | — |
| L0 | 23 [13–35] | 0.07 | 0% | 0% | 0 | 0/52/0 | +0/−0, p=1.000 |
| F013 | 33 [21–46] | 0.22 | 0% | 30% | 7 | 4/37/11 | +7/−2, p=0.180 |
| F013h | 40 [27–54] | 0.34 | 12% | 48% | 10 | 7/27/18 | +13/−4, p=0.049 |
| F013-llm | 38 [25–52] | 0.27 | 0% | 48% | 8 | 1/32/19 | +11/−3, p=0.057 |
| F013h-llm | 44 [31–58] | 0.32 | 6% | 61% | 10 | 1/24/27 | +15/−4, p=0.019 |
| always-HOLD / BUY / SELL | 23 / 40 / 50 | | | | | | |

## 1w (n=52; UP 12 · GRAY+ 6 · FLAT 6 · GRAY- 6 · DOWN 22)

| policy | soft acc [95% CI] | macro-F1 | UP capture | DOWN capture | wrong-way | B/H/S | McNemar vs original (+/−, p) |
|---|---|---:|---:|---:|---:|---|---|
| original | 35 [23–48] | 0.09 | 0% | 0% | 0 | 0/52/0 | — |
| L0 | 35 [23–48] | 0.09 | 0% | 0% | 0 | 0/52/0 | +0/−0, p=1.000 |
| F013 | 44 [33–58] | 0.27 | 8% | 27% | 5 | 4/37/11 | +7/−2, p=0.180 |
| F013h | 38 [27–52] | 0.24 | 8% | 36% | 9 | 7/27/18 | +9/−7, p=0.804 |
| F013-llm | 46 [33–60] | 0.27 | 0% | 41% | 7 | 1/32/19 | +9/−3, p=0.146 |
| F013h-llm | 56 [42–69] | 0.38 | 8% | 64% | 7 | 1/24/27 | +15/−4, p=0.019 |
| always-HOLD / BUY / SELL | 35 / 35 / 54 | | | | | | |

## 1m (n=46; UP 11 · GRAY+ 5 · FLAT 4 · GRAY- 2 · DOWN 24)

| policy | soft acc [95% CI] | macro-F1 | UP capture | DOWN capture | wrong-way | B/H/S | McNemar vs original (+/−, p) |
|---|---|---:|---:|---:|---:|---|---|
| original | 24 [13–37] | 0.06 | 0% | 0% | 0 | 0/46/0 | — |
| L0 | 24 [13–37] | 0.06 | 0% | 0% | 0 | 0/46/0 | +0/−0, p=1.000 |
| F013 | 37 [24–52] | 0.25 | 0% | 33% | 3 | 1/35/10 | +8/−2, p=0.109 |
| F013h | 43 [28–57] | 0.36 | 18% | 46% | 6 | 5/24/17 | +13/−4, p=0.049 |
| F013-llm | 33 [20–48] | 0.18 | 0% | 38% | 4 | 0/30/16 | +9/−5, p=0.424 |
| F013h-llm | 37 [24–52] | 0.23 | 9% | 50% | 8 | 1/19/26 | +13/−7, p=0.263 |
| always-HOLD / BUY / SELL | 24 / 35 / 57 | | | | | | |

## Findings (as measured; see caveats)

1. **The original desk is a constant HOLD.** It held on all 52 dates. A fresh re-sample of the same pipeline (L0) gives the same 52 HOLDs, so this is structural, not sampling noise. Its score equals always-HOLD at every horizon.
2. **Where the big moves were lost, 1 week** (`reports/autopsy/{rklb_kbase_all,smci_kbase_all}/summary.md`):
   - the PM holding with room to trade: 16 of 34,
   - risk zero-size: 10,
   - risk veto: 8.
3. **Pre-registered F013 did not replicate on SMCI** (1w: +2/−2). The "hard vetoes only" switch promoted the earnings warning, which had been one outvotable panel vote, to an automatic veto. With the 20-session planned hold, that blocked 8 of 13 SMCI dates. Pooled 1w: +7/−2, p=0.18.
4. **The exploratory F013h-llm is the best arm.** It is shorts + hard vetoes + horizon-length hold + bands, with the PM's own action.
   - Pooled 1w: 56% vs 35% original, +15/−4, exact McNemar p=0.019.
   - It was chosen after seeing SMCI and is 1 of 15 arm×horizon comparisons. Not confirmatory.
   - It roughly equals always-SELL (54%). It catches 64% of down weeks and only 8% of up weeks: in effect a bearish policy.
5. **No upstream stage shows up/down skill beyond the period's drift:**
   - debate confidence was identical on RKLB up weeks and down weeks (bull 0.29 / bear 0.56),
   - the judge never sided with the bull (0 of 52),
   - Kronos-base's 10-day moves are implausibly large (−17%..+30%),
   - sentiment was wrong more often than right when it took a side,
   - fundamentals abstained on 51 of 52 dates.
6. **Data bug found and fixed behind a switch:**
   - Signed YoY on negative values was misread. Re-sampled with the old wording, the analyst misread a narrowing loss on 3 of 23 RKLB dates; with `FUND_YOY_EXPLICIT=1` it misread 0 of 23.
   - Signals were unchanged (all neutral). Log: `logs/diagnostics/fund_yoy/rklb.jsonl`.

**Caveats:**
- n=52, two high-volatility stocks, one 6-month window that mostly went down.
- Soft gray scoring.
- No transaction costs or position P&L; desk scoring only.
