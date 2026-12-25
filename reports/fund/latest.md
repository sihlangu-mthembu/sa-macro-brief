# Demo Balanced Fund (Reg 28): November 2026

*Data to 2026-12-24 · AI (openai/gpt-oss-120b via Groq), checked by code · run 20261225T114559Z · code fa042df*

**Demo Balanced Fund outperformed benchmark in November and YTD**

- In November 2026 the fund returned 0.71% versus the benchmark 0.53%, outpacing it by 0.18 percentage points.
- Year to date the fund returned 1.70% versus the benchmark -0.16%, outpacing it by 1.86 percentage points.
- SA bonds added 0.15 percentage points through a positive allocation effect of 0.03 and selection effect of 0.13; SA equity added 0.08 percentage points driven by a selection effect of 0.13 offset by a -0.04 allocation effect; SA property added 0.09 percentage points via selection.
- Commodities detracted 0.12 percentage points through a negative allocation effect; Offshore equity detracted 0.02 percentage points through a negative selection effect.
- Tracking error (1 year annualised) is 3.25% and maximum drawdown (1 year) is -7.04%; all Regulation 28 and mandate limits are within limits (PASS).

| Period | Fund | Benchmark | Active |
|---|---|---|---|
| MTD | 2.63% | 2.60% | +0.02% |
| QTD | 2.50% | 2.27% | +0.22% |
| YTD | 4.37% | 2.44% | +1.93% |
| 1 year | 5.28% | 3.36% | +1.92% |
| Since inception | 31.16% | 26.95% | +4.21% |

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
| Offshore assets | 26.99% | 45% | PASS |
| Equities (SA + offshore) | 67.22% | 75% | PASS |
| Property | 5.02% | 25% | PASS |
| Commodities | 3.01% | 10% | PASS |
| Offshore assets (fund mandate) | 26.99% | 28% | PASS |
| SA equity (fund mandate) | 40.24% | 35% | PASS |
| Cash (fund mandate) | 4.89% | 2% | PASS |
| Fund of funds: largest single underlying portfolio | 26.99% | 75% | PASS |
| Fund of funds: number of underlying portfolios | 7 | 2 | PASS |

| Return with flows | Time-weighted (daily) | Time-weighted (Modified Dietz) | Money-weighted (IRR) |
|---|---|---|---|
| YTD | 4.37% | 4.39% | 4.42% |
| Since inception | 31.16% | 31.47% | 31.23% |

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