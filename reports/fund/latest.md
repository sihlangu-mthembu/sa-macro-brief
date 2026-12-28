# Demo Balanced Fund (Reg 28): November 2026

*Data to 2026-12-28 · AI (openai/gpt-oss-120b via Groq), checked by code · run 20261228T133810Z · code da7a283*

**Demo Balanced Fund outperformed its benchmark in November and year‑to‑date.**

- In November 2026 the fund returned 0.71% versus the benchmark 0.53%, delivering an active return of +0.18 percentage points.
- Year to date the fund returned 1.70% versus the benchmark -0.16%, delivering an active return of +1.86 percentage points.
- In November 2026 SA bonds added +0.15 percentage points (allocation +0.03, selection +0.13), SA equity added +0.08 percentage points (allocation -0.04, selection +0.13) and SA property added +0.09 percentage points through selection.
- Commodities detracted -0.12 percentage points via allocation and offshore equity detracted -0.02 percentage points despite a +0.01 allocation effect, due to a -0.02 selection effect.
- The 1‑year annualised tracking error was 3.25% and the maximum drawdown over the same period was -7.04%; all Regulation 28 and mandate limits remain within their thresholds.

| Period | Fund | Benchmark | Active |
|---|---|---|---|
| MTD | 3.16% | 3.14% | +0.02% |
| QTD | 3.03% | 2.81% | +0.22% |
| YTD | 4.91% | 2.98% | +1.93% |
| 1 year | 5.62% | 3.60% | +2.02% |
| Since inception | 31.84% | 27.61% | +4.23% |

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
| Offshore assets | 27.82% | 45% | PASS |
| Equities (SA + offshore) | 67.39% | 75% | PASS |
| Property | 4.99% | 25% | PASS |
| Commodities | 2.96% | 10% | PASS |
| Offshore assets (fund mandate) | 27.82% | 28% | WARN |
| SA equity (fund mandate) | 39.57% | 35% | PASS |
| Cash (fund mandate) | 4.87% | 2% | PASS |
| Fund of funds: largest single underlying portfolio | 27.82% | 75% | PASS |
| Fund of funds: number of underlying portfolios | 7 | 2 | PASS |

| Return with flows | Time-weighted (daily) | Time-weighted (Modified Dietz) | Money-weighted (IRR) |
|---|---|---|---|
| YTD | 4.91% | 4.93% | 5.00% |
| Since inception | 31.84% | 32.15% | 31.98% |

Review queue: 8 items for an analyst

| # | Priority | Area | Item | Why |
|---|---|---|---|---|
| 1 | Medium | Compliance | Offshore assets (fund mandate) | WARN on the valuation date |
| 2 | Medium | Flows | +25.0m on 2025-04-03 | Large flow |
| 3 | Medium | Flows | -15.0m on 2025-11-03 | Large flow |
| 4 | Medium | Flows | +10.0m on 2026-06-01 | Large flow |
| 5 | Medium | Prices | STX40 on 2025-04-25 | Bad tick removed |
| 6 | Low | Attribution | Linking method matters (Since inception) | Carino, Menchero and GRAP differ by more than 0.05% for 2 asset classes |
| 7 | Low | Compliance | Offshore assets (fund mandate) | Breached during the period (not on the valuation date) |
| 8 | Low | Flows | Modified Dietz, 2025-04 | Approximation drifts from the daily return |

Illustration only; not investment advice.