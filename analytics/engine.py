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

from . import config

SQL_DIR = Path(__file__).parent / "sql"
LAKE = Path("lake")
OUT = Path("reports/fund")
GOLD_EXPORTS = ["gold_performance", "gold_risk", "gold_attribution_monthly", "gold_attribution_linked",
                "gold_returns_monthly", "gold_compliance_latest", "gold_compliance_events", "dq_results", "dq_exceptions",
                "gold_holdings_latest", "lineage", "gold_index_daily", "gold_compliance_daily"]


def ref_frames() -> dict[str, pd.DataFrame]:
    inst = pd.DataFrame([{"instrument_id": i, "name": n, "ticker": t, "asset_class": a, "reg28_category": c,
                          "is_offshore": i in config.OFFSHORE} for i, n, t, a, c in config.INSTRUMENTS])
    weights = pd.DataFrame([{"side": s, "instrument_id": k, "target_weight": v}
                            for s, w in (("portfolio", config.PORTFOLIO), ("benchmark", config.BENCHMARK))
                            for k, v in w.items()])
    limits = pd.DataFrame([{"limit_id": n, "regime": r, "rule_name": name, "dimension": d, "kind": k,
                            "limit_value": v, "warn_buffer": b} for n, (r, name, d, k, v, b) in enumerate(config.LIMITS, 1)])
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
    """Link monthly Brinson-Fachler effects over several months (Carino 1999) so they add up to the
    compounded active return: sum(effect_t * k_t) / K, with k = ln(1+Rp)-ln(1+Rb) over Rp-Rb."""
    m = monthly[monthly.month_start >= pd.Timestamp(start).to_period("M").start_time.date()]
    if m.empty:
        return pd.DataFrame()
    tot = m.groupby("month_start")[["rp_total", "rb_total"]].first()
    rp = float((1 + tot.rp_total).prod() - 1)
    rb = float((1 + tot.rb_total).prod() - 1)

    def k(a, b):
        return (math.log1p(a) - math.log1p(b)) / (a - b) if abs(a - b) > 1e-15 else 1 / (1 + a)

    big_k = k(rp, rb)
    kt = {d: k(r.rp_total, r.rb_total) for d, r in tot.iterrows()}
    rows = []
    for ac, g in m.groupby("asset_class"):
        f = g.month_start.map(kt) / big_k
        rows.append({"asset_class": ac, "allocation": float((g.allocation * f).sum()),
                     "selection": float((g.selection * f).sum()), "interaction": float((g.interaction * f).sum())})
    out = pd.DataFrame(rows)
    out["total_effect"] = out.allocation + out.selection + out.interaction
    out["port_ret"], out["bench_ret"], out["active_ret"] = rp, rb, rp - rb
    return out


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


def build(engine, inception=None) -> list[dict]:
    """Run every SQL layer in order; return one lineage row per table built."""
    lineage = []
    for name, text, deps in sql_files(inception):
        for stmt in statements(text):
            engine.execute(stmt)
        for t in re.findall(r"CREATE OR REPLACE TABLE (\w+)", text):
            n = int(engine.df(f"SELECT COUNT(*) AS n FROM {t}").n[0])
            lineage.append({"table_name": t, "built_by": f"analytics/sql/{name}", "depends_on": ", ".join(deps),
                            "rows": n, "sql_sha256": hashlib.sha256(text.encode()).hexdigest()[:12]})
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
    linked = []
    for label, start in (("YTD", f"{pd.Timestamp(last).year}-01-01"), ("Since inception", config.INCEPTION)):
        c = carino(attr, start)
        if not c.empty:
            linked.append(c.assign(period=label))
    engine.put("gold_attribution_linked", pd.concat(linked, ignore_index=True))
    # control: linked effects must add up to each period's compounded active return
    perf = engine.df("SELECT period, active_ret FROM gold_performance").set_index("period").active_ret
    gap = max(abs(g.total_effect.sum() - perf[g.period.iloc[0]]) for g in linked)
    engine.put("_dq_extra", pd.DataFrame([{"check_name": "Linked attribution matches YTD and since-inception active return",
                                           "status": "PASS" if gap < 1e-10 else "FAIL", "measured": float(gap),
                                           "detail": "Carino-linked effects vs compounded fund minus benchmark"}]))
    engine.execute("CREATE OR REPLACE TABLE dq_results AS SELECT * FROM dq_results UNION ALL SELECT * FROM _dq_extra")
    lineage.append({"table_name": "gold_attribution_linked", "built_by": "analytics/engine.py (Carino linking)",
                    "depends_on": "gold_attribution_monthly", "rows": sum(len(x) for x in linked), "sql_sha256": ""})

    engine.execute("""CREATE OR REPLACE TABLE gold_compliance_latest AS
        SELECT * FROM gold_compliance_daily WHERE price_date = (SELECT MAX(price_date) FROM gold_compliance_daily)""")
    engine.execute("""CREATE OR REPLACE TABLE gold_compliance_events AS
        SELECT rule_name, regime, status, MIN(price_date) AS first_date, MAX(price_date) AS last_date, COUNT(*) AS days,
               MAX(exposure) AS max_exposure, MIN(exposure) AS min_exposure, MAX(limit_value) AS limit_value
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
