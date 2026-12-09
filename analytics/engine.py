"""Runs the lakehouse: bronze -> silver -> gold, then attribution linking and lineage.

The SQL in analytics/sql/ is plain ANSI-style SQL that runs unchanged on DuckDB (here, on GitHub Actions)
and on Databricks SQL (analytics/databricks.py). Only loading the bronze file differs between the two.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import os
import re
import subprocess
from pathlib import Path

import pandas as pd

from . import config, flows, gates, linking

SQL_DIR = Path(__file__).parent / "sql"
LAKE = Path("lake")
OUT = Path("reports/fund")
GOLD_EXPORTS = ["gold_performance", "gold_risk", "gold_attribution_monthly", "gold_attribution_linked",
                "gold_attribution_linking_compare", "gold_fund_value_daily", "gold_mod_dietz_monthly", "gold_returns_flows",
                "gold_returns_monthly", "gold_compliance_latest", "gold_compliance_events", "dq_results", "dq_exceptions",
                "gold_holdings_latest", "lineage", "gold_index_daily", "gold_compliance_daily"]


def ref_frames() -> dict[str, pd.DataFrame]:
    inst = pd.DataFrame([{"instrument_id": i, "name": n, "ticker": t, "asset_class": a, "reg28_category": c,
                          "is_offshore": i in config.OFFSHORE, "is_cis": i in config.CIS}
                         for i, n, t, a, c in config.INSTRUMENTS])
    weights = pd.DataFrame([{"side": s, "instrument_id": k, "target_weight": v}
                            for s, w in (("portfolio", config.PORTFOLIO), ("benchmark", config.BENCHMARK))
                            for k, v in w.items()])
    limits = pd.DataFrame([{"limit_id": n, "regime": t[0], "rule_name": t[1], "dimension": t[2], "kind": t[3],
                            "limit_value": float(t[4]), "warn_buffer": float(t[5]), "unit": t[6] if len(t) > 6 else "pct"}
                           for n, t in enumerate(config.LIMITS, 1)])
    return {"ref_instruments": inst, "ref_weights": weights, "ref_limits": limits}


def with_cash(prices: pd.DataFrame) -> pd.DataFrame:
    """Cash is modelled: an index accruing daily at config.CASH_RATE (actual/365) on JSE trading days."""
    days = sorted(prices.loc[prices.instrument_id == "STX40", "price_date"].unique())
    t0 = pd.Timestamp(days[0])
    cash = pd.DataFrame({"price_date": days, "instrument_id": "CASH", "ticker": None,
                         "close": [(1 + config.CASH_RATE) ** ((pd.Timestamp(d) - t0).days / 365) for d in days],
                         "source": f"model: {config.CASH_RATE:.2%} a year", "loaded_at": prices.loaded_at.iloc[0]})
    return pd.concat([prices, cash], ignore_index=True)


def sql_files(inception=None):
    for p in sorted(SQL_DIR.glob("*.sql")):
        text = p.read_text().replace("{inception}", inception or config.INCEPTION)
        deps = re.search(r"--\s*depends:\s*(.+)", text)
        yield p.name, text, (deps.group(1).split(", ") if deps else [])


def statements(text: str):
    body = "\n".join(l for l in text.splitlines() if not l.strip().startswith("--"))
    return [s.strip() for s in body.split(";") if s.strip()]


def carino(monthly: pd.DataFrame, start: str) -> pd.DataFrame:
    """Carino-linked effects (kept for callers and tests); see analytics/linking.py for all three methods."""
    return linking.link(monthly, start, "carino")


def linked(monthly: pd.DataFrame, start: str) -> pd.DataFrame:
    """Linked effects with the method named in config.LINKING_METHOD (the headline method)."""
    return linking.link(monthly, start, config.LINKING_METHOD)


class DuckDB:
    name = "DuckDB"

    def __init__(self, path=":memory:"):
        import duckdb
        self.con = duckdb.connect(path)

    def execute(self, sql):
        self.con.execute(sql)

    def df(self, sql) -> pd.DataFrame:
        return self.con.execute(sql).df()

    def put(self, table, frame: pd.DataFrame):
        self.con.register("_frame", frame)
        self.con.execute(f"CREATE OR REPLACE TABLE {table} AS SELECT * FROM _frame")
        self.con.unregister("_frame")


def build(engine, inception=None, as_of=None) -> list[dict]:
    """Run every SQL layer in order, then the release gates; return one lineage row per table built."""
    lineage = []
    for name, text, deps in sql_files(inception):
        for stmt in statements(text):
            engine.execute(stmt)
        for t in re.findall(r"CREATE OR REPLACE TABLE (\w+)", text):
            n = int(engine.df(f"SELECT COUNT(*) AS n FROM {t}").n[0])
            lineage.append({"table_name": t, "built_by": f"analytics/sql/{name}", "depends_on": ", ".join(deps),
                            "rows": n, "sql_sha256": hashlib.sha256(text.encode()).hexdigest()[:12]})
    if not hasattr(engine, "put"):
        # the Databricks runner only reconciles the SQL; the release gates run on the engine that builds the report
        return lineage
    rows, moves = gates.run(engine, as_of)
    engine.put("_dq_gates", rows)
    engine.execute("CREATE OR REPLACE TABLE dq_results AS SELECT * FROM dq_results UNION ALL SELECT * FROM _dq_gates")
    engine.put("dq_unconfirmed_moves", moves if len(moves) else
               pd.DataFrame({"price_date": pd.Series(dtype="object"), "instrument_id": pd.Series(dtype="str"),
                             "ret": pd.Series(dtype="float")}))
    return lineage


def git_sha():
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:
        return "local"


def run(engine=None) -> dict:
    engine = engine or DuckDB()
    manifest = json.loads((LAKE / "bronze/manifest.json").read_text())
    bronze = pd.read_parquet(LAKE / "bronze/prices.parquet")
    bronze["price_date"] = pd.to_datetime(bronze.price_date).dt.date
    engine.put("bronze_prices", with_cash(bronze))
    for t, f in ref_frames().items():
        engine.put(t, f)

    lineage = build(engine)


    attr = engine.df("SELECT * FROM gold_attribution_monthly ORDER BY month_start, asset_class")
    attr["month_start"] = pd.to_datetime(attr.month_start).dt.date
    last = engine.df("SELECT MAX(price_date) AS d FROM gold_returns_daily").d[0]
    periods = {"YTD": f"{pd.Timestamp(last).year}-01-01", "Since inception": config.INCEPTION}
    links, compare = [], []
    for label, start in periods.items():
        c = linked(attr, start)
        if not c.empty:
            links.append(c.assign(period=label))
            compare.append(linking.compare(attr, start).assign(period=label))
    engine.put("gold_attribution_linked", pd.concat(links, ignore_index=True))
    engine.put("gold_attribution_linking_compare", pd.concat(compare, ignore_index=True))

    # external cash flows: fund value, unit price, Modified Dietz by month, TWR vs MWR by period
    daily = engine.df("SELECT price_date, port_ret FROM gold_returns_daily ORDER BY price_date")
    daily["price_date"] = pd.to_datetime(daily.price_date).dt.date
    fl = flows.flows_table(daily.price_date)
    value = flows.value_daily(daily, fl)
    md = flows.monthly_dietz(value)
    ret = flows.period_returns(value, md, {"YTD": pd.Timestamp(periods["YTD"]).date(),
                                           "Since inception": pd.Timestamp(config.INCEPTION).date()})
    engine.put("gold_fund_value_daily", value)
    engine.put("gold_mod_dietz_monthly", md)
    engine.put("gold_returns_flows", ret)
    engine.put("ref_flows", fl)

    # controls added in Python: linking under every method, and the cash-flow arithmetic
    perf = engine.df("SELECT period, port_ret, active_ret FROM gold_performance").set_index("period")
    gaps = {m: max(abs(linking.link(attr, periods[p], m).total_effect.sum() - perf.active_ret[p]) for p in periods)
            for m in linking.METHODS}
    gap = max(gaps.values())
    twr_gap = max(abs(r.twr_daily - perf.port_ret[r.period]) for r in ret.itertuples())
    roll = float((value.open_value + value.gain + value.flow - value.close_value).abs().max())
    units = float((value.units * value.unit_price - value.close_value).abs().max() / config.INITIAL_VALUE)
    md_off = int((md.difference.abs() > config.MD_TOLERANCE).sum())
    extra = [
        ("Linked attribution matches YTD and since-inception active return", "PASS" if gap < 1e-10 else "FAIL", gap,
         "Carino, Menchero and GRAP each add up to the compounded fund minus benchmark"),
        ("Time-weighted return with flows equals the performance table", "PASS" if twr_gap < 1e-12 else "FAIL", twr_gap,
         "chained daily return of the valued fund vs gold_performance (flows must not change it)"),
        ("Fund value rolls forward: opening + gain + flows = closing", "PASS" if roll < 1e-4 else "FAIL", roll,
         "largest daily gap in rand"),
        ("Units x unit price = fund value", "PASS" if units < 1e-12 else "FAIL", units,
         "largest gap as a share of the opening value"),
        ("Modified Dietz close to the daily time-weighted return", "PASS" if md_off == 0 else "WARN", float(md_off),
         f"months where the approximation differs by more than {config.MD_TOLERANCE:.2%}"),
    ]
    engine.put("_dq_extra", pd.DataFrame(extra, columns=["check_name", "status", "measured", "detail"]))
    engine.execute("CREATE OR REPLACE TABLE dq_results AS SELECT * FROM dq_results UNION ALL SELECT * FROM _dq_extra")
    lineage += [
        {"table_name": "gold_attribution_linked", "built_by": f"analytics/linking.py ({config.LINKING_METHOD})",
         "depends_on": "gold_attribution_monthly", "rows": sum(len(x) for x in links), "sql_sha256": ""},
        {"table_name": "gold_attribution_linking_compare", "built_by": "analytics/linking.py (Carino, Menchero, GRAP)",
         "depends_on": "gold_attribution_monthly", "rows": sum(len(x) for x in compare), "sql_sha256": ""},
        {"table_name": "gold_fund_value_daily", "built_by": "analytics/flows.py", "depends_on": "gold_returns_daily, ref_flows",
         "rows": len(value), "sql_sha256": ""},
        {"table_name": "gold_mod_dietz_monthly", "built_by": "analytics/flows.py", "depends_on": "gold_fund_value_daily",
         "rows": len(md), "sql_sha256": ""},
        {"table_name": "gold_returns_flows", "built_by": "analytics/flows.py (TWR, Modified Dietz, IRR)",
         "depends_on": "gold_fund_value_daily, gold_mod_dietz_monthly", "rows": len(ret), "sql_sha256": ""},
    ]

    engine.execute("""CREATE OR REPLACE TABLE gold_compliance_latest AS
        SELECT * FROM gold_compliance_daily WHERE price_date = (SELECT MAX(price_date) FROM gold_compliance_daily)""")
    engine.execute("""CREATE OR REPLACE TABLE gold_compliance_events AS
        SELECT rule_name, regime, status, MIN(price_date) AS first_date, MAX(price_date) AS last_date, COUNT(*) AS days,
               MAX(exposure) AS max_exposure, MIN(exposure) AS min_exposure, MAX(limit_value) AS limit_value,
               MAX(unit) AS unit
        FROM gold_compliance_daily WHERE status <> 'PASS' GROUP BY rule_name, regime, status""")
    engine.execute("""CREATE OR REPLACE TABLE gold_holdings_latest AS
        SELECT w.side, w.instrument_id, i.name, i.asset_class, w.target_weight, w.w_eod AS weight
        FROM gold_weights_daily w JOIN ref_instruments i ON i.instrument_id = w.instrument_id
        WHERE w.price_date = (SELECT MAX(price_date) FROM gold_weights_daily)""")

    run_meta = {"run_id": manifest["run_id"], "engine": engine.name, "code_version": git_sha(),
                "source": manifest["source"], "bronze_sha256": manifest["sha256"][:12],
                "bronze_rows": manifest["rows"], "valuation_date": str(last)[:10],
                "built_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
    lin = pd.DataFrame([{"table_name": "bronze_prices", "built_by": f"analytics/ingest.py ({manifest['source']})",
                         "depends_on": "", "rows": manifest["rows"], "sql_sha256": manifest["sha256"][:12]}] + lineage)
    for k in ("run_id", "engine", "code_version", "built_at"):
        lin[k] = run_meta[k]
    engine.put("lineage", lin)

    OUT.joinpath("data").mkdir(parents=True, exist_ok=True)
    for t in GOLD_EXPORTS:
        engine.df(f"SELECT * FROM {t}").to_csv(OUT / "data" / f"{t}.csv", index=False)
    (OUT / "data" / "run.json").write_text(json.dumps(run_meta, indent=1))
    return {"engine": engine, "meta": run_meta}


if __name__ == "__main__":
    r = run()
    print(json.dumps(r["meta"], indent=1))
    print(r["engine"].df("SELECT check_name, status, measured FROM dq_results").to_string(index=False))
