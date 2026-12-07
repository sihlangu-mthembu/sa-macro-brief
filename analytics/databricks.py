"""Run the same lakehouse SQL on Databricks, then reconcile it against the DuckDB run.

    DATABRICKS_HOST=https://<workspace>.cloud.databricks.com DATABRICKS_TOKEN=... python -m analytics.databricks

1. Creates catalog schema `workspace.fund_analytics` and a Unity Catalog volume for landing files.
2. Uploads the bronze prices and reference tables (Parquet) to the volume with the Files API.
   (Free Edition compute has restricted internet access, so data is pushed in, not pulled.)
3. Loads bronze Delta tables with read_files(), then runs every file in analytics/sql/ unchanged,
   statement by statement, on the workspace's serverless SQL warehouse (Statement Execution API).
4. Pulls the gold results back and compares them with the DuckDB run of the same SQL: if the two engines
   disagree by more than 1e-9 on any return, risk or attribution figure, the step fails.
"""
from __future__ import annotations

import io
import json
import os
import time
from pathlib import Path

import pandas as pd
import requests

from . import engine

HOST = os.environ.get("DATABRICKS_HOST", "").rstrip("/")
TOKEN = os.environ.get("DATABRICKS_TOKEN", "")
CATALOG = os.environ.get("DATABRICKS_CATALOG", "workspace")
SCHEMA = "fund_analytics"
VOLUME = f"/Volumes/{CATALOG}/{SCHEMA}/landing"
H = {"Authorization": f"Bearer {TOKEN}"}


def api(method, path, **kw):
    r = requests.request(method, HOST + path, headers={**H, **kw.pop("headers", {})}, timeout=120, **kw)
    if r.status_code >= 400:
        raise SystemExit(f"Databricks {method} {path}: HTTP {r.status_code} {r.text[:300]}")
    return r.json() if r.text else {}


def warehouse_id() -> str:
    whs = api("GET", "/api/2.0/sql/warehouses").get("warehouses", [])
    if not whs:
        raise SystemExit("No SQL warehouse in this workspace")
    return (next((w for w in whs if w.get("state") == "RUNNING"), None) or whs[0])["id"]


class DatabricksSQL:
    name = "Databricks SQL"

    def __init__(self):
        self.wh = warehouse_id()

    def _run(self, sql):
        body = {"warehouse_id": self.wh, "statement": sql, "catalog": CATALOG, "schema": SCHEMA,
                "wait_timeout": "50s", "on_wait_timeout": "CONTINUE", "disposition": "INLINE", "format": "JSON_ARRAY"}
        r = api("POST", "/api/2.0/sql/statements", json=body)
        while r["status"]["state"] in ("PENDING", "RUNNING"):
            time.sleep(2)
            r = api("GET", f"/api/2.0/sql/statements/{r['statement_id']}")
        if r["status"]["state"] != "SUCCEEDED":
            raise SystemExit(f"SQL failed: {r['status'].get('error', {}).get('message', r['status'])}\n{sql[:400]}")
        return r

    def execute(self, sql):
        self._run(sql)

    def df(self, sql) -> pd.DataFrame:
        r = self._run(sql)
        cols = [c["name"] for c in r["manifest"]["schema"]["columns"]]
        rows = r.get("result", {}).get("data_array", []) or []
        out = pd.DataFrame(rows, columns=cols)
        for c in out.columns:  # the API returns every value as text
            try:
                out[c] = pd.to_numeric(out[c])
            except (ValueError, TypeError):
                pass
        return out


def upload(name: str, frame: pd.DataFrame):
    buf = io.BytesIO()
    frame.to_parquet(buf, index=False)
    api("PUT", f"/api/2.0/fs/files{VOLUME}/{name}.parquet?overwrite=true", data=buf.getvalue(),
        headers={"Content-Type": "application/octet-stream"})


def main():
    if not (HOST and TOKEN):
        raise SystemExit("Set DATABRICKS_HOST and DATABRICKS_TOKEN")
    db = DatabricksSQL()
    db.execute(f"CREATE SCHEMA IF NOT EXISTS {CATALOG}.{SCHEMA}")
    db.execute(f"CREATE VOLUME IF NOT EXISTS {CATALOG}.{SCHEMA}.landing")

    bronze = pd.read_parquet("lake/bronze/prices.parquet")
    bronze["price_date"] = pd.to_datetime(bronze.price_date).dt.date
    tables = {"bronze_prices": engine.with_cash(bronze), **engine.ref_frames()}
    for name, frame in tables.items():
        upload(name, frame)
        db.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM read_files('{VOLUME}/{name}.parquet', format => 'parquet')")
    t0 = time.time()
    lineage = engine.build(db)
    print(f"built {len(lineage)} Delta tables on Databricks in {time.time() - t0:.0f}s")

    # ---- reconcile Databricks against DuckDB (same SQL, two engines)
    local = Path("reports/fund/data")
    checks = []

    def compare(table, keys, cols):
        a = pd.read_csv(local / f"{table}.csv")
        b = db.df(f"SELECT {', '.join(keys + cols)} FROM {table}")
        for k in keys:
            a[k], b[k] = a[k].astype(str).str[:10], b[k].astype(str).str[:10]
        m = a[keys + cols].merge(b, on=keys, suffixes=("_duckdb", "_databricks"))
        gap = max(float((m[f"{c}_duckdb"] - m[f"{c}_databricks"].astype(float)).abs().max()) for c in cols)
        checks.append({"table": table, "rows_duckdb": len(a), "rows_databricks": len(b), "rows_matched": len(m),
                       "max_abs_difference": gap, "status": "PASS" if gap < 1e-9 and len(m) == len(a) == len(b) else "FAIL"})

    compare("gold_performance", ["period"], ["port_ret", "bench_ret", "active_ret"])
    compare("gold_risk", ["window_name"], ["port_vol", "tracking_error", "information_ratio", "beta", "max_drawdown"])
    compare("gold_attribution_monthly", ["month_start", "asset_class"], ["allocation", "selection", "interaction"])
    compare("gold_returns_monthly", ["month_start"], ["port_ret", "bench_ret"])
    dq_db = db.df("SELECT check_name, status FROM dq_results")
    out = {"engine": "Databricks SQL (serverless warehouse)", "catalog": f"{CATALOG}.{SCHEMA}",
           "tables_built": len(lineage), "reconciliation": checks, "dq_on_databricks": dq_db.to_dict("records"),
           "run_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    (local / "databricks_check.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(checks, indent=1))
    if any(c["status"] == "FAIL" for c in checks):
        raise SystemExit("DuckDB and Databricks disagree")


if __name__ == "__main__":
    main()
