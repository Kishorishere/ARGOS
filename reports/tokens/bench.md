# Token bench — input tokens per convened decision (zero-spend)

Generated 2026-12-07T05:17:52+00:00 · tickers KO, ORCL, TSLA · dates 2026-10-15, 2026-11-05, 2026-11-20 · n = 9 decisions per arm.
Chars per token: 3.047 (median over single-call agents in pre-change live journals, n = 14).

| | before | after | after, repeat live run |
|---|---:|---:|---:|
| LLM calls / decision | 8 | 6 | 4 |
| input tokens / decision (est.) | 20,809 | 12,154 | 9,812 |
| · bear | 5,284 | 3,353 | 3,353 |
| · bull | 4,830 | 2,899 | 2,899 |
| · fundamentals | 686 | 686 | 0 |
| · judge | 775 | 775 | 775 |
| · portfolio_manager | 2,862 | 2,785 | 2,785 |
| · risk_manager | 1,806 | 0 | 0 |
| · sentiment | 2,331 | 1,655 | 0 |
| · technicals | 2,236 | 0 | 0 |

Input-token reduction: **41.6%** for a fresh decision, **52.8%** for a repeat live run on unchanged evidence.

Output caps per agent (tokens): edge_gate 768, fundamentals 1024, sentiment 1024, technicals 1024, exit_manager 1024, bull 1536, bear 1536, judge 1024, risk_manager 1024, portfolio_manager 1536, brief 768, explain 768

Caveats:
- Input tokens are chars ÷ calibrated chars-per-token, not provider counts.
- Outputs are canned (~80 words) in every arm, so downstream prompts that embed earlier outputs (bear sees bull, PM sees all) are shorter than with real, longer LLM answers — the 'before' arm is therefore an UNDERestimate of the old cost.
- Output tokens (incl. Gemini thinking) are not measured here; they are bounded by the per-agent caps and must be measured on a live run.
- Pre-gate disabled: this is the cost of a convened decision; skipped days cost 0.
