# Demo Balanced Fund (Reg 28): November 2026

*Data to 2026-12-18 · AI (openai/gpt-oss-120b via Groq), checked by code · run 20261218T104537Z · code 1ae1492*

**Demo Balanced Fund outperformed its benchmark in November and YTD.**

- In November 2026 the fund returned 0.71% versus the benchmark 0.53%, outpacing it by 0.18 percentage points.
- Year to date the fund returned 1.70% versus the benchmark -0.16%, outpacing it by 1.86 percentage points.
- South African bonds added 0.15 percentage points through both allocation (+0.03) and selection (+0.13) and South African equity added 0.08 points despite a -0.04 allocation, driven by a +0.13 selection effect; South African property contributed +0.09 points via selection.
- Offshore equity detracted 0.02 points as a -0.02 selection effect outweighed a +0.01 allocation effect, and commodities detracted 0.12 points through a negative allocation effect.
- The 1‑year annualised tracking error was 3.25% and the 1‑year maximum drawdown was -7.04%. All Regulation 28 and mandate limits are within their prescribed ranges.

| Period | Fund | Benchmark | Active |
|---|---|---|---|
| MTD | 0.37% | 0.03% | +0.34% |
| QTD | 0.24% | -0.30% | +0.54% |
| YTD | 2.07% | -0.13% | +2.20% |
| 1 year | 3.07% | 0.98% | +2.10% |
| Since inception | 28.27% | 23.76% | +4.51% |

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
| Offshore assets | 26.84% | 45% | PASS |
| Equities (SA + offshore) | 66.62% | 75% | PASS |
| Property | 4.97% | 25% | PASS |
| Commodities | 3.07% | 10% | PASS |
| Offshore assets (fund mandate) | 26.84% | 28% | PASS |
| SA equity (fund mandate) | 39.78% | 35% | PASS |
| Cash (fund mandate) | 5.00% | 2% | PASS |
| Fund of funds: largest single underlying portfolio | 26.84% | 75% | PASS |
| Fund of funds: number of underlying portfolios | 7 | 2 | PASS |

| Return with flows | Time-weighted (daily) | Time-weighted (Modified Dietz) | Money-weighted (IRR) |
|---|---|---|---|
| YTD | 2.07% | 2.09% | 1.97% |
| Since inception | 28.27% | 28.58% | 27.99% |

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