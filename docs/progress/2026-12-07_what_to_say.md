# What to say: work since the token optimisation (to 2026-12-07)

These are talking points, not a demo script. Today's token budget is used up, and nothing on screen looks different. The changes show up as numbers in reports, as corrections and as controls. Every number below comes from a file in `reports/`, so you can open it if someone asks.

---

## The 60-second version

> "Since the last update I did three things.
>
> **First, I made the system cheaper.** A full committee decision went from 8 LLM calls to 6, and to 4 on a repeat run. Input tokens fell about 42 %, an estimate on 9 decisions. Technical analysis and risk now run as deterministic rules. The LLM versions are kept as ablation arms.
>
> **Second, I changed the research question.** I stopped asking 'does it make money'. I now ask 'what does multi-agent debate actually do as a reasoning protocol'. I studied 212 debates already on disk, at zero token cost.
> - The debaters never change their minds.
> - The judge prefers whichever argument is listed first, and whichever is longer.
> - The numbers the agents cite are real, not invented.
> - No debate output predicts the stock better than simply guessing 'up'.
>
> **Third, I audited my own setup and found problems.** Some came from the way I built the experiment:
> - the bear always spoke second and could see the bull's confidence number;
> - backtests on 2024 dates were reading today's market data in the risk step;
> - fallbacks could silently mix models.
>
> I fixed all of these. I also built a replay harness that re-runs only the debate on the same evidence, with one variable changed at a time. And I wrote an errata listing 12 claims in my mid-term draft that turned out to be wrong.
>
> The first controlled experiment ran today: 8 debates, preliminary. The full set is about 5 million tokens, roughly two and a half weeks at my daily budget."

---

## 1. Token optimisation (commit `4adeb6e`)

**Say:**
- "Each decision used to make 8 LLM calls. Now it makes 6, or 4 when the evidence hasn't changed since the last run."
- "Technicals and risk are rules now. They were LLM calls that mostly restated indicators. The LLM versions stay as ablation arms, so I can still measure whether the LLM added anything."
- "I removed waste in four places:
  - I send only headlines that actually name the company.
  - I don't re-ask sentiment or fundamentals when their inputs are unchanged.
  - I compressed the evidence passed to the debaters.
  - I capped output length and Gemini 'thinking' per agent."
- "Input tokens per decision went from about 20,800 to about 12,150, a 41.6 % reduction. A repeat run on the same evidence uses about 9,800, a 52.8 % reduction."
- "Every journal now records which token configuration produced it."

**Caveat to say out loud:** "These are estimates from character counts on 9 decisions, not provider billing. Output tokens aren't in this benchmark yet." Source: `reports/tokens/bench.md`.

## 2. The "why is it moving" explainer, and a negative result (`f9a209f`, `c8c117c`)

**Say:**
- "I built a zero-token explainer. It splits a stock's move into a market part, a sector part and a stock-specific part, and shows dated headlines and earnings next to it."
- "Then I measured whether news categories explain the unusual moves. Earnings appear on 13 % of unusual stock-specific moves, against 3 % of quiet days. But company headlines appear on almost every day, so they don't tell the two apart."
- "So I dropped news categorisation. That's a negative result, and I'm reporting it as one."

## 3. The pivot: the paper is now about multi-agent debate

**Say:**
- "The interesting part of this system isn't the trading. It's the bull–bear debate and the blind judge. Trading is just a testbed where every claim gets checked against what the stock actually did."
- "The question is: does the debate persuade anyone? Is the judge fair? Are the arguments grounded in the evidence? Is it worth its tokens?"

## 4. Zero-token study of 212 debates (`ed2c099`, `a3cba58`)

Data: 212 decisions, NVDA / TSLA / ORCL / KO, every week of 2024, gpt-4o debaters and a gpt-4o-mini judge. Source: `reports/debate/summary.md`.

| Question | What to say | Number |
|---|---|---|
| Do debaters update? | "Nobody ever switches sides. The bull gets slightly more confident in round 2, the bear slightly less." | 0/212 position flips; bull +0.045, bear −0.025 |
| Is one side more confident? | "It depends on the stock. On NVDA the bull is more confident almost every time; on TSLA the bear leads. Pooled, there's no gap." | NVDA 52/53; TSLA bull ahead only 15/53; pooled gap +0.02 [−0.01, +0.05] |
| Is the judge fair? | "No. The argument listed first wins 58 % of the time when it should be 50 %. The longer argument wins 66 %." | 124/212, CI 52–65 %; 137/209, CI 59–72 % |
| Does the debate predict the stock? | "No. No debate output beats 'always guess up' at 1, 5 or 20 days. Every confidence interval crosses zero." | e.g. judge at 5 days: 58 % vs 51 %, diff +0.06 [−0.03, +0.16] |
| Is the judge calibrated? | "Its confidence is worse than a constant guess." | Brier 0.281 vs 0.244 |
| Where does HOLD come from? | "Mostly the LLM risk veto. HOLD is selective abstention, and the system abstains 84 % of the time." | 178/212 HOLD; LLM veto in 177/178 |
| Are cited numbers real? | "Yes. Under 1 % of the 3,000+ numbers per side are missing from the prompt the agent saw. The control matters: scored against another stock's prompt, 55–91 % fail, so the test has teeth." | 2/3002 bull, 0/3206 bear |
| Does high confidence pick better calls? | "No. Keeping only the most confident calls doesn't raise accuracy beyond what always-up gets on those same dates." | AURC difference CIs cross 0 |
| Does the asymmetry depend on market regime? | "No. It follows the ticker, not the regime. NVDA's bull leads in every regime. That suggests the model may know these stocks, which I test by masking the names." | NVDA +0.25 to +0.27 in all three regimes |
| How often does each agent commit? | "The final decision commits on only 16 % of days. When it does, it's right 76 % of the time, but always-up is right 74 % on those same days. So: no edge." | 26/34 vs 25/34 |

## 5. Re-judge pilot: is the judge bias real? (`24408e6`)

80 calls, Gemini judge, 16 old debates, 0 errors. Source: `reports/rejudge/pilot1.md`.

**Say:**
- "I re-asked a different judge model the same debates under controlled conditions: same order, swapped order, length-matched, and round 1 only."
- "With Gemini as the judge, the position bias disappears: the first-listed argument wins 47 %. It never picks the first slot in both orders, 0 of 16. So the bias belonged to the old judge model, not to judging in general."
- "Asking the identical question twice gives the same verdict 15 of 16 times. That's my noise floor."
- "Dropping round 2 changes 5 of 16 verdicts, well above the noise floor. So the second round matters to the judge, even though it never changes the debaters' minds."
- **Always add:** "That's a pilot with n = 16. The confidence intervals are about ±25 points."

## 6. Auditing my own experiment (`ec23aa1`)

This is the strongest part to talk about. It shows rigour, and it needs no visuals.

**Say:**
- "Before running new experiments I audited the setup, and I found things that could fake a result."
  1. "**The debate wasn't symmetric.** The bear always spoke second. It could see the bull's confidence number, but the bull never saw the bear's. Their prompts were worded differently. So my mid-term claim that the confidence gap is 'evidence-driven' wasn't established."
  2. "**Look-ahead in backtests.** For 2024 dates, the risk step read *today's* market regime, from a different market, and *today's* account. I fixed it to use only data available on that date. The damage was small: that vote was neutral every time, and the breadth vote fired once in 212 decisions. But it was wrong, so I fixed it."
  3. "**Silent model mixing.** If Gemini hit a rate limit, the call could quietly fall back to a different model. I added a pin, so an experiment arm is answered by exactly one model, and the cache now records which provider actually answered."
  4. "**Ablation switches that didn't exist.** My scripts referred to 'judge off' and 'drop one analyst' switches that were never implemented. Now they are."
- "All of this is covered by tests. Over 200 pass."

## 7. The controlled replay harness (`c236b63`)

**Say:**
- "I built a harness that replays only the debate and the judge on the exact evidence from each journal. Analysts and Kronos don't re-run, so the evidence is fixed. Only the protocol changes."
- "Each experiment arm changes one thing:
  - A0: the old protocol on the new model;
  - A1: the bear speaks first;
  - A2: the opponent's confidence is hidden;
  - A3: symmetric prompts;
  - A4: company names and dates masked, to test whether the model recognises the stock."
- "All arms run on the same dates, so they're compared pair by pair."
- "The old prompts are pinned byte-for-byte by a test, so the baseline can't drift."

## 8. Errata for the mid-term draft (`docs/paper/ERRATA_midterm.md`)

**Say:** "I listed 12 statements in my mid-term draft that later evidence contradicts. The most important:
- the data was produced by gpt-4o, not Gemini as the draft says;
- after fixing a bug in the baseline script, Argos has **no** Sharpe advantage over buy-and-hold;
- the 'evidence-driven asymmetry' claim isn't established;
- leave-one-analyst-out was announced but never run.

I kept the draft unchanged as the record of what I submitted, and I'm correcting it openly."

## 9. First controlled result: A3, symmetric prompts (`cb815ee`)

8 debates, 80k tokens, one model, 0 errors, cost within 1 % of the estimate. Source: `reports/experiments/orig_vs_A3_pilot.md`.

**Say:**
- "The harness works. The pilot ran clean, and its cost matched the estimate."
- "With symmetric prompts on Gemini, the bull ends up *more* confident than the bear, by about 0.2. And the 'longer argument wins' pattern flips: 1 of 7 instead of 6 of 7."
- **Must add:** "That's n = 8, and it mixes two changes, the prompt and the model. It's a working pilot, not a finding. The A0 arm, the old protocol on the new model, is what separates the two."

A1 (bear first): 1 of 8 debates done. The run was stopped because the machine ran low on memory, not because of an error. It resumes where it stopped.

---

## Things NOT to say

- ✗ "The system predicts stock moves" or "beats the market." Nothing beats always-up, and Sharpe doesn't beat buy-and-hold.
- ✗ "The bull/bear gap is evidence-driven." The protocol was asymmetric; that's what the arms test.
- ✗ "The judge is biased" with no qualifier. The *gpt-4o-mini* judge showed position bias; Gemini didn't, at pilot size.
- ✗ Any A3 number as a finding. It's preliminary, n = 8, with two changes mixed.
- ✗ "The mask removes all identifying information." It's partial: prices and dollar figures remain.
- ✗ "Saves 42 % of cost." Say "about 42 % fewer input tokens, estimated."

## Likely questions

**"Why can't you show anything new?"**
"The work this period is measurement and correction, not features. The output is reports and tests. Today's token budget went to the first controlled pilot."

**"Isn't 'no predictive skill' a failure?"**
"It's the honest baseline. The paper's claim is about how debate behaves: persuasion, judge bias, grounding, cost. It's not about returns. A clean negative result with confidence intervals is more useful than an unmeasured positive."

**"How do you know the model isn't just remembering 2024?"**
"I don't yet, and the data hints it might. The asymmetry follows the ticker in every regime. Arm A4 masks names and dates to test this. A live forward test after the model's training cutoff is the stronger control."

**"What's next and how long?"**
"Pilots for the remaining arms (A0, A1, A2, A4), plus re-judging the other 196 debates. Each arm then scales to 80 debates if its pilot is clean. That's about 5.1 million tokens, roughly 17 days at 300k a day. The real bottleneck may be Gemini's free-tier rate limits: some calls needed three keys before one worked. Then the paper, `paper_debate.tex`."

## If you can show one thing

`reports/debate/summary.md`. It costs zero tokens to open, every number has n and a confidence interval, and it tells the whole descriptive story.
