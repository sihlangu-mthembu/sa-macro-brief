# Demo Balanced Fund (Reg 28): November 2026

*Data to 2026-12-23 · AI (openai/gpt-oss-120b via Groq), checked by code · run 20261223T114649Z · code 3d230a8*

**Demo Balanced Fund outperformed its benchmark in November and year‑to‑date.**

- In November 2026 the fund returned 0.71% versus 0.53% for the benchmark, outpacing it by 0.18 percentage points.
- Year to date the fund returned 1.70% compared with –0.16% for the benchmark, outpacing it by 1.86 percentage points.
- In November 2026 SA bonds added 0.15 percentage points (allocation +0.03, selection +0.13), SA equity added 0.08 points (allocation –0.04, selection +0.13) and SA property added 0.09 points through selection.
- The 1‑year annualised tracking error was 3.25% and the maximum drawdown over the same period was –7.04%.
- All Regulation 28 and mandate limits were comfortably within bounds, with the largest exposure at 27.0% offshore assets below the 28% maximum.

| Period | Fund | Benchmark | Active |
|---|---|---|---|
| MTD | 1.93% | 1.53% | +0.40% |
| QTD | 1.80% | 1.20% | +0.60% |
| YTD | 3.66% | 1.37% | +2.29% |
| 1 year | 4.59% | 2.38% | +2.21% |
| Since inception | 30.26% | 25.61% | +4.65% |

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
| Offshore assets | 27.11% | 45% | PASS |
| Equities (SA + offshore) | 67.05% | 75% | PASS |
| Property | 5.02% | 25% | PASS |
| Commodities | 2.99% | 10% | PASS |
| Offshore assets (fund mandate) | 27.11% | 28% | PASS |
| SA equity (fund mandate) | 39.94% | 35% | PASS |
| Cash (fund mandate) | 4.93% | 2% | PASS |
| Fund of funds: largest single underlying portfolio | 27.11% | 75% | PASS |
| Fund of funds: number of underlying portfolios | 7 | 2 | PASS |

| Return with flows | Time-weighted (daily) | Time-weighted (Modified Dietz) | Money-weighted (IRR) |
|---|---|---|---|
| YTD | 3.66% | 3.67% | 3.66% |
| Since inception | 30.26% | 30.57% | 30.22% |

Review queue: 8 items for an analyst

| # | Priority | Area | Item | Why |
|---|---|---|---|---|
| 1 | Medium | Commentary | Commodities detracted 0.12 points via allocation and offshore equity detracted 0.02 points | Removed by the fact-check |
| 2 | Medium | Flows | +25.0m on 2025-04-03 | Large flow |
| 3 | Medium | Flows | -15.0m on 2025-11-03 | Large flow |
| 4 | Medium | Flows | +10.0m on 2026-06-01 | Large flow |
| 5 | Medium | Prices | STX40 on 2025-04-25 | Bad tick removed |
| 6 | Low | Attribution | Linking method matters (Since inception) | Carino, Menchero and GRAP differ by more than 0.05% for 2 asset classes |
| 7 | Low | Compliance | Offshore assets (fund mandate) | Breached during the period (not on the valuation date) |
| 8 | Low | Flows | Modified Dietz, 2025-04 | Approximation drifts from the daily return |

Removed by the fact-check: 1
- ~~Commodities detracted 0.12 points via allocation and offshore equity detracted 0.02 points despite a modest allocation boost, due to a –0.02 selection effect.~~ (says offshore equity added, but it detracted)

Illustration only; not investment advice.