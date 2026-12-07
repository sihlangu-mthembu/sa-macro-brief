"""Client report workbook: commentary, performance, attribution, risk, compliance, data quality and lineage.

Same conventions as the Macro Brief: blue = data from the gold tables, black = formulas, so a reviewer can
see which numbers are inputs and which are calculated, and every total re-adds in Excel.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from . import config

NAVY, BLUE = "1F3864", "0000FF"
H = Font(bold=True, color="FFFFFF")
HF = PatternFill("solid", fgColor=NAVY)
TITLE = Font(bold=True, size=14, color=NAVY)
INPUT = Font(color=BLUE)
THIN = Border(bottom=Side(style="thin", color="BFBFBF"))
PCT = "0.00%;[Red]-0.00%"
STATUS = {"PASS": "C6EFCE", "WARN": "FFEB9C", "BREACH": "FFC7CE", "FAIL": "FFC7CE"}


def _header(ws, row, cols, start=1):
    for j, c in enumerate(cols, start):
        cell = ws.cell(row, j, c)
        cell.font, cell.fill = H, HF
        cell.alignment = Alignment(wrap_text=True, vertical="center")


def _widths(ws, widths):
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def _status_colours(ws, rng):
    for k, colour in STATUS.items():
        ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=[f'"{k}"'],
                                                      fill=PatternFill("solid", fgColor=colour)))


def build(engine, comm: dict, meta: dict, path: Path) -> Path:
    wb = Workbook()

    # ---------------- Summary
    ws = wb.active
    ws.title = "Summary"
    ws["A1"], ws["A1"].font = config.FUND_NAME, TITLE
    ws["A2"] = f"Monthly report: {comm['month']} · valuation data to {meta['valuation_date']} · {config.CURRENCY}"
    ws["A3"] = f"Benchmark: {config.BENCHMARK_NAME}. Demo fund built from JSE-listed ETFs for illustration; not a real fund."
    ws["A3"].font = Font(italic=True, color="808080")
    perf = engine.df("SELECT * FROM gold_performance ORDER BY ord")
    _header(ws, 5, ["Period", "From", "To", "Fund", "Benchmark", "Active (fund − benchmark)"])
    for i, r in enumerate(perf.itertuples(), 6):
        ws.cell(i, 1, r.period)
        ws.cell(i, 2, pd.Timestamp(r.start_date).date()).number_format = "dd mmm yyyy"
        ws.cell(i, 3, pd.Timestamp(r.end_date).date()).number_format = "dd mmm yyyy"
        for j, v in ((4, r.port_ret), (5, r.bench_ret)):
            c = ws.cell(i, j, float(v))
            c.number_format, c.font = PCT, INPUT
        ws.cell(i, 6, f"=D{i}-E{i}").number_format = PCT
    row = 6 + len(perf) + 1
    ws.cell(row, 1, "Commentary").font = Font(bold=True, size=12, color=NAVY)
    ws.cell(row, 3, comm["source"]).font = Font(italic=True, color="808080")
    row += 1
    c = comm["commentary"]
    for section in ("headline", "performance", "attribution", "risk_and_compliance"):
        lines = [c.get(section)] if section == "headline" else c.get(section, [])
        for line in lines:
            if line:
                cell = ws.cell(row, 1, ("• " if section != "headline" else "") + line)
                cell.font = Font(bold=section == "headline")
                ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=6)
                cell.alignment = Alignment(wrap_text=True, vertical="top")
                ws.row_dimensions[row].height = 30
                row += 1
    if comm["removed"]:
        row += 1
        ws.cell(row, 1, f"Removed by the fact-check ({len(comm['removed'])}):").font = Font(bold=True, color="C00000")
        for x in comm["removed"]:
            row += 1
            ws.cell(row, 1, f"✗ {x['text']}  — {x['reason']}").font = Font(color="808080", size=9)
    dq = engine.df("SELECT status, COUNT(*) AS n FROM dq_results GROUP BY status").set_index("status").n.to_dict()
    cl = engine.df("SELECT status, COUNT(*) AS n FROM gold_compliance_latest GROUP BY status").set_index("status").n.to_dict()
    row += 2
    ws.cell(row, 1, "Controls this run").font = Font(bold=True, size=12, color=NAVY)
    ws.cell(row + 1, 1, "Data-quality checks")
    ws.cell(row + 1, 2, " · ".join(f"{k} {v}" for k, v in sorted(dq.items())))
    ws.cell(row + 2, 1, "Limits (latest day)")
    ws.cell(row + 2, 2, " · ".join(f"{k} {v}" for k, v in sorted(cl.items())))
    ws.cell(row + 3, 1, "Lineage")
    ws.cell(row + 3, 2, f"run {meta['run_id']} · code {meta['code_version']} · {meta['engine']} · bronze sha256 {meta['bronze_sha256']}")
    _widths(ws, [22, 14, 14, 12, 12, 22])

    # ---------------- Performance (monthly, with formulas and a chart)
    ws = wb.create_sheet("Performance")
    ws["A1"], ws["A1"].font = "Monthly returns", TITLE
    m = engine.df("SELECT * FROM gold_returns_monthly ORDER BY month_start")
    _header(ws, 3, ["Month", "Fund", "Benchmark", "Active", "Fund growth of R100", "Benchmark growth of R100"])
    for i, r in enumerate(m.itertuples(), 4):
        ws.cell(i, 1, pd.Timestamp(r.month_start).date()).number_format = "mmm yyyy"
        for j, v in ((2, r.port_ret), (3, r.bench_ret)):
            cell = ws.cell(i, j, float(v))
            cell.number_format, cell.font = PCT, INPUT
        ws.cell(i, 4, f"=B{i}-C{i}").number_format = PCT
        ws.cell(i, 5, f"=100*(1+B{i})" if i == 4 else f"=E{i - 1}*(1+B{i})").number_format = "0.00"
        ws.cell(i, 6, f"=100*(1+C{i})" if i == 4 else f"=F{i - 1}*(1+C{i})").number_format = "0.00"
    last = 3 + len(m)
    ch = LineChart()
    ch.title, ch.y_axis.title, ch.height, ch.width = "Growth of R100", "R", 8, 18
    ch.add_data(Reference(ws, min_col=5, min_row=3, max_col=6, max_row=last), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=4, max_row=last))
    ws.add_chart(ch, "H3")
    _widths(ws, [12, 11, 11, 11, 16, 18])

    # ---------------- Attribution
    ws = wb.create_sheet("Attribution")
    ws["A1"], ws["A1"].font = f"Brinson-Fachler attribution by asset class: {comm['month']}", TITLE
    month = pd.Timestamp(comm["month"]).date().replace(day=1)
    a = engine.df(f"SELECT * FROM gold_attribution_monthly WHERE month_start = DATE '{month}' ORDER BY asset_class")
    cols = ["Asset class", "Fund weight", "Benchmark weight", "Fund return", "Benchmark return",
            "Allocation", "Selection", "Interaction", "Total"]
    _header(ws, 3, cols)
    for i, r in enumerate(a.itertuples(), 4):
        ws.cell(i, 1, r.asset_class)
        for j, v in enumerate((r.wp, r.wb, r.rp, r.rb, r.allocation, r.selection, r.interaction), 2):
            cell = ws.cell(i, j, float(v))
            cell.number_format, cell.font = PCT, INPUT
        ws.cell(i, 9, f"=SUM(F{i}:H{i})").number_format = PCT
    t = 4 + len(a)
    ws.cell(t, 1, "Total").font = Font(bold=True)
    for j in range(2, 10):
        if j in (4, 5):
            continue
        L = get_column_letter(j)
        ws.cell(t, j, f"=SUM({L}4:{L}{t - 1})").number_format = PCT
    ws.cell(t, 4, f"=SUMPRODUCT(B4:B{t - 1},D4:D{t - 1})").number_format = PCT
    ws.cell(t, 5, f"=SUMPRODUCT(C4:C{t - 1},E4:E{t - 1})").number_format = PCT
    ws.cell(t + 1, 1, "Check: total effect − (fund − benchmark)")
    ws.cell(t + 1, 9, f"=ROUND(I{t}-(D{t}-E{t}),10)").number_format = "0.0000000000"
    ws.cell(t + 2, 1, "Allocation = (wp − wb)(Rb_i − Rb); selection = wb(Rp_i − Rb_i); interaction = (wp − wb)(Rp_i − Rb_i). "
                      "A class the benchmark doesn't hold is measured at the fund's own return.").font = Font(italic=True, size=9)
    r0 = t + 5
    ws.cell(r0 - 1, 1, "Linked over several months (Carino), so effects add up to the compounded active return").font = Font(bold=True, color=NAVY)
    lk = engine.df("SELECT * FROM gold_attribution_linked ORDER BY period DESC, asset_class")
    _header(ws, r0, ["Period", "Asset class", "Allocation", "Selection", "Interaction", "Total", "Active return"])
    for i, r in enumerate(lk.itertuples(), r0 + 1):
        ws.cell(i, 1, r.period)
        ws.cell(i, 2, r.asset_class)
        for j, v in enumerate((r.allocation, r.selection, r.interaction), 3):
            cell = ws.cell(i, j, float(v))
            cell.number_format, cell.font = PCT, INPUT
        ws.cell(i, 6, f"=SUM(C{i}:E{i})").number_format = PCT
        cell = ws.cell(i, 7, float(r.active_ret))
        cell.number_format, cell.font = PCT, INPUT
    _widths(ws, [18, 16, 16, 13, 13, 12, 12, 12, 12])

    # ---------------- Risk
    ws = wb.create_sheet("Risk")
    ws["A1"], ws["A1"].font = "Ex-post risk (daily returns, annualised with 252 days)", TITLE
    rk = engine.df("SELECT * FROM gold_risk ORDER BY days")
    _header(ws, 3, ["Window", "Days", "Fund volatility", "Benchmark volatility", "Tracking error", "Information ratio",
                    "Beta", "1-day VaR (95%, historical)", "Maximum drawdown"])
    for i, r in enumerate(rk.itertuples(), 4):
        vals = [r.window_name, int(r.days), r.port_vol, r.bench_vol, r.tracking_error, r.information_ratio, r.beta,
                r.var95_1day, r.max_drawdown]
        for j, v in enumerate(vals, 1):
            cell = ws.cell(i, j, float(v) if j > 2 else v)
            if j > 2:
                cell.font = INPUT
                cell.number_format = "0.00" if j in (6, 7) else PCT
    _widths(ws, [16, 8, 14, 14, 14, 14, 8, 16, 16])

    # ---------------- Compliance
    ws = wb.create_sheet("Compliance")
    ws["A1"], ws["A1"].font = "Regulation 28 and mandate limits (end-of-day weights)", TITLE
    cl = engine.df("SELECT * FROM gold_compliance_latest ORDER BY limit_id")
    _header(ws, 3, ["Regime", "Rule", "Type", "Limit", "Exposure", "Headroom", "Status"])
    for i, r in enumerate(cl.itertuples(), 4):
        ws.cell(i, 1, "Regulation 28" if r.regime == "REG28" else "Fund mandate")
        ws.cell(i, 2, r.rule_name)
        ws.cell(i, 3, r.kind)
        for j, v in ((4, r.limit_value), (5, r.exposure)):
            cell = ws.cell(i, j, float(v))
            cell.number_format, cell.font = PCT, INPUT
        ws.cell(i, 6, f'=IF(C{i}="max",D{i}-E{i},E{i}-D{i})').number_format = PCT
        ws.cell(i, 7, r.status)
    _status_colours(ws, f"G4:G{3 + len(cl)}")
    r0 = 5 + len(cl)
    ws.cell(r0, 1, "History of warnings and breaches").font = Font(bold=True, color=NAVY)
    ev = engine.df("SELECT * FROM gold_compliance_events ORDER BY rule_name, status")
    _header(ws, r0 + 1, ["Rule", "Status", "First day", "Last day", "Days", "Highest exposure", "Limit"])
    for i, r in enumerate(ev.itertuples(), r0 + 2):
        ws.cell(i, 1, r.rule_name)
        ws.cell(i, 2, r.status)
        ws.cell(i, 3, pd.Timestamp(r.first_date).date()).number_format = "dd mmm yyyy"
        ws.cell(i, 4, pd.Timestamp(r.last_date).date()).number_format = "dd mmm yyyy"
        ws.cell(i, 5, int(r.days))
        ws.cell(i, 6, float(r.max_exposure)).number_format = PCT
        ws.cell(i, 7, float(r.limit_value)).number_format = PCT
    _status_colours(ws, f"B{r0 + 2}:B{r0 + 2 + max(len(ev), 1)}")
    _widths(ws, [30, 30, 8, 10, 10, 16, 10])

    # ---------------- Holdings
    ws = wb.create_sheet("Holdings")
    ws["A1"], ws["A1"].font = f"Holdings on {meta['valuation_date']} (weights drift from target between month-end rebalances)", TITLE
    hd = engine.df("SELECT * FROM gold_holdings_latest ORDER BY side DESC, asset_class, instrument_id")
    _header(ws, 3, ["Fund / benchmark", "Instrument", "Name", "Asset class", "Target weight", "Current weight", "Drift"])
    for i, r in enumerate(hd.itertuples(), 4):
        for j, v in enumerate((r.side, r.instrument_id, r.name, r.asset_class), 1):
            ws.cell(i, j, v)
        for j, v in ((5, r.target_weight), (6, r.weight)):
            cell = ws.cell(i, j, float(v))
            cell.number_format, cell.font = PCT, INPUT
        ws.cell(i, 7, f"=F{i}-E{i}").number_format = PCT
    _widths(ws, [16, 12, 36, 16, 13, 14, 10])

    # ---------------- Data quality and lineage
    ws = wb.create_sheet("Data quality & lineage")
    ws["A1"], ws["A1"].font = "Data-quality checks and controls (run before the report is released)", TITLE
    q = engine.df("SELECT * FROM dq_results")
    _header(ws, 3, ["Check", "Status", "Measured", "What it measures"])
    for i, r in enumerate(q.itertuples(), 4):
        ws.cell(i, 1, r.check_name)
        ws.cell(i, 2, r.status)
        ws.cell(i, 3, float(r.measured)).number_format = "0.###E+0" if abs(r.measured) and abs(r.measured) < 1e-3 else "0"
        ws.cell(i, 4, r.detail)
    _status_colours(ws, f"B4:B{3 + len(q)}")
    ex = engine.df("SELECT * FROM dq_exceptions ORDER BY price_date, instrument_id")
    r0 = 6 + len(q)
    ws.cell(r0, 1, "Exceptions to check at source").font = Font(bold=True, color=NAVY)
    _header(ws, r0 + 1, ["Date / instrument", "Issue", "Raw price", "Price used"])
    for i, r in enumerate(ex.itertuples(), r0 + 2):
        ws.cell(i, 1, f"{pd.Timestamp(r.price_date).date()} · {r.instrument_id}")
        ws.cell(i, 2, r.issue)
        ws.cell(i, 3, None if pd.isna(r.raw_close) else float(r.raw_close))
        ws.cell(i, 4, float(r.used_close))
    r0 = r0 + 3 + max(len(ex), 1)
    ws.cell(r0, 1, "Lineage: which code built each table, from what").font = Font(bold=True, color=NAVY)
    ln = engine.df("SELECT * FROM lineage")
    _header(ws, r0 + 1, ["Table", "Built by", "Depends on", "Rows", "Code/data hash"])
    for i, r in enumerate(ln.itertuples(), r0 + 2):
        for j, v in enumerate((r.table_name, r.built_by, r.depends_on, int(r.rows), r.sql_sha256), 1):
            ws.cell(i, j, v)
    _widths(ws, [52, 10, 14, 70, 14])

    # ---------------- About
    ws = wb.create_sheet("About")
    notes = [
        ("What this is", "A demo of an automated monthly fund report: data lands in a bronze layer, SQL builds silver and gold "
                         "tables (DuckDB here; the same SQL runs on Databricks), controls run, an AI drafts the commentary and code "
                         "checks every sentence against the gold tables before it reaches the report."),
        ("Data", "Total-return closes of JSE-listed ETFs from Yahoo Finance (dividends reinvested). Cash accrues at "
                 f"{config.CASH_RATE:.2%} a year (assumption: SARB repo rate). Prices are cleaned for one-day bad ticks and "
                 "gaps are filled with the last good price; both are counted on the Data quality sheet."),
        ("Fund", f"{config.FUND_NAME}: rebalanced to target weights at each month start, buy-and-hold inside the month."),
        ("Attribution", "Brinson-Fachler by asset class each month (arithmetic); several months linked with the Carino method."),
        ("Risk", "Volatility and tracking error from daily returns × √252; VaR is the 5th percentile daily return; drawdown "
                 "from the running peak of the fund's index."),
        ("Compliance", "Regulation 28 limits (offshore 45%, equities 75%, property 25%, commodities 10%) and tighter fund-mandate "
                       "limits checked on every day's end-of-day weights; WARN within the buffer, BREACH over the limit."),
        ("Colour code", "Blue = data from the gold tables; black = Excel formulas."),
        ("Disclaimer", "Illustration only, not investment advice. Not affiliated with any fund, index or ETF provider."),
    ]
    ws["A1"], ws["A1"].font = "About this report", TITLE
    for i, (k, v) in enumerate(notes, 3):
        ws.cell(i, 1, k).font = Font(bold=True)
        cell = ws.cell(i, 2, v)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[i].height = 48
    _widths(ws, [16, 110])

    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path
