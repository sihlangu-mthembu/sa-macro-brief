# Demo Balanced Fund (Reg 28): November 2026

*Data to 2026-12-29 · AI (openai/gpt-oss-120b via Groq), checked by code · run 20261229T125928Z · code 6f98061*

**Demo Balanced Fund outperformed its benchmark in November and year‑to‑date.**

- In November 2026 the fund returned 0.71% versus the benchmark 0.53%, delivering an active return of +0.18 percentage points.
- Year to date the fund returned 1.70% against a benchmark of -0.16%, generating an active return of +1.86 percentage points.
- In November 2026 SA bonds added +0.15 percentage points (allocation +0.03, selection +0.13) and SA equity added +0.08 percentage points (allocation -0.04, selection +0.13) while Commodities detracted -0.12 percentage points (allocation -0.12) and Offshore equity detracted -0.02 percentage points (allocation +0.01, selection -0.02).
- Year to date SA equity added +1.03 percentage points (allocation +0.30, selection +0.83), SA bonds added +0.53 percentage points (allocation +0.04, selection +0.54) and Offshore equity added +0.66 percentage points (allocation +0.50, selection +0.14) while Commodities detracted -0.35 percentage points and SA property detracted -0.02 percentage points.
- Tracking error (1 year, annualised) was 3.26% and maximum drawdown (1 year) was -7.04%.
- All Regulation 28 and mandate limits were within bounds, with exposures passing their respective limits.

| Period | Fund | Benchmark | Active |
|---|---|---|---|
| MTD | 2.66% | 2.56% | +0.11% |
| QTD | 2.53% | 2.22% | +0.31% |
| YTD | 4.41% | 2.40% | +2.01% |
| 1 year | 4.45% | 2.37% | +2.08% |
| Since inception | 31.20% | 26.89% | +4.32% |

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
| Offshore assets | 27.21% | 45% | PASS |
| Equities (SA + offshore) | 67.27% | 75% | PASS |
| Property | 4.98% | 25% | PASS |
| Commodities | 2.96% | 10% | PASS |
| Offshore assets (fund mandate) | 27.21% | 28% | PASS |
| SA equity (fund mandate) | 40.06% | 35% | PASS |
| Cash (fund mandate) | 4.90% | 2% | PASS |
| Fund of funds: largest single underlying portfolio | 27.21% | 75% | PASS |
| Fund of funds: number of underlying portfolios | 7 | 2 | PASS |

| Return with flows | Time-weighted (daily) | Time-weighted (Modified Dietz) | Money-weighted (IRR) |
|---|---|---|---|
| YTD | 4.41% | 4.42% | 4.46% |
| Since inception | 31.20% | 31.52% | 31.25% |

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