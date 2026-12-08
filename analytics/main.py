"""Fund analytics run: bronze -> silver -> gold -> controls -> AI commentary (checked) -> client report.

    python -m analytics.main              live data (Yahoo Finance)
    python -m analytics.main --synthetic  offline test data

The run stops before writing the report if any FAIL-level data-quality check fails: a client report
should never go out on numbers that don't reconcile.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from . import commentary, engine, gates, ingest, report, review

OUT = Path("reports/fund")


def markdown(comm, meta, perf, dq, cl, flows, queue) -> str:
    c = comm["commentary"]
    lines = [f"# Demo Balanced Fund (Reg 28): {comm['month']}", "",
             f"*Data to {meta['valuation_date']} · {comm['source']} · run {meta['run_id']} · code {meta['code_version']}*", "",
             f"**{c.get('headline', '')}**", ""]
    for sec in ("performance", "attribution", "risk_and_compliance"):
        lines += [f"- {x}" for x in c.get(sec, [])]
    lines += ["", "| Period | Fund | Benchmark | Active |", "|---|---|---|---|"]
    for r in perf.itertuples():
        lines.append(f"| {r.period} | {r.port_ret:.2%} | {r.bench_ret:.2%} | {r.active_ret:+.2%} |")
    lines += ["", "| Control | Status |", "|---|---|"] + [f"| {r.check_name} | {r.status} |" for r in dq.itertuples()]
    lines += ["", "| Limit | Exposure | Limit | Status |", "|---|---|---|---|"]
    fmt = lambda v, u, d: f"{v:.0f}" if u == "count" else f"{v:.{d}%}"  # noqa: E731
    lines += [f"| {r.rule_name} | {fmt(r.exposure, r.unit, 2)} | {fmt(r.limit_value, r.unit, 0)} | {r.status} |"
              for r in cl.itertuples()]
    lines += ["", "| Return with flows | Time-weighted (daily) | Time-weighted (Modified Dietz) | Money-weighted (IRR) |",
              "|---|---|---|---|"]
    lines += [f"| {r.period} | {r.twr_daily:.2%} | {r.twr_modified_dietz:.2%} | {r.mwr_period:.2%} |" for r in flows.itertuples()]
    lines += ["", f"Review queue: {len(queue)} items for an analyst", "", "| # | Priority | Area | Item | Why |", "|---|---|---|---|---|"]
    lines += [f"| {r.rank} | {r.priority} | {r.area} | {r.item} | {r.why_flagged} |" for r in queue.itertuples()]
    if comm["removed"]:
        lines += ["", f"Removed by the fact-check: {len(comm['removed'])}"] + [f"- ~~{x['text']}~~ ({x['reason']})" for x in comm["removed"]]
    lines += ["", "Illustration only; not investment advice."]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true")
    a = ap.parse_args(argv)
    ingest.main(["--synthetic"] if a.synthetic else [])
    r = engine.run()
    e, meta = r["engine"], r["meta"]
    # checks for the checks: every control must catch an error planted on purpose, or nothing is released
    can = review.canaries(e)
    e.put("control_canaries", can)
    missed = int((can.result == "MISSED").sum())
    e.put("_dq_canary", pd.DataFrame([{"check_name": "Controls catch planted errors (canaries)",
                                       "status": "PASS" if missed == 0 else "FAIL", "measured": float(missed),
                                       "detail": f"{len(can)} planted errors; number a control missed"}]))
    e.execute("CREATE OR REPLACE TABLE dq_results AS SELECT * FROM dq_results UNION ALL SELECT * FROM _dq_canary")
    # restatements: closed months compared with the last published report, before it is overwritten
    rs_row, rs = gates.restatements(e, OUT / "data" / "gold_returns_monthly.csv")
    e.put("_dq_restate", rs_row)
    e.put("dq_restatements", rs)
    e.execute("CREATE OR REPLACE TABLE dq_results AS SELECT * FROM dq_results UNION ALL SELECT * FROM _dq_restate")
    dq = e.df("SELECT * FROM dq_results")
    if (dq.status == "FAIL").any():
        print(dq.to_string(index=False))
        mv = e.df("SELECT * FROM dq_unconfirmed_moves")
        if len(mv):
            print("\nMoves to confirm (add each to analytics/approved_moves.csv with a reason and your name):")
            print(mv.to_string(index=False))
        raise SystemExit("A FAIL-level control failed; report not released.")
    comm = commentary.write(e)
    (OUT / "data" / "commentary.json").write_text(json.dumps({k: v for k, v in comm.items() if k != "facts"}, indent=1))
    q, funnel = review.queue(e, comm)
    e.put("review_queue", q)
    e.put("review_funnel", funnel)
    for t in ("control_canaries", "review_queue", "review_funnel", "dq_results"):
        e.df(f"SELECT * FROM {t}").to_csv(OUT / "data" / f"{t}.csv", index=False)
    path = report.build(e, comm, meta, OUT / "latest.xlsx")
    perf = e.df("SELECT * FROM gold_performance ORDER BY ord")
    cl = e.df("SELECT * FROM gold_compliance_latest ORDER BY limit_id")
    fr = e.df("SELECT * FROM gold_returns_flows")
    (OUT / "latest.md").write_text(markdown(comm, meta, perf, dq, cl, fr, q))
    print(f"report: {path}  commentary: {comm['source']}  removed lines: {len(comm['removed'])}  "
          f"review items: {len(q)}  canaries caught: {len(can) - missed}/{len(can)}")


if __name__ == "__main__":
    main()
