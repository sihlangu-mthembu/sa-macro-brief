# SA Macro & Markets Brief 🇿🇦

**A Python pipeline that runs itself every weekday at 06:15 (SAST) on GitHub Actions. It pulls South African and global market data, Reserve Bank indicators and business headlines, has an AI analyst write a short "what moved / so what" brief, and saves a formatted Excel workbook with live formulas and charts.**

Python · pandas · openpyxl · GitHub Actions (free, scheduled) · Groq or Gemini (free AI tier) · no servers, no paid APIs

📥 **Latest workbook:** [`reports/latest.xlsx`](reports/latest.xlsx) · 📄 **Latest brief as text:** [`reports/latest.md`](reports/latest.md) · 🗂 **Archive:** [`reports/2026/`](reports/2026/)

![The Brief sheet](docs/brief-preview.png)

## ▶ Demo video (under 1 minute, captioned, with original private school amapiano music)
[![sa-macro-brief demo video](docs/demo-poster.jpg)](docs/demo.mp4)

Click the image to play it on GitHub, or [download it](https://github.com/sihlangu-mthembu/sa-macro-brief/raw/main/docs/demo.mp4). Everything shown comes from real runs.


---

## 🆕 Fund analytics: an automated monthly fund report you can audit

A second pipeline ([`analytics/`](analytics/)) runs every weekday at 06:40 and produces a client-style report for a
demo **Regulation 28 balanced fund** built from JSE-listed ETFs (Satrix, CoreShares, NewGold) against a composite
benchmark: performance, risk, attribution, compliance, data quality and lineage, with AI-drafted commentary
that code checks sentence by sentence.

📥 **Latest report:** [`reports/fund/latest.xlsx`](reports/fund/latest.xlsx) · 📄 [`reports/fund/latest.md`](reports/fund/latest.md) · 🗃 gold tables for Power BI: [`reports/fund/data/`](reports/fund/data/)

```
Yahoo Finance (total-return closes, 11 JSE ETFs)       analytics/ingest.py
   ▼  BRONZE  raw prices as received + manifest (source, rows, SHA-256)
   ▼  SILVER  JSE calendar, bad ticks removed, gaps filled and flagged, daily returns      sql/10, 20
   ▼  GOLD    drifting daily weights, fund vs benchmark returns, monthly asset-class      sql/30-60
              returns, Brinson-Fachler attribution, performance by period, ex-post risk,
              Reg 28 + mandate compliance on every day's weights
   ▼  CONTROLS 9 data-quality checks; any FAIL stops the report going out                   sql/90
   ▼  Carino linking of attribution over YTD and since inception; lineage table             engine.py
   ▼  AI commentary (Groq / Gemini), every number and claim checked against gold            commentary.py
   ▼  Excel client report (formulas, chart, status colours) + Markdown + CSV gold tables    report.py
   ▼  Same SQL on Databricks (serverless SQL warehouse), reconciled against DuckDB           databricks.py
```

| What a performance & risk team needs | How it's done here |
|---|---|
| **Performance** | Daily returns from start-of-day weights that drift between month-start rebalances; MTD, QTD, YTD, 1 year, since inception |
| **Attribution** | Brinson-Fachler (allocation, selection, interaction) by asset class each month, linked over longer periods so effects add up exactly to the compounded active return. Carino is the headline method ([`config.py`](analytics/config.py)); Menchero and GRAP are computed beside it, and any asset class where the method changes the answer goes to the review queue ([`linking.py`](analytics/linking.py)) |
| **Returns with client flows** | The fund is valued and unitised daily with illustrative contributions and withdrawals. Time-weighted return (daily valuation, and Modified Dietz chained monthly) measures the manager; money-weighted return (IRR) measures the client's experience including timing. Months where Modified Dietz drifts from daily valuation are flagged ([`flows.py`](analytics/flows.py)) |
| **Risk** | Volatility, tracking error, information ratio, beta, 1-day 95% historical VaR, maximum drawdown |
| **Compliance** | Regulation 28 (offshore 45%, equities 75%, property 25%, commodities 10%), Board Notice 90 of 2014 fund-of-funds rules (the fund is unitised and holds CIS ETFs: at least two underlying portfolios, none above 75%) and tighter mandate limits (e.g. offshore ≤ 28%, SA equity ≥ 35%), checked daily: PASS / WARN / BREACH, plus a history of every warning and breach. Not modelled, and said so: look-through issuer limits (need the ETFs' constituents) and BN 52 (hedge funds) |
| **Data quality** | Missing and stale prices, one-day bad ticks, weights summing to 100%, daily returns reconciling to monthly holdings × weights, attribution adding up, extreme moves |
| **Lineage & audit trail** | Every gold table lists the SQL file that built it, its inputs, row count and code hash; each run records source, data SHA-256 and git commit |
| **AI with healthy scepticism** | The model only sees computed facts. Code removes any sentence whose number isn't in the data, is attached to the wrong thing (fund vs benchmark, wrong asset class), has the wrong sign, says "outperformed" when the fund lagged, or says a limit was breached when it passed. Removed lines are shown in the report with the reason |
| **A short review queue, not a haystack** | Controls clear what they can mechanically. Everything else becomes one ranked list (High / Medium / Low) on the *Review queue* sheet: what was flagged, why, the evidence, and exactly what to check. A funnel shows how many items were checked automatically against how few reach a person, so the analyst's time goes on judgement, not hunting ([`review.py`](analytics/review.py)) |
| **Checks for the checks** | Every run builds a copy of the pipeline on synthetic data with 22 errors planted on purpose (a price 100x too small, five missing days, a real 20% jump, a limit set to 10%, a BN 90 minimum the fund can't meet, a nudged attribution effect, a scaled weight, a nudged monthly return, and true and false commentary lines). Each control must catch its error or the report is not released. The first run found a blind spot: the attribution control summed the stored total instead of re-adding the three effects, so a wrong component could hide behind a right total. Fixed |
| **Audited by planting errors (8 Dec 2026)** | Returns, attribution and risk were recomputed independently in pandas and matched the SQL to about 1e-16. Then errors were planted to find ways a wrong report could still go out. Six were found and closed: a price 100x too small on the valuation date only raised a WARN (the YTD return flipped from +9.7% to -19.5% in the test); price errors lasting two days weren't removed; a feed that stopped early silently moved the valuation date back a week; a day missing for the calendar instrument vanished for every holding; duplicate prices were resolved silently; a typo in target weights was only caught indirectly. Now: errors lasting up to 3 days are removed; a move over 15% in the first or last 3 days, or over 40% on any day, blocks release until a named person approves it in [`approved_moves.csv`](analytics/approved_moves.csv); stale feeds and reference-data errors fail; calendar gaps, duplicates and restated published months are flagged ([`gates.py`](analytics/gates.py)). The commentary checker also gained period checks (a year-to-date figure can't be called "this month") and rejects numbers written in words |
| **Tested against known-good results** | [`tests/test_fund_analytics.py`](tests/test_fund_analytics.py), 36 tests: a hand-worked Brinson-Fachler example, fund returns from drifting weights, BREACH/WARN/PASS on drifted weights, the BN 90 fund-of-funds rules, all three linking methods adding up (and a hand-worked GRAP case), flows leaving the time-weighted return unchanged, money in before a fall lowering the money-weighted return, a known IRR, a hand-worked Modified Dietz, every canary caught, bad-tick cleaning, and the commentary checks. They run before every report |

**First live run (7 Dec 2026):** 5,379 prices → 18 lineage-tracked tables; the controls caught a real one-day bad tick and a missing
price in the free feed; YTD the fund returned 1.89% vs the benchmark's −0.06%; 1-year tracking error 3.3%,
information ratio 0.41; the offshore mandate limit (28%) was breached on 32 days as weights drifted between rebalances.
**On Databricks (Free Edition, serverless SQL warehouse):** the same SQL files built 17 Delta tables in
`workspace.fund_analytics` in 73 s; 175 performance, risk, monthly-return and attribution rows reconciled with the
DuckDB run to a largest difference of 6.7 × 10⁻¹⁶ ([`databricks_check.json`](reports/fund/data/databricks_check.json)).

**Why SQL in layers:** the transformations are plain SQL files that run unchanged on DuckDB (free, on GitHub Actions)
and on **Databricks** (Delta tables in Unity Catalog, run through the SQL Statement Execution API). After each
Databricks run the gold results are compared with DuckDB's to 1e-9, so moving engines can't silently change a number.

**Excel with VBA and Power Query** ([`excel/`](excel/)): [`Fund report.xlsm`](excel/Fund%20report.xlsm) adds a VBA module
([`FundReportTools.bas`](excel/FundReportTools.bas)) that re-checks the workbook before release (attribution adds up, weights
sum to 100%, no failed control, limit breaches counted), writes who checked it and when to a *Release log* sheet, and only
exports the client PDF ([sample](excel/Fund%20report%20(sample%20PDF%20export).pdf)) if today's checks passed. Five Power Query
connections load the gold tables straight from this repo. [`build-workbook.ps1`](excel/build-workbook.ps1) builds it all
through Excel's object model in one run.

**Power BI** ([`powerbi/`](powerbi/)): a Power BI project ([`Fund analytics.pbip`](powerbi/Fund%20analytics.pbip)) whose
seven Power Query tables read the same gold CSVs from this repo, with DAX measures for YTD fund, benchmark and active
return, tracking error, information ratio and limits breached. One page shows growth of R1, Brinson-Fachler attribution
by asset class, the Reg 28 limits and the data-quality controls. The project is plain text (TMSL model + report JSON),
generated by [`build_pbip.py`](powerbi/build_pbip.py), so changes show up in git diffs. Open it in Power BI Desktop and click Refresh.

![Power BI fund dashboard](docs/powerbi-dashboard.png)

*Demo fund for illustration: not a real fund, not investment advice. Cash accrues at an assumed 6.75% a year.*

## The problem
Strategy, M&A and finance teams start the day by checking the rand, the JSE, commodities, the SARB's rates and the news, across five or six sites. Each person does it by hand, the numbers end up in slides with no audit trail, and nobody keeps a history.

## What it does
```
Every weekday 06:15 SAST (GitHub Actions cron)
   │
   ├─ Yahoo Finance ── rand crosses, JSE Top 40 proxy, S&P 500, EM, gold, platinum, Brent, copper, US 10y
   ├─ ECB reference rates ── rand fallback if Yahoo fails
   ├─ SARB web API ── policy rate, prime, CPI, PPI, government bond yields, ZARONIA
   └─ News RSS ── SA economy and deals headlines from the last 36 hours, de-duplicated and tagged
   │
   ▼
Clean & compute ── drops bad price ticks; 1D / 1W / 1M / YTD / 1Y changes
   │
   ▼
AI analyst ── headline, what moved, so-what for business, what to watch (JSON)
   │            ├─ writes {{tags}}, never numbers: code checks each line, then fills the figures
   │            ├─ canaries: planted errors every run prove the checks still catch them
   │            ├─ the claim-level fact-check runs again on the filled text as a second layer
   │            └─ fallbacks: the older write-then-fact-check path, then a rule-based brief
   ▼
Excel workbook ── committed to reports/, history appended to data/history.csv
                  (optional: emailed with the .xlsx attached)
```

## What's in the workbook
| Sheet | Contents |
|---|---|
| **Brief** | One-page summary: AI headline and bullets, markets table, SARB indicators, top headlines |
| **Charts** | 13-month line charts: USD/ZAR, JSE Top 40 proxy, gold and platinum, Brent |
| **Changes** | Reference values and dates for each period, with the change **formulas** (audit trail) |
| **Market data** | Daily closes for every series |
| **SARB** | Reserve Bank indicators with series codes and dates |
| **News** | Headlines with source, time, link and topic tags (rates, rand, fiscal, energy, mining, deals, trade) |
| **History** | One row per run, built up over time for trend analysis |
| **About** | Sources, method, colour code, disclaimer |

Built like an analyst's model: blue = source data, black = formulas, green = cross-sheet links; changes go green or red automatically. Every figure on the front page traces back to a source cell.

![Charts sheet](docs/charts-preview.png)

## Design decisions
- **Rules and code do the maths, AI does the words.** The AI only sees numbers the code has already computed, plus a short brief on how SA's economy works (net oil importer, metals exporter, what a weaker rand means). If it fails, a rule-based brief still goes out.
- **The AI never types a number** ([`brief/tags.py`](brief/tags.py)). It writes "Brent fell {{brent.1d}} on the day" and "the rand strengthened {{rand.1m}} this month"; code fills in the figures. Before filling, each line must pass: every tag exists; no number typed outside a tag; each tag sits next to its own indicator; the period words match the tag ("this month" with `.1m`); the direction word matches the data; and the rand is written with its own `rand.*` tags, so "stronger" and "weaker" can't be inverted. A failing line goes back to the model once with the reasons, then is dropped and listed. Each run plants five errors and records whether all five were caught: a typed number, an unknown tag, a swapped direction, a swapped period and a false claim with no figure.
- **Claims without a figure are checked too.** Sentences like "miners benefit from higher metal prices" or "a weaker rand lifts import costs" carry no number, so the earlier checks couldn't see them. Now:
  - **Which subject a direction word is about:** each one is matched to the nearest thing named, within three words. "Higher" in "higher costs as the rand weakens" is about costs, not the rand.
  - **Group words:** "metals" means gold, platinum and copper, and all three have to agree.
  - **Not treated as claims:** reported news ("according to reports"), companies ("platinum producers") and the dollar used as a yardstick ("against the dollar").
  - **Which move a claim is checked against:** with a period ("this month"), the claim must match that period's move. With no period, it must match the day's or the month's move.
  - **False alarms:** run over the 170 lines published from 20 Nov to 17 Dec 2026, the check flags none.
  - *Why:* when the model typed its own numbers, the fact-check removed **21 lines over 26 AI runs** (20 Nov to 17 Dec 2026), most of them the rand's direction inverted. Tags stop those errors being written in the first place, instead of catching them afterwards.
- **The claim-level fact-check still runs, as a second layer** ([`brief/factcheck.py`](brief/factcheck.py)):
  - *Numbers are tied to their indicator.* "Gold up 2.3%" fails if 2.3% was Brent's move. A figure with no indicator must come from the SARB data or a headline the AI was given.
  - *Directions are checked.* "Oil rebounds" or "rand slips" fails if that indicator moved the other way over the period the sentence names ("today", "this month", "YTD"; "today" if none).
  - *News claims must be attributed.* "Reuters reports the rand slipped" passes only if a headline actually says so.
  - Every removed line and the reason is listed under the brief, and every headline sent to the AI is saved in `data/latest.json`, so any figure can be traced to its source.
- **Clean news.** Lottery results, sport, reader Q&A columns and the same story from two outlets are filtered out before the AI sees them.
- **No silent failures.** Each source is retried and wrapped separately. Anything that fails is listed under "Data issues this run" at the bottom of the brief, and the run only stops if there is no market data at all.
- **Free data is messy.** Free price feeds sometimes contain a one-day zero or spike, so the pipeline removes ticks that jump more than 25% and reverse the next day, and it logs how many it removed.
- **Zero cost, zero servers.** GitHub Actions is free for public repos, every data source is key-less, and the AI uses a free tier with one call a day.
- **History compounds.** Each run appends to `data/history.csv`, so the brief builds its own dataset over time.

## Run it yourself
1. Fork this repo.
2. Get a free key from [console.groq.com](https://console.groq.com) (or a Gemini key from Google AI Studio).
3. In **Settings → Secrets and variables → Actions**, add `GROQ_API_KEY` (or `GEMINI_API_KEY`).
4. Optional email delivery: add `GMAIL_USER`, `GMAIL_APP_PASSWORD` (a Google app password) and `BRIEF_TO`.
5. **Actions → SA Macro & Markets Brief → Run workflow**, or wait for 06:15 on the next weekday.

Locally: `pip install -r requirements.txt`, then `python -m brief.main --offline` to test with synthetic data, or `python -m brief.main` for live data.

## Re-target it for a client
Everything lives in [`brief/config.py`](brief/config.py): the tickers, news queries and topic tags. A mining client could add PGM miners and the iron ore price; a retailer could add consumer names and fuel; a deal team could track a list of targets. It takes about ten minutes, without touching the pipeline.

## Files
| Path | What |
|---|---|
| `brief/fetch.py` | Data collection with retries and bad-tick cleaning |
| `brief/analyse.py` | Snapshot, change maths, history |
| `brief/ai.py` | AI analyst prompt, provider choice, rule-based fallback |
| `brief/tags.py` | Tags: facts table, line checks (tags, typed numbers, indicator, period, direction, rand mirror), filling, canaries |
| `brief/factcheck.py` | Claim-level fact-check: numbers tied to indicators, direction vs. data, attribution (second layer) |
| `tests/test_factcheck.py` | Regression tests built from the real 3 Dec 2026 brief (run before every brief) |
| `brief/excel.py` | Workbook builder (openpyxl) |
| `brief/main.py` | Orchestration, Markdown brief, optional email |
| `.github/workflows/brief.yml` | Weekday schedule and commit-back |

---
For information only; not investment advice. Data: Yahoo Finance, European Central Bank, South African Reserve Bank, publishers' RSS feeds.

Built by **Sihlangu Mthembu** · Agentic workflows & automation · MIT licence
