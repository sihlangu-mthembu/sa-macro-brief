# Demo Balanced Fund (Reg 28): November 2026

*Data to 2026-12-17 · AI (openai/gpt-oss-120b via Groq), checked by code · run 20261217T151150Z · code 6bf99ce*

**Demo Balanced Fund outperformed its benchmark in November and year‑to‑date.**

- In November 2026 the fund returned 0.71% versus the benchmark’s 0.53%, delivering an active return of +0.18 percentage points.
- Year to date the fund returned 1.70% against a benchmark decline of -0.16%, giving an active return of +1.86 percentage points.
- In November 2026 SA bonds added +0.15 percentage points (allocation +0.03, selection +0.13), SA equity added +0.08 percentage points (allocation -0.04, selection +0.13) and SA property added +0.09 percentage points through selection.
- Commodities detracted -0.12 percentage points via allocation and offshore equity detracted -0.02 percentage points despite a +0.01 allocation effect, due to a -0.02 selection effect.
- The 1‑year annualised tracking error is 3.25% and the maximum drawdown over the same period is -7.04%.
- All Regulation 28 and mandate exposures are within limits, with the highest being offshore assets at 26.97% of the 27.0% maximum.

| Period | Fund | Benchmark | Active |
|---|---|---|---|
| MTD | -0.39% | -0.66% | +0.27% |
| QTD | -0.52% | -0.98% | +0.46% |
| YTD | 1.30% | -0.81% | +2.11% |
| 1 year | 2.92% | 0.83% | +2.09% |
| Since inception | 27.30% | 22.91% | +4.39% |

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
| Offshore assets | 26.68% | 45% | PASS |
| Equities (SA + offshore) | 66.44% | 75% | PASS |
| Property | 4.99% | 25% | PASS |
| Commodities | 3.11% | 10% | PASS |
| Offshore assets (fund mandate) | 26.68% | 28% | PASS |
| SA equity (fund mandate) | 39.76% | 35% | PASS |
| Cash (fund mandate) | 5.03% | 2% | PASS |
| Fund of funds: largest single underlying portfolio | 26.68% | 75% | PASS |
| Fund of funds: number of underlying portfolios | 7 | 2 | PASS |

| Return with flows | Time-weighted (daily) | Time-weighted (Modified Dietz) | Money-weighted (IRR) |
|---|---|---|---|
| YTD | 1.30% | 1.32% | 1.14% |
| Since inception | 27.30% | 27.60% | 26.90% |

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