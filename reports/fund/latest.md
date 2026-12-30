# Demo Balanced Fund (Reg 28): November 2026

*Data to 2026-12-30 · AI (openai/gpt-oss-120b via Groq), checked by code · run 20261230T121144Z · code d85d020*

**Demo Balanced Fund outperformed its benchmark in November 2026.**

- In November 2026 the fund returned 0.71% versus the benchmark 0.53%, delivering an active return of +0.18 percentage points.
- Year to date the fund returned 1.70% versus the benchmark -0.16%, delivering an active return of +1.86 percentage points.
- In November 2026 SA bonds added +0.15 percentage points (allocation +0.03, selection +0.13) and SA equity added +0.08 (allocation -0.04, selection +0.13) while SA property added +0.09 through selection.
- In November 2026 Commodities detracted -0.12 through allocation and Offshore equity detracted -0.02 through selection.
- The 1‑year annualised tracking error was 3.27% and the 1‑year maximum drawdown was -7.04%, with all Regulation 28 and mandate limits passing.

| Period | Fund | Benchmark | Active |
|---|---|---|---|
| MTD | 2.38% | 2.49% | -0.11% |
| QTD | 2.25% | 2.16% | +0.09% |
| YTD | 4.12% | 2.33% | +1.79% |
| 1 year | 3.78% | 1.97% | +1.81% |
| Since inception | 30.84% | 26.81% | +4.03% |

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
| Offshore assets | 27.44% | 45% | PASS |
| Equities (SA + offshore) | 67.21% | 75% | PASS |
| Property | 5.00% | 25% | PASS |
| Commodities | 2.95% | 10% | PASS |
| Offshore assets (fund mandate) | 27.44% | 28% | PASS |
| SA equity (fund mandate) | 39.77% | 35% | PASS |
| Cash (fund mandate) | 4.91% | 2% | PASS |
| Fund of funds: largest single underlying portfolio | 27.44% | 75% | PASS |
| Fund of funds: number of underlying portfolios | 7 | 2 | PASS |

| Return with flows | Time-weighted (daily) | Time-weighted (Modified Dietz) | Money-weighted (IRR) |
|---|---|---|---|
| YTD | 4.12% | 4.13% | 4.14% |
| Since inception | 30.84% | 31.15% | 30.83% |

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