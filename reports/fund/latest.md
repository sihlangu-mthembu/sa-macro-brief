# Demo Balanced Fund (Reg 28): November 2026

*Data to 2026-12-08 · AI (openai/gpt-oss-120b via Groq), checked by code · run 20261208T102201Z · code 04fbaa9*

**Demo Balanced Fund outperformed its benchmark in November 2026.**

- In November 2026 the fund returned 0.71% versus the benchmark 0.53%, delivering an active return of +0.18 percentage points.
- In the year to date the fund returned 1.70% versus the benchmark -0.16%, delivering an active return of +1.86 percentage points.
- In November 2026 SA bonds added +0.15 percentage points (allocation +0.03, selection +0.13) and SA equity added +0.08 percentage points (allocation -0.04, selection +0.13), while SA property contributed +0.09 percentage points through selection.
- In November 2026 Commodities detracted -0.12 percentage points through allocation and Offshore equity detracted -0.02 percentage points through selection.
- The 1‑year annualised tracking error was 3.28% and the 1‑year maximum drawdown was -7.04%; all Regulation 28 and mandate limits were within their prescribed ranges (PASS).

| Period | Fund | Benchmark | Active |
|---|---|---|---|
| MTD | 0.22% | 0.47% | -0.25% |
| QTD | 0.09% | 0.14% | -0.05% |
| YTD | 1.92% | 0.31% | +1.61% |
| 1 year | 3.34% | 2.01% | +1.33% |
| Since inception | 28.08% | 24.31% | +3.77% |

| Control | Status |
|---|---|
| Missing prices filled with last good price | WARN |
| Bad ticks removed | WARN |
| Stale prices (more than 3 days unchanged by a fill) | PASS |
| Latest price for every holding | PASS |
| Weights sum to 100% every day | PASS |
| Daily returns reconcile to monthly holdings x weights | PASS |
| Attribution effects add up to active return | PASS |
| Extreme daily moves after cleaning | PASS |
| Linked attribution matches YTD and since-inception active return | PASS |
| Time-weighted return with flows equals the performance table | PASS |
| Fund value rolls forward: opening + gain + flows = closing | PASS |
| Units x unit price = fund value | PASS |
| Modified Dietz close to the daily time-weighted return | WARN |
| Controls catch planted errors (canaries) | PASS |

| Limit | Exposure | Limit | Status |
|---|---|---|---|
| Offshore assets | 26.52% | 45% | PASS |
| Equities (SA + offshore) | 66.97% | 75% | PASS |
| Property | 4.96% | 25% | PASS |
| Commodities | 3.11% | 10% | PASS |
| Offshore assets (fund mandate) | 26.52% | 28% | PASS |
| SA equity (fund mandate) | 40.44% | 35% | PASS |
| Cash (fund mandate) | 5.00% | 2% | PASS |
| Fund of funds: largest single underlying portfolio | 26.52% | 75% | PASS |
| Fund of funds: number of underlying portfolios | 7 | 2 | PASS |

| Return with flows | Time-weighted (daily) | Time-weighted (Modified Dietz) | Money-weighted (IRR) |
|---|---|---|---|
| YTD | 1.92% | 1.94% | 1.81% |
| Since inception | 28.08% | 28.38% | 27.84% |

Review queue: 7 items for an analyst

| # | Priority | Area | Item | Why |
|---|---|---|---|---|
| 1 | Medium | Flows | +25.0m on 2025-04-03 | Large flow |
| 2 | Medium | Flows | -15.0m on 2025-11-03 | Large flow |
| 3 | Medium | Flows | +10.0m on 2026-06-01 | Large flow |
| 4 | Medium | Prices | STX40 on 2025-04-25 | Bad tick removed |
| 5 | Low | Attribution | Linking method matters (Since inception) | Carino, Menchero and GRAP differ by more than 0.05% for 2 asset classes |
| 6 | Low | Compliance | Offshore assets (fund mandate) | Breached during the period (not on the valuation date) |
| 7 | Low | Flows | Modified Dietz, 2025-04 | Approximation drifts from the daily return |

Illustration only; not investment advice.