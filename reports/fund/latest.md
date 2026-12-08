# Demo Balanced Fund (Reg 28): November 2026

*Data to 2026-12-08 · AI (openai/gpt-oss-120b via Groq), checked by code · run 20261208T100217Z · code 73fca32*

**Demo Balanced Fund outperformed its benchmark in November 2026 and YTD.**

- In November 2026 the fund returned 0.71% versus the benchmark 0.53%, giving an active return of +0.18 percentage points.
- Year to date the fund returned 1.70% versus the benchmark -0.16%, giving an active return of +1.86 percentage points.
- Commodities detracted in November 2026 with a total contribution of -0.12 percentage points from allocation effects, and offshore equity detracted with a total contribution of -0.02 percentage points driven by selection effects.
- SA bonds added +0.15 percentage points through both allocation (+0.03) and selection (+0.13) effects, while SA equity added +0.08 percentage points (allocation -0.04, selection +0.13) and SA property added +0.09 percentage points via selection.
- Tracking error (1 year annualised) was 3.27% and maximum drawdown (1 year) was -7.04%; all Regulation 28 and mandate limits are within limits (PASS).

| Period | Fund | Benchmark | Active |
|---|---|---|---|
| MTD | 0.30% | 0.51% | -0.21% |
| QTD | 0.18% | 0.19% | -0.01% |
| YTD | 2.01% | 0.36% | +1.65% |
| 1 year | 3.42% | 2.05% | +1.37% |
| Since inception | 28.19% | 24.36% | +3.83% |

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
| Offshore assets | 26.50% | 45% | PASS |
| Equities (SA + offshore) | 67.00% | 75% | PASS |
| Property | 4.93% | 25% | PASS |
| Commodities | 3.12% | 10% | PASS |
| Offshore assets (fund mandate) | 26.50% | 28% | PASS |
| SA equity (fund mandate) | 40.50% | 35% | PASS |
| Cash (fund mandate) | 4.99% | 2% | PASS |

| Return with flows | Time-weighted (daily) | Time-weighted (Modified Dietz) | Money-weighted (IRR) |
|---|---|---|---|
| YTD | 2.01% | 2.02% | 1.90% |
| Since inception | 28.19% | 28.49% | 27.96% |

Review queue: 7 items for an analyst

| # | Priority | Area | Item | Why |
|---|---|---|---|---|
| 1 | Medium | Flows | +25.0m on 2025-04-03 | Large flow |
| 2 | Medium | Flows | -15.0m on 2025-11-03 | Large flow |
| 3 | Medium | Flows | +10.0m on 2026-06-01 | Large flow |
| 4 | Medium | Prices | STX40 on 2025-04-25 | Bad tick removed |
| 5 | Low | Attribution | Linking method matters (Since inception) | Carino, Menchero and GRAP differ by more than 0.05% for 1 asset class |
| 6 | Low | Compliance | Offshore assets (fund mandate) | Breached during the period (not on the valuation date) |
| 7 | Low | Flows | Modified Dietz, 2025-04 | Approximation drifts from the daily return |

Illustration only; not investment advice.