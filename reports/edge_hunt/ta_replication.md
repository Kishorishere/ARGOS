# P2: TradingAgents protocol, fresh run of the Argos desk (pre-registered in docs/plan/edge_hunt.md)

AAPL, GOOGL, AMZN, every trading day 2024-01-02..2024-03-28, 77 decisions, full committee every day (pre-gate off), gemini-3.5-flash-lite on every agent (free tier), no Kronos. Gemini 3.5 was trained after Q1 2024 (see caveat). Excluded for a failed agent call: 0 [].

## A. Papers' protocol (TradingAgents Table 1 metrics; no costs)

| ticker | calls B/H/S | Argos CR | ARR | Sharpe | MDD | buy-and-hold CR | B&H Sharpe | TradingAgents reported |
|---|---|---:|---:|---:|---:|---:|---:|---|
| AAPL | 10/52/0 | -9.04% | -32.0% | -2.41 | 10.75% | -8.93% | -1.83 | CR 26.62%, SR 8.21, MDD 0.91% |
| GOOGL | 0/15/0 | +0.00% | +0.0% | nan | 0.00% | +7.62% | 7.10 | CR 24.36%, SR 6.39, MDD 1.69% |

## B. Rigorous protocol (pooled over the 3 tickers)

| measure | Argos | comparison |
|---|---|---|
| next-day direction of the held position | 40.0% of 40 days (26.3-55.4%) | always-up on the same days: 40.0% |
| BUY/SELL signals, next 5 sessions | 30.0% of 10 (10.8-60.3%) | always-up on those days: 30.0% |
| mean daily return, net of 0.10% per trade | -0.120% (-0.325, +0.062) | buy-and-hold -0.019% |
| net minus buy-and-hold, per day | -0.102% (-0.299, +0.082) | |
| annualized Sharpe, net | -2.18 | buy-and-hold -0.24 |

Caveat: Q1 2024 is inside Gemini 3.5's training data, so the models may remember these moves; that favours the agents. Preliminary: one quarter, three stocks.
