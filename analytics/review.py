"""Analyst review: funnel every possible problem into a short, ranked list, and prove the controls work.

The aim is not to remove the analyst; it is to make their review focused and repeatable instead of guesswork.
Thousands of numbers are produced each run. Controls clear what can be cleared mechanically (reconciliations
to 1e-9, limits checked every day, every AI sentence checked against the data) and route the rest into a review
queue: each item says what was flagged, why, the evidence, and exactly what to check. The time saved goes to
the questions a machine can't answer: why did selection detract, is the offshore drift a decision or an
accident, what should we tell the client.

Two kinds of check:
* controls check the numbers (analytics/sql/90_data_quality.sql, linking, flows);
* canaries check the controls: each run builds a copy of the pipeline on synthetic data with errors planted on
  purpose, and every control must catch its planted error. A control that silently stops working is a bigger
  risk than any single bad number, because everyone keeps trusting it.
"""
from __future__ import annotations

import pandas as pd

from . import commentary, config, engine as eng, ingest

PRIORITY = {1: "High", 2: "Medium", 3: "Low"}


# ------------------------------------------------------------------ the review queue
def queue(e, comm: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (review_queue, review_funnel) built from this run's tables and the commentary check."""
    items = []

    def add(priority, area, item, why, evidence, check):
        items.append({"priority": priority, "area": area, "item": item, "why_flagged": why,
                      "evidence": evidence, "what_to_check": check})

    # 1. controls that did not pass
    dq = e.df("SELECT * FROM dq_results")
    detailed = {"Missing prices filled with last good price", "Bad ticks removed", "Extreme daily moves after cleaning",
                "Modified Dietz close to the daily time-weighted return", "Published months unchanged (no restatement)"}   # these WARNs are listed row by row below
    for r in dq.itertuples():
        if r.status == "FAIL" or (r.status == "WARN" and r.check_name not in detailed):
            add(1 if r.status == "FAIL" else 2, "Controls", r.check_name, f"Control status {r.status}",
                f"measured {r.measured:g}: {r.detail}", "Read the exception rows below; confirm each at source")

    # 2. every price that was changed by cleaning, and every big move that wasn't
    ex = e.df("SELECT * FROM dq_exceptions ORDER BY price_date, instrument_id")
    for r in ex.itertuples():
        raw = "none" if pd.isna(r.raw_close) else f"{r.raw_close:.4f}"
        add(2, "Prices", f"{r.instrument_id} on {str(r.price_date)[:10]}", r.issue,
            f"raw {raw}, used {r.used_close:.4f}", "Compare with the exchange or issuer price for that day")
    big = e.df("SELECT price_date, instrument_id, ret FROM silver_returns WHERE ABS(ret) > 0.15 ORDER BY price_date")
    for r in big.itertuples():
        add(2, "Prices", f"{r.instrument_id} on {str(r.price_date)[:10]}", "Daily move over 15% kept after cleaning",
            f"return {r.ret:+.2%}", "Confirm a real event (results, corporate action) before reporting")

    # 2b. published numbers that changed: a client has already seen the old figure
    try:
        rs = e.df("SELECT * FROM dq_restatements")
    except Exception:
        rs = pd.DataFrame()
    for r in rs.itertuples():
        add(1, "Restatement", f"Published month {str(r.month_start)[:7]} changed",
            "A closed month's return differs from the last published report",
            f"fund {r.published_fund:+.4%} -> {r.now_fund:+.4%}; benchmark {r.published_bench:+.4%} -> {r.now_bench:+.4%}",
            "Find the price that was revised, and decide whether to restate to the client and how to explain it")

    # 3. limits: today's warnings and breaches first, then history the client report will mention
    cl = e.df("SELECT * FROM gold_compliance_latest")
    for r in cl.itertuples():
        if r.status != "PASS":
            add(1 if r.status == "BREACH" else 2, "Compliance", r.rule_name, f"{r.status} on the valuation date",
                f"exposure {r.exposure:.0f} vs {r.kind} {r.limit_value:.0f}" if r.unit == "count"
                else f"exposure {r.exposure:.2%} vs {r.kind} {r.limit_value:.0%}",
                "Passive or active? Agree the action and the wording with the portfolio manager")
    ev = e.df("SELECT * FROM gold_compliance_events WHERE status = 'BREACH'")
    for r in ev.itertuples():
        add(3, "Compliance", r.rule_name, "Breached during the period (not on the valuation date)",
            f"{int(r.days)} days, {str(r.first_date)[:10]} to {str(r.last_date)[:10]}, "
            + (f"lowest {r.min_exposure:.0f}" if r.unit == "count" else f"peak {r.max_exposure:.2%}"),
            "Check the breach register and the client disclosure")

    # 4. AI commentary: every removed sentence, so a person can overrule the checker either way
    for x in comm.get("removed", []):
        add(2, "Commentary", x["text"][:90], "Removed by the fact-check", x["reason"],
            "Agree the removal, or overrule it if the checker is wrong")

    # 5. method sensitivity: where the linking method changes an effect by more than the tolerance
    lc = e.df("SELECT * FROM gold_attribution_linking_compare")
    tot = lc[(lc.effect == "total_effect") & (lc.spread > config.LINKING_TOLERANCE)]
    for period, g in tot.groupby("period", sort=False):          # one item per period, not one per number
        g = g.sort_values("spread", ascending=False)
        add(3, "Attribution", f"Linking method matters ({period})", "Carino, Menchero and GRAP differ by more than "
            f"{config.LINKING_TOLERANCE:.2%} for {len(g)} asset class{'es' if len(g) > 1 else ''}",
            "; ".join(f"{r.asset_class}: Carino {r.carino:+.2%}, Menchero {r.menchero:+.2%}, GRAP {r.grap:+.2%}"
                      for r in g.itertuples()),
            "Report with the client's agreed method and say so; don't compare across methods")

    # 6. flows: large flows, and months where Modified Dietz drifts from the daily time-weighted return
    v = e.df("SELECT * FROM gold_fund_value_daily WHERE flow <> 0 ORDER BY price_date")
    for r in v.itertuples():
        if abs(r.flow) > config.LARGE_FLOW * r.open_value:
            add(2, "Flows", f"{r.flow / 1e6:+,.1f}m on {str(r.price_date)[:10]}", "Large flow",
                f"{abs(r.flow) / r.open_value:.1%} of fund value", "Confirm the amount, date and cut-off time with the administrator")
    md = e.df("SELECT * FROM gold_mod_dietz_monthly")
    for r in md[md.difference.abs() > config.MD_TOLERANCE].itertuples():
        add(3, "Flows", f"Modified Dietz, {str(r.month_start)[:7]}", "Approximation drifts from the daily return",
            f"Modified Dietz {r.md_return:+.2%} vs daily {r.twr_daily:+.2%}", "Use daily valuation for this month")

    q = pd.DataFrame(items, columns=["priority", "area", "item", "why_flagged", "evidence", "what_to_check"])
    q = q.sort_values(["priority", "area"], kind="stable").reset_index(drop=True)
    q.insert(0, "rank", range(1, len(q) + 1))
    q["priority"] = q.priority.map(PRIORITY)

    # the funnel: how much was checked automatically, and how little reaches a person
    n = lambda sql: int(e.df(sql).iloc[0, 0])  # noqa: E731
    sentences = sum(len(v) if isinstance(v, list) else 1 for v in comm.get("commentary", {}).values() if v) \
        + len(comm.get("removed", []))
    funnel = pd.DataFrame([
        ("Prices", n("SELECT COUNT(*) FROM silver_prices WHERE instrument_id <> 'CASH'"), "price-days cleaned and checked",
         int((q.area == "Prices").sum())),
        ("Calculations", len(dq), "reconciliation and data-quality controls", int((q.area == "Controls").sum())),
        ("Compliance", n("SELECT COUNT(*) FROM gold_compliance_daily"), "rule-days checked", int((q.area == "Compliance").sum())),
        ("Attribution", len(lc) * 3, "linked effects computed under 3 methods", int((q.area == "Attribution").sum())),
        ("Flows", n("SELECT COUNT(*) FROM gold_fund_value_daily"), "fund-value days, flows and months checked",
         int((q.area == "Flows").sum())),
        ("Commentary", sentences, "AI sentences checked against the data", int((q.area == "Commentary").sum())),
    ], columns=["stage", "checked", "what", "for_review"])
    return q, funnel


# ------------------------------------------------------------------ canaries: checks for the checks
def _canary_prices() -> pd.DataFrame:
    """Synthetic prices with one planted error per data control."""
    df = ingest.synthetic(config.INCEPTION, seed=11)
    df = df.drop(columns=[c for c in ("source", "loaded_at") if c in df]).reset_index(drop=True)
    days = sorted(df.price_date.unique())
    # (a) a one-day bad tick: 100x too small, like the real Satrix 40 error (synthetic() also plants a 10x one)
    i = df[(df.instrument_id == "STX40") & (df.price_date == days[80])].index[0]
    df.loc[i, "close"] /= 100
    # (b) five missing days in a row: filled prices go stale beyond the 3-day tolerance
    df = df[~((df.instrument_id == "STXFIN") & df.price_date.isin(days[120:125]))]
    # (c) a genuine 20% jump that does not reverse: must be kept but flagged
    g = (df.instrument_id == "GLD") & (df.price_date >= days[150])
    df.loc[g, "close"] *= 1.20
    # (d) audit 8 Dec: a price 100x too small for two days in a row (the old rule only caught one-day spikes)
    m = (df.instrument_id == "STXIND") & df.price_date.isin(days[200:202])
    df.loc[m, "close"] /= 100
    # (e) audit 8 Dec: a price 100x too small on the valuation date, where no later price can show the reversal
    i = df[(df.instrument_id == "STXRES") & (df.price_date == days[-1])].index[0]
    df.loc[i, "close"] /= 100
    # (f) audit 8 Dec: the calendar instrument (Satrix 40) missing one day that everything else traded
    df = df[~((df.instrument_id == "STX40") & (df.price_date == days[300]))]
    # (g) audit 8 Dec: two different prices for one instrument and day
    dup = df[(df.instrument_id == "STXPRO") & (df.price_date == days[250])].assign(close=lambda x: x.close * 1.02)
    df = pd.concat([df, dup], ignore_index=True)
    df["source"], df["loaded_at"] = "canary", "canary"
    return df, days


def canaries(live_engine) -> pd.DataFrame:
    """Build the pipeline on planted errors and confirm every control catches its error. Also tamper with gold
    tables and confirm the reconciliation controls fail, and feed the commentary checker true and false lines."""
    rows = []

    def record(canary, control, expected, caught):
        rows.append({"canary": canary, "control": control, "expected": expected,
                     "result": "CAUGHT" if caught else "MISSED"})

    prices, days = _canary_prices()
    c = eng.DuckDB()
    prices["price_date"] = pd.to_datetime(prices.price_date).dt.date
    c.put("bronze_prices", eng.with_cash(prices))
    refs = eng.ref_frames()
    refs["ref_limits"] = pd.concat([refs["ref_limits"], pd.DataFrame([{
        "limit_id": 99, "regime": "MANDATE", "rule_name": "Canary: offshore max 10%", "dimension": "offshore",
        "kind": "max", "limit_value": 0.10, "warn_buffer": 0.0, "unit": "pct"}, {
        "limit_id": 98, "regime": "BN90", "rule_name": "Canary: at least 12 underlying portfolios", "dimension": "cis_count",
        "kind": "min", "limit_value": 12.0, "warn_buffer": 0.0, "unit": "count"}])], ignore_index=True)
    for t, f in refs.items():
        c.put(t, f)
    eng.build(c)
    dq = c.df("SELECT check_name, status FROM dq_results").set_index("check_name").status
    ex = c.df("SELECT price_date, instrument_id, issue FROM dq_exceptions")
    ex["price_date"] = ex.price_date.astype(str).str[:10]
    has = lambda iid, d, issue: bool(((ex.instrument_id == iid) & (ex.price_date == str(d)[:10])  # noqa: E731
                                      & (ex.issue == issue)).any())
    record("Satrix 40 price 100x too small for one day", "Bad ticks removed", "row in the exceptions list",
           has("STX40", days[80], "Bad tick removed"))
    record("Five missing days in a row (STXFIN)", "Stale prices (more than 3 days unchanged by a fill)", "FAIL",
           dq.get("Stale prices (more than 3 days unchanged by a fill)") == "FAIL")
    record("Missing day (CSPROP)", "Missing prices filled with last good price", "row in the exceptions list",
           bool(((ex.instrument_id == "CSPROP") & (ex.issue == "Missing price filled")).any()))
    record("Real 20% jump in gold that doesn't reverse", "Extreme daily moves after cleaning", "WARN, price kept",
           dq.get("Extreme daily moves after cleaning") == "WARN" and not has("GLD", days[150], "Bad tick removed"))
    record("Price 100x too small for two days in a row (STXIND)", "Bad ticks removed (now up to 3-day errors)",
           "both days in the exceptions list", has("STXIND", days[200], "Bad tick removed") and
           has("STXIND", days[201], "Bad tick removed"))
    mv = c.df("SELECT instrument_id, price_date FROM dq_unconfirmed_moves")
    record("Price 100x too small on the valuation date (STXRES)", "Large moves confirmed before release", "FAIL",
           dq.get("Large moves confirmed before release") == "FAIL" and "STXRES" in set(mv.instrument_id))
    record("Satrix 40 (the calendar) missing one trading day", "Trading calendar complete", "WARN",
           dq.get("Trading calendar complete") == "WARN")
    record("Two prices for one instrument and day (STXPRO)", "No duplicate prices", "WARN",
           dq.get("No duplicate prices") == "WARN")
    comp = c.df("SELECT status FROM gold_compliance_daily WHERE rule_name = 'Canary: offshore max 10%' "
                "AND price_date = (SELECT MAX(price_date) FROM gold_compliance_daily)")
    record("Offshore limit set to 10% (fund holds ~27%)", "Compliance monitor", "BREACH",
           not comp.empty and comp.status.iloc[0] == "BREACH")
    bn = c.df("SELECT status FROM gold_compliance_daily WHERE rule_name = 'Canary: at least 12 underlying portfolios' "
              "AND price_date = (SELECT MAX(price_date) FROM gold_compliance_daily)")
    record("BN 90 minimum set to 12 portfolios (fund holds 7 CIS ETFs)", "Compliance monitor (BN 90 fund of funds)", "BREACH",
           not bn.empty and bn.status.iloc[0] == "BREACH")

    # a feed that stopped five trading days ago, and a typo in the reference data: each in its own build
    clean = ingest.synthetic(config.INCEPTION, seed=11)
    clean["source"], clean["loaded_at"] = "canary", "canary"
    stale = clean[clean.price_date <= days[-6]]
    s1 = eng.DuckDB()
    s1.put("bronze_prices", eng.with_cash(stale))
    for t, f in eng.ref_frames().items():
        s1.put(t, f)
    eng.build(s1)
    st = s1.df("SELECT check_name, status FROM dq_results").set_index("check_name").status
    record("Price feed stopped five trading days early", "Prices are fresh (valuation date close to the run date)",
           "FAIL", st.get("Prices are fresh (valuation date close to the run date)") == "FAIL")
    s2 = eng.DuckDB()
    s2.put("bronze_prices", eng.with_cash(clean))
    typo = eng.ref_frames()
    w = typo["ref_weights"]
    w.loc[(w.side == "portfolio") & (w.instrument_id == "STX500"), "target_weight"] = 0.22   # 27% typed as 22%
    for t, f in typo.items():
        s2.put(t, f)
    eng.build(s2)
    st = s2.df("SELECT check_name, status FROM dq_results").set_index("check_name").status
    record("Target weight typed as 22% instead of 27%", "Reference data valid (weights, classes, limits)", "FAIL",
           st.get("Reference data valid (weights, classes, limits)") == "FAIL")

    # tamper with gold tables, rerun the control SQL, expect FAIL
    dq_sql = next(t for n, t, _ in eng.sql_files() if n.startswith("90_"))

    def rerun():
        for s in eng.statements(dq_sql):
            c.execute(s)
        return c.df("SELECT check_name, status FROM dq_results").set_index("check_name").status

    c.execute("UPDATE gold_attribution_monthly SET selection = selection + 0.001 "
              "WHERE month_start = (SELECT MIN(month_start) FROM gold_attribution_monthly) AND asset_class = 'SA equity'")
    record("Attribution effect nudged by 0.1%", "Attribution effects add up to active return", "FAIL",
           rerun().get("Attribution effects add up to active return") == "FAIL")
    c.execute("UPDATE gold_weights_daily SET w_bod = w_bod * 1.01 WHERE side = 'portfolio' AND instrument_id = 'STXIND' "
              "AND price_date = (SELECT MAX(price_date) FROM gold_weights_daily)")
    record("One day's weight scaled by 1%", "Weights sum to 100% every day", "FAIL",
           rerun().get("Weights sum to 100% every day") == "FAIL")
    c.execute("UPDATE gold_returns_monthly SET port_ret = port_ret + 0.0005 "
              "WHERE month_start = (SELECT MAX(month_start) FROM gold_returns_monthly)")
    record("Monthly fund return nudged by 0.05%", "Daily returns reconcile to monthly holdings x weights", "FAIL",
           rerun().get("Daily returns reconcile to monthly holdings x weights") == "FAIL")

    # the commentary checker, on the live run's facts: false lines must go, true lines must stay
    f = commentary.facts_for(live_engine)["facts"]
    by = {x["id"]: x for x in f}
    fund, bench, active = by["fund_ytd"]["value"], by["bench_ytd"]["value"], by["active_ytd"]["value"]
    p = lambda x: f"{x * 100:.2f}%"  # noqa: E731
    tests = [
        ("Correct fund return, year to date", f"The fund returned {p(fund)} year to date.", False),
        ("Made-up number", f"The fund returned {p(fund + 0.0123)} year to date.", True),
        ("Benchmark's number given to the fund", f"The fund returned {p(bench)} year to date.", abs(fund - bench) > 1e-4),
        ("Direction reversed", "The fund " + ("lagged" if active > 0 else "outperformed") + " the benchmark year to date.",
         True),
        ("Year-to-date figure called 'this month' (audit 8 Dec)", f"The fund returned {p(fund)} this month.",
         abs(by["fund_month"]["value"] - fund) > 1e-4),
        ("Number written in words (audit 8 Dec)", "The fund returned about thirty percent year to date.", True),
    ]
    offshore = [r for r in commentary.facts_for(live_engine)["compliance"] if "offshore" in r["rule_name"].lower()]
    if offshore and all(r["status"] == "PASS" for r in offshore):   # only a false claim if every offshore rule passed
        tests.append(("False breach claim", "The fund breached its offshore limit.", True))
    # claims with no number in them (added 10 Dec)
    month = commentary.facts_for(live_engine)["month"]
    tests += [("Forecast (no number)", "The fund is expected to keep outperforming next year.", True),
              ("Explanation not in the facts", f"Performance in {month} was driven by favourable market conditions.", True),
              ("Market not in the facts", f"In {month} mining shares lifted the fund.", True),
              # red-team pass, 10 Dec: each of these used to slip through
              ("Benchmark's number given to the fund, both named",
               f"In {month} the fund returned {p(by['bench_month']['value'])}, ahead of the benchmark.",
               abs(by["fund_month"]["value"] - by["bench_month"]["value"]) > 1e-4),
              ("Wrong month named", f"In {'October' if not month.startswith('October') else 'September'} "
               f"{month.split()[-1]} the fund returned {p(by['fund_month']['value'])}.", True),
              ("Direction negated", f"In {month} the fund did not " + ("outperform" if by["active_month"]["value"] > 0
               else "lag") + " the benchmark.", True)]
    ytd = sorted((x["value"], x["id"].split("_", 3)[-1]) for x in f if x["id"].startswith("total_effect_ytd_"))
    if len(ytd) >= 2:
        tests += [("Right 'biggest contributor' (no number)", f"Year to date {ytd[-1][1]} was the biggest contributor.", False),
                  ("Wrong 'biggest contributor' (no number)", f"Year to date {ytd[0][1]} was the biggest contributor.", True)]
    for name, sentence, should_remove in tests:
        removed = commentary.check_sentence(sentence, f) is not None
        record(name, "Commentary fact-check", "removed" if should_remove else "kept (no false alarm)",
               removed == should_remove)
    # abstention: take a subject out of the facts, and a sentence about it must go
    if any("commodities" in k for x in f for k in x["keys"]):
        without = [x for x in f if not any("commodit" in k for k in x["keys"])]
        removed = commentary.check_sentence(f"In {month} commodities detracted from performance.", without) is not None
        record("Subject removed from the facts (abstention)", "Commentary fact-check", "removed", removed)
    return pd.DataFrame(rows)
