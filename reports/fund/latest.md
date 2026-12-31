# Demo Balanced Fund (Reg 28): November 2026

*Data to 2026-12-31 · AI (openai/gpt-oss-120b via Groq), checked by code · run 20261231T124028Z · code 7501e81*

**Demo Balanced Fund outperformed its benchmark in November and YTD.**

- In November 2026 the fund returned 0.71% versus the benchmark 0.53%, delivering an active return of +0.18 percentage points.
- Year to date the fund returned 1.70% versus the benchmark -0.16%, delivering an active return of +1.86 percentage points.
- In November 2026 SA bonds added +0.15 percentage points (allocation +0.03, selection +0.13) and SA equity added +0.08 (allocation -0.04, selection +0.13) while Commodities detracted -0.12 and Offshore equity detracted -0.02 percentage points.
- Year to date SA equity added +1.03 (allocation +0.30, selection +0.83), SA bonds added +0.53 (allocation +0.04, selection +0.54) and Offshore equity added +0.66 (allocation +0.50, selection +0.14) while Commodities detracted -0.35 and SA property detracted -0.02 percentage points.
- Tracking error (1‑year annualised) is 3.26% and maximum drawdown (1‑year) is -7.04%; all Regulation 28 and mandate limits are within bounds (PASS).

| Period | Fund | Benchmark | Active |
|---|---|---|---|
| MTD | 2.16% | 2.00% | +0.16% |
| QTD | 2.03% | 1.67% | +0.36% |
| YTD | 3.89% | 1.84% | +2.05% |
| 1 year | 3.14% | 1.14% | +2.00% |
| Since inception | 30.56% | 26.20% | +4.36% |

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
| Large moves confirmed before release | PASS |
| Prices are fresh (valuation date close to the run date) | PASS |
| Trading calendar complete | PASS |
| No duplicate prices | PASS |
| Reference data valid (weights, classes, limits) | PASS |
| Linked attribution matches YTD and since-inception active return | PASS |
| Time-weighted return with flows equals the performance table | PASS |
| Fund value rolls forward: opening + gain + flows = closing | PASS |
| Units x unit price = fund value | PASS |
| Modified Dietz close to the daily time-weighted return | WARN |
| Controls catch planted errors (canaries) | PASS |
| Published months unchanged (no restatement) | PASS |

| Limit | Exposure | Limit | Status |
|---|---|---|---|
| Offshore assets | 27.30% | 45% | PASS |
| Equities (SA + offshore) | 67.24% | 75% | PASS |
| Property | 5.00% | 25% | PASS |
| Commodities | 3.00% | 10% | PASS |
| Offshore assets (fund mandate) | 27.30% | 28% | PASS |
| SA equity (fund mandate) | 39.94% | 35% | PASS |
| Cash (fund mandate) | 4.92% | 2% | PASS |
| Fund of funds: largest single underlying portfolio | 27.30% | 75% | PASS |
| Fund of funds: number of underlying portfolios | 7 | 2 | PASS |

| Return with flows | Time-weighted (daily) | Time-weighted (Modified Dietz) | Money-weighted (IRR) |
|---|---|---|---|
| YTD | 3.89% | 3.90% | 3.90% |
| Since inception | 30.56% | 30.86% | 30.50% |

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