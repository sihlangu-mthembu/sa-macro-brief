"""Generate a Power BI project (PBIP) for the fund analytics gold tables.

    python powerbi/build_pbip.py            -> powerbi/Fund analytics.pbip (+ .Report and .SemanticModel folders)

Open the .pbip in Power BI Desktop and click Refresh. The model loads the gold tables straight from this
repo with Power Query (Web.Contents on the raw CSVs), so the dashboard always shows the latest daily run.
Everything is text (TMSL model, report layout), so it is version-controlled and reviewable like code.
"""
import json
import uuid
from pathlib import Path

NAME = "Fund analytics"
OUT = Path(__file__).parent
BASE = "https://raw.githubusercontent.com/sihlangu-mthembu/sa-macro-brief/main/reports/fund/data/"

# table -> (csv, [(column, type)], extra M step or None)
T = "text"
D = "double"
I = "int64"
DT = "dateTime"
TABLES = {
    "Performance": ("gold_performance", [("period", T), ("ord", I), ("start_date", DT), ("end_date", DT), ("days", I),
                                          ("port_ret", D), ("bench_ret", D), ("active_ret", D)], None),
    "Risk": ("gold_risk", [("window_name", T), ("days", I), ("port_vol", D), ("bench_vol", D), ("tracking_error", D),
                           ("information_ratio", D), ("beta", D), ("var95_1day", D), ("max_drawdown", D)], None),
    "Growth": ("gold_index_daily", [("price_date", DT), ("port_ret", D), ("bench_ret", D), ("active_ret", D),
                                    ("port_index", D), ("bench_index", D), ("days_back", I)], None),
    "Attribution YTD": ("gold_attribution_linked", [("asset_class", T), ("allocation", D), ("selection", D),
                                                    ("interaction", D), ("total_effect", D), ("port_ret", D),
                                                    ("bench_ret", D), ("active_ret", D), ("period", T)],
                        'Table.SelectRows(Typed, each [period] = "YTD")'),
    "Monthly attribution": ("gold_attribution_monthly", [("month_start", DT), ("asset_class", T), ("wp", D), ("wb", D),
                                                         ("rp", D), ("rb", D), ("rp_total", D), ("rb_total", D),
                                                         ("allocation", D), ("selection", D), ("interaction", D),
                                                         ("total_effect", D)], None),
    "Compliance": ("gold_compliance_latest", [("price_date", DT), ("limit_id", I), ("regime", T), ("rule_name", T),
                                              ("kind", T), ("limit_value", D), ("exposure", D), ("status", T)], None),
    "Data quality": ("dq_results", [("check_name", T), ("status", T), ("measured", D), ("detail", T)], None),
}
M_TYPE = {T: "type text", D: "type number", I: "Int64.Type", DT: "type datetime"}

MEASURES = {  # on the Performance table
    "YTD fund return": ('CALCULATE(SUM(Performance[port_ret]), Performance[period] = "YTD")', "0.00%"),
    "YTD benchmark return": ('CALCULATE(SUM(Performance[bench_ret]), Performance[period] = "YTD")', "0.00%"),
    "YTD active return": ("[YTD fund return] - [YTD benchmark return]", "+0.00%;-0.00%;0.00%"),
    "Tracking error (1y)": ('CALCULATE(SUM(Risk[tracking_error]), Risk[window_name] = "1 year")', "0.00%"),
    "Information ratio (1y)": ('CALCULATE(SUM(Risk[information_ratio]), Risk[window_name] = "1 year")', "0.00"),
    "Max drawdown": ('CALCULATE(SUM(Risk[max_drawdown]), Risk[window_name] = "Since inception")', "0.00%"),
    "Limits breached": ('CALCULATE(COUNTROWS(Compliance), Compliance[status] = "BREACH") + 0', "0"),
    "Controls failed": ('CALCULATE(COUNTROWS(\'Data quality\'), \'Data quality\'[status] = "FAIL") + 0', "0"),
    "Valuation date": ("MAX(Growth[price_date])", "dd mmm yyyy"),
}
PCT_COLUMNS = {"port_ret", "bench_ret", "active_ret", "port_vol", "bench_vol", "tracking_error", "var95_1day",
               "max_drawdown", "allocation", "selection", "interaction", "total_effect", "wp", "wb", "rp", "rb",
               "rp_total", "rb_total", "limit_value", "exposure"}


def m_expression(csv, cols, extra):
    types = ", ".join(f'{{"{c}", {M_TYPE[t]}}}' for c, t in cols)
    lines = [
        "let",
        f'    Source = Csv.Document(Web.Contents("{BASE}{csv}.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
        "    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),",
        f'    Typed = Table.TransformColumnTypes(Promoted, {{{types}}}, "en-US")' + ("," if extra else ""),
    ]
    if extra:
        lines.append(f"    Filtered = {extra}")
    lines += ["in", "    Filtered" if extra else "    Typed"]
    return lines


def model():
    tables = []
    for name, (csv, cols, extra) in TABLES.items():
        t = {"name": name, "lineageTag": str(uuid.uuid4()),
             "columns": [{"name": c, "dataType": {T: "string"}.get(t, t), "sourceColumn": c, "lineageTag": str(uuid.uuid4()),
                          "summarizeBy": "none" if t in (T, DT) or c in ("ord", "limit_id", "days_back") else "sum",
                          **({"formatString": "0.00%"} if c in PCT_COLUMNS else {}),
                          **({"formatString": "dd mmm yyyy"} if t == DT else {})}
                         for c, t in cols],
             "partitions": [{"name": f"{name}-partition", "mode": "import",
                             "source": {"type": "m", "expression": m_expression(csv, cols, extra)}}]}
        if name == "Performance":
            t["measures"] = [{"name": k, "expression": v, "formatString": f, "lineageTag": str(uuid.uuid4())}
                             for k, (v, f) in MEASURES.items()]
        tables.append(t)
    return {"compatibilityLevel": 1567,
            "model": {"culture": "en-US", "defaultPowerBIDataSourceVersion": "powerBI_V3",
                      "sourceQueryCulture": "en-US", "dataAccessOptions": {"legacyRedirects": True, "returnErrorValuesAsNull": True},
                      "tables": tables, "annotations": [{"name": "PBI_QueryOrder", "value": json.dumps(list(TABLES))}]}}


# ------------------------------------------------------------------ report layout (legacy report.json)
def col(src, prop):
    return {"Column": {"Expression": {"SourceRef": {"Source": src}}, "Property": prop}}


NO_TOTALS = {"total": [{"properties": {"totals": {"expr": {"Literal": {"Value": "false"}}}}}]}


def visual(name, vtype, x, y, w, h, entities, selects, projections, title, objects=None, names=None):
    from_ = [{"Name": a, "Entity": e, "Type": 0} for a, e in entities]
    cfg = {"name": name, "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": 0, "width": w, "height": h}}],
           "singleVisual": {"visualType": vtype, "projections": projections,
                            "prototypeQuery": {"Version": 2, "From": from_, "Select": selects},
                            "drillFilterOtherVisuals": True,
                            "vcObjects": {"title": [{"properties": {
                                "show": {"expr": {"Literal": {"Value": "true"}}},
                                "text": {"expr": {"Literal": {"Value": f"'{title}'"}}}}}]}}}
    if objects:
        cfg["singleVisual"]["objects"] = objects
    if names:  # friendly legend / header labels
        cfg["singleVisual"]["columnProperties"] = {q: {"displayName": n} for q, n in names.items()}
    return {"x": x, "y": y, "z": 0, "width": w, "height": h, "config": json.dumps(cfg), "filters": "[]"}


def measure_sel(prop):
    return {"Measure": {"Expression": {"SourceRef": {"Source": "p"}}, "Property": prop}, "Name": f"Performance.{prop}"}


def sum_sel(src, entity, prop):
    return {"Aggregation": {"Expression": col(src, prop), "Function": 0}, "Name": f"Sum({entity}.{prop})"}


def card(name, measure, x, y):
    return visual(name, "card", x, y, 200, 110, [("p", "Performance")], [measure_sel(measure)],
                  {"Values": [{"queryRef": f"Performance.{measure}"}]}, measure)


def report():
    vs = []
    for i, m in enumerate(["YTD fund return", "YTD benchmark return", "YTD active return", "Tracking error (1y)",
                           "Information ratio (1y)", "Limits breached"]):
        vs.append(card(f"card{i}", m, 20 + i * 207, 60))
    # growth of fund vs benchmark
    vs.append(visual("growth", "lineChart", 20, 185, 720, 300, [("g", "Growth")],
                     [{**col("g", "price_date"), "Name": "Growth.price_date"},
                      sum_sel("g", "Growth", "port_index"), sum_sel("g", "Growth", "bench_index")],
                     {"Category": [{"queryRef": "Growth.price_date", "active": True}],
                      "Y": [{"queryRef": "Sum(Growth.port_index)"}, {"queryRef": "Sum(Growth.bench_index)"}]},
                     "Growth of R1: fund vs benchmark",
                     names={"Growth.price_date": "Date", "Sum(Growth.port_index)": "Fund",
                            "Sum(Growth.bench_index)": "Benchmark"}))
    # YTD attribution by asset class
    vs.append(visual("attribution", "clusteredBarChart", 750, 185, 510, 300, [("a", "Attribution YTD")],
                     [{**col("a", "asset_class"), "Name": "Attribution YTD.asset_class"},
                      sum_sel("a", "Attribution YTD", "allocation"), sum_sel("a", "Attribution YTD", "selection"),
                      sum_sel("a", "Attribution YTD", "interaction")],
                     {"Category": [{"queryRef": "Attribution YTD.asset_class", "active": True}],
                      "Y": [{"queryRef": "Sum(Attribution YTD.allocation)"}, {"queryRef": "Sum(Attribution YTD.selection)"},
                            {"queryRef": "Sum(Attribution YTD.interaction)"}]},
                     "YTD attribution by asset class (Brinson-Fachler, Carino-linked)",
                     names={"Attribution YTD.asset_class": "Asset class", "Sum(Attribution YTD.allocation)": "Allocation",
                            "Sum(Attribution YTD.selection)": "Selection",
                            "Sum(Attribution YTD.interaction)": "Interaction"}))
    # compliance table
    vs.append(visual("compliance", "tableEx", 20, 495, 720, 210, [("c", "Compliance")],
                     [{**col("c", "rule_name"), "Name": "Compliance.rule_name"},
                      {**col("c", "kind"), "Name": "Compliance.kind"},
                      sum_sel("c", "Compliance", "limit_value"), sum_sel("c", "Compliance", "exposure"),
                      {**col("c", "status"), "Name": "Compliance.status"}],
                     {"Values": [{"queryRef": "Compliance.rule_name"}, {"queryRef": "Compliance.kind"},
                                 {"queryRef": "Sum(Compliance.limit_value)"}, {"queryRef": "Sum(Compliance.exposure)"},
                                 {"queryRef": "Compliance.status"}]},
                     "Regulation 28 and mandate limits (latest day)", objects=NO_TOTALS,
                     names={"Compliance.rule_name": "Rule", "Compliance.kind": "Type",
                            "Sum(Compliance.limit_value)": "Limit", "Sum(Compliance.exposure)": "Exposure",
                            "Compliance.status": "Status"}))
    # data-quality table
    vs.append(visual("dq", "tableEx", 750, 495, 510, 210, [("d", "Data quality")],
                     [{**col("d", "check_name"), "Name": "Data quality.check_name"},
                      {**col("d", "status"), "Name": "Data quality.status"}],
                     {"Values": [{"queryRef": "Data quality.check_name"}, {"queryRef": "Data quality.status"}]},
                     "Data-quality controls (this run)", objects=NO_TOTALS,
                     names={"Data quality.check_name": "Check", "Data quality.status": "Status"}))
    # title text box
    title = {"name": "title", "layouts": [{"id": 0, "position": {"x": 20, "y": 8, "z": 1, "width": 1240, "height": 45}}],
             "singleVisual": {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": [{
                 "textRuns": [{"value": "Demo Balanced Fund (Reg 28) vs composite benchmark",
                               "textStyle": {"fontSize": "18pt", "fontWeight": "bold", "color": "#1F3864"}},
                              {"value": "   ·   Demo fund from JSE ETFs; illustration only, not advice",
                               "textStyle": {"fontSize": "10pt", "color": "#808080"}}]}]}}]}}}
    vs.append({"x": 20, "y": 8, "z": 1, "width": 1240, "height": 45, "config": json.dumps(title), "filters": "[]"})
    cfg = {"version": "5.43", "activeSectionIndex": 0,
           "themeCollection": {"customTheme": {"name": THEME_FILE, "version": "5.43", "type": 1}}}
    return {"config": json.dumps(cfg),
            "layoutOptimization": 0, "filters": "[]",
            "resourcePackages": [{"resourcePackage": {"name": "RegisteredResources", "type": 1, "disabled": False,
                                                      "items": [{"type": 202, "path": THEME_FILE, "name": THEME_FILE}]}}],
            "sections": [{"name": "FundDashboard", "displayName": "Fund dashboard", "displayOption": 1, "ordinal": 0,
                          "width": 1280, "height": 720, "config": "{}", "filters": "[]", "visualContainers": vs}]}


THEME_FILE = "FundTheme.json"
THEME = {"name": "Fund analytics", "dataColors": ["#1F3864", "#2E75B6", "#9DC3E6", "#C55A11", "#548235", "#7F7F7F",
                                                  "#BF9000", "#843C0C"],
         "background": "#FFFFFF", "foreground": "#252423", "tableAccent": "#1F3864",
         "good": "#548235", "neutral": "#BF9000", "bad": "#C00000"}


def write(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2), encoding="utf-8")


def main():
    write(OUT / f"{NAME}.pbip", {"version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
                                 "settings": {"enableAutoRecovery": True}})
    write(OUT / f"{NAME}.Report" / "definition.pbir",
          {"version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    write(OUT / f"{NAME}.Report" / "report.json", report())
    write(OUT / f"{NAME}.Report" / "StaticResources" / "RegisteredResources" / THEME_FILE, THEME)
    write(OUT / f"{NAME}.SemanticModel" / "definition.pbism", {"version": "1.0", "settings": {}})
    write(OUT / f"{NAME}.SemanticModel" / "model.bim", model())
    (OUT / ".gitignore").write_text("**/.pbi/localSettings.json\n**/.pbi/cache.abf\n")
    print("written", OUT / f"{NAME}.pbip")


if __name__ == "__main__":
    main()
