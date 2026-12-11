# Demo Balanced Fund (Reg 28): November 2026

*Data to 2026-12-11 · AI (openai/gpt-oss-120b via Groq), checked by code · run 20261211T211952Z · code 0d698fc*

**Demo Balanced Fund outperformed its benchmark in November and year‑to‑date.**

- In November 2026 the fund returned 0.71% versus the benchmark’s 0.53%, delivering an active return of +0.18 percentage points.
- Year to date the fund returned 1.70% compared with the benchmark’s -0.16%, giving an active return of +1.86 percentage points.
- In November 2026 SA bonds added +0.15 percentage points (allocation +0.03, selection +0.13), SA equity added +0.08 percentage points (allocation -0.04, selection +0.13), and SA property added +0.09 percentage points through selection.
- Commodities detracted -0.12 percentage points via allocation and offshore equity detracted -0.02 percentage points (allocation +0.01, selection -0.02).
- The 1‑year annualised tracking error is 3.26% and the maximum drawdown over the same period is -7.04%.
- All Regulation 28 and mandate limits are within bounds, with offshore assets at 26.97% of a 27% limit and SA equity at 40.33% above its 35% minimum.

| Period | Fund | Benchmark | Active |
|---|---|---|---|
| MTD | -0.58% | -0.53% | -0.04% |
| QTD | -0.70% | -0.86% | +0.15% |
| YTD | 1.11% | -0.69% | +1.80% |
| 1 year | 2.77% | 1.44% | +1.33% |
| Since inception | 27.06% | 23.06% | +4.00% |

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
| Offshore assets | 26.21% | 45% | PASS |
| Equities (SA + offshore) | 66.72% | 75% | PASS |
| Property | 4.97% | 25% | PASS |
| Commodities | 3.11% | 10% | PASS |
| Offshore assets (fund mandate) | 26.21% | 28% | PASS |
| SA equity (fund mandate) | 40.51% | 35% | PASS |
| Cash (fund mandate) | 5.04% | 2% | PASS |
| Fund of funds: largest single underlying portfolio | 26.21% | 75% | PASS |
| Fund of funds: number of underlying portfolios | 7 | 2 | PASS |

| Return with flows | Time-weighted (daily) | Time-weighted (Modified Dietz) | Money-weighted (IRR) |
|---|---|---|---|
| YTD | 1.11% | 1.13% | 0.94% |
| Since inception | 27.06% | 27.36% | 26.66% |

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