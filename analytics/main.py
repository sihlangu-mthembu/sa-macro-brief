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

from . import commentary, engine, ingest, report

OUT = Path("reports/fund")


def markdown(comm, meta, perf, dq, cl) -> str:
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
    lines += [f"| {r.rule_name} | {r.exposure:.2%} | {r.limit_value:.0%} | {r.status} |" for r in cl.itertuples()]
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
    dq = e.df("SELECT * FROM dq_results")
    if (dq.status == "FAIL").any():
        print(dq.to_string(index=False))
        raise SystemExit("A FAIL-level control failed; report not released.")
    comm = commentary.write(e)
    (OUT / "data" / "commentary.json").write_text(json.dumps({k: v for k, v in comm.items() if k != "facts"}, indent=1))
    path = report.build(e, comm, meta, OUT / "latest.xlsx")
    perf = e.df("SELECT * FROM gold_performance ORDER BY ord")
    cl = e.df("SELECT * FROM gold_compliance_latest ORDER BY limit_id")
    (OUT / "latest.md").write_text(markdown(comm, meta, perf, dq, cl))
    print(f"report: {path}  commentary: {comm['source']}  removed lines: {len(comm['removed'])}")


if __name__ == "__main__":
    main()
