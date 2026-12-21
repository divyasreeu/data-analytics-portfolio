"""Generate the Tableau workbook (NYC_Budget_Dashboard.twbx) from the exported marts.

    python tableau/build_workbook.py

Writes a packaged workbook with its data inside as two Tableau extracts (.hyper files,
built with the official Tableau Hyper API), so it opens anywhere in Tableau Public or
Desktop with no setup. Tableau Public only accepts extract-based workbooks.
Rerun after the ETL to refresh the data.
"""
from __future__ import annotations

import tempfile
import zipfile
from html import escape
from pathlib import Path

from tableauhyperapi import (Connection, CreateMode, HyperProcess, SqlType, TableDefinition,
                             TableName, Telemetry, escape_string_literal)

ROOT = Path(__file__).resolve().parent.parent
MARTS = ROOT / "data" / "marts"
OUT = Path(__file__).resolve().parent / "NYC_Budget_Dashboard.twbx"
TWB_NAME = "NYC_Budget_Dashboard.twb"

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK_2 = "#191919", "#666666"

ANN, CYC = "federated.annual", "federated.cycle"


def e(s: str) -> str:
    return escape(s, quote=True)


# ---------------------------------------------------------------- data sources
ANNUAL_COLS = [
    ("fiscal_year", "integer"), ("fy_label", "string"), ("agency_number", "string"),
    ("agency", "string"), ("agency_name", "string"), ("service_area", "string"),
    ("unit_of_appropriation", "string"), ("ps_otps", "string"), ("object_class", "string"),
    ("adopted_amount", "real"), ("modified_amount", "real"),
    ("adopted_positions", "real"), ("modified_positions", "real"),
]
CYCLE_COLS = [
    ("fiscal_year", "integer"), ("fy_label", "string"), ("budget_stage", "string"),
    ("budget_stage_order", "integer"), ("publication_date", "date"), ("agency", "string"),
    ("service_area", "string"), ("plan_amount", "real"), ("plan_positions", "real"),
]

FMT_B = 'c"$"#,##0.0"B";-"$"#,##0.0"B"'
FMT_PCT = "p0.0%"

# name -> (caption, formula, format, datatype, role)
CALCS = {
    ANN: {
        "Calculation_latest_fy": ("Latest Adopted FY",
            "{FIXED : MAX(IF NOT ISNULL([adopted_amount]) THEN [fiscal_year] END)}", None, "integer", "dimension"),
        "Calculation_adopted_b": ("Adopted",
            "SUM([adopted_amount]) / 1000000000", FMT_B, "real", "measure"),
        "Calculation_modified_b": ("Modified",
            "SUM([modified_amount]) / 1000000000", FMT_B, "real", "measure"),
        "Calculation_adopted_latest": ("Latest adopted budget",
            "SUM(IF [fiscal_year] = [Calculation_latest_fy] THEN [adopted_amount] END) / 1000000000",
            FMT_B, "real", "measure"),
        "Calculation_cagr": ("Yearly growth since FY17",
            "POWER(SUM(IF [fiscal_year] = [Calculation_latest_fy] THEN [adopted_amount] END)"
            " / SUM(IF [fiscal_year] = 2017 THEN [adopted_amount] END),"
            " 1 / (MIN([Calculation_latest_fy]) - 2017)) - 1", FMT_PCT, "real", "measure"),
        "Calculation_midyear": ("Added Mid-Year %",
            "(SUM([modified_amount]) - SUM(IF NOT ISNULL([modified_amount]) THEN [adopted_amount] END))"
            " / SUM(IF NOT ISNULL([modified_amount]) THEN [adopted_amount] END)", FMT_PCT, "real", "measure"),
    },
    CYC: {
        "Calculation_plan_b": ("Plan ($B)", "SUM([plan_amount]) / 1000000000", FMT_B, "real", "measure"),
        "Calculation_prelim_to_adopted": ("Change, Preliminary to Adopted ($B)",
            "(SUM(IF [budget_stage] = 'Adopted' THEN [plan_amount] END)"
            " - SUM(IF [budget_stage] = 'Preliminary' THEN [plan_amount] END)) / 1000000000",
            FMT_B, "real", "measure"),
    },
}


def calc_column(name: str, ds: str) -> str:
    caption, formula, fmt, dtype, role = CALCS[ds][name]
    ftype = "quantitative" if role == "measure" else "ordinal"
    fmt_attr = f" default-format='{e(fmt)}'" if fmt else ""
    return (f"<column caption='{e(caption)}' datatype='{dtype}'{fmt_attr} name='[{name}]' "
            f"role='{role}' type='{ftype}'><calculation class='tableau' formula='{e(formula)}' /></column>")


HYPER_TYPES = {"integer": SqlType.int(), "string": SqlType.text(), "real": SqlType.double(),
               "date": SqlType.date()}
EXTRACT_TABLE = TableName("Extract", "Extract")  # the schema/table name Tableau's own extracts use


def make_hyper(csv_path: Path, cols, out_path: Path) -> int:
    """Load one CSV into a .hyper extract. Returns the row count."""
    table = TableDefinition(EXTRACT_TABLE, [
        TableDefinition.Column(c, HYPER_TYPES[t]) for c, t in cols])
    with HyperProcess(telemetry=Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU) as hyper:
        with Connection(hyper.endpoint, out_path, CreateMode.CREATE_AND_REPLACE) as conn:
            conn.catalog.create_schema("Extract")
            conn.catalog.create_table(table)
            return conn.execute_command(
                f"COPY {EXTRACT_TABLE} FROM {escape_string_literal(str(csv_path))} "
                "WITH (format csv, header true, null '')")


def datasource(name: str, caption: str, csv_name: str, cols, color_map: str = "") -> str:
    hyper_name = csv_name.replace(".csv", ".hyper")
    conn = f"hyper.{name.split('.')[1]}"
    calcs = "\n".join(calc_column(n, name) for n in CALCS[name])
    plain = "\n".join(
        f"<column{caption_attr(c)} datatype='{t}' name='[{c}]' role='{'measure' if t == 'real' else 'dimension'}' "
        f"type='{'quantitative' if t == 'real' else 'nominal'}' />"
        for c, t in cols if t in ("string", "real"))
    return f"""
<datasource caption='{e(caption)}' inline='true' name='{name}' version='18.1'>
  <connection class='federated'>
    <named-connections>
      <named-connection caption='{e(caption)}' name='{conn}'>
        <connection authentication='auth-none' author-locale='en_US' class='hyper' dbname='Data/{hyper_name}' default-settings='yes' port='' sslmode='' username='tableau_internal_user' />
      </named-connection>
    </named-connections>
    <relation connection='{conn}' name='Extract' table='[Extract].[Extract]' type='table' />
  </connection>
  <aliases enabled='yes' />
{calcs}
{plain}
  <layout dim-ordering='alphabetic' dim-percentage='0.5' measure-ordering='alphabetic' measure-percentage='0.4' show-structure='true' />
{color_map}
</datasource>"""


def measure_names_color_map(ds: str, mapping: dict[str, str]) -> str:
    maps = "\n".join(
        f"<map to='{color}'><bucket>&quot;[{ds}].[usr:{calc}:qk]&quot;</bucket></map>"
        for calc, color in mapping.items())
    return f"""<style><style-rule element='mark'>
  <encoding attr='color' field='[:Measure Names]' type='palette'>
{maps}
  </encoding></style-rule></style>"""


# ---------------------------------------------------------------- worksheets
CAPTIONS = {"fy_label": "Fiscal Year", "agency": "Agency", "service_area": "Service Area",
            "budget_stage": "Budget Stage", "agency_name": "Agency (full name)",
            "unit_of_appropriation": "Unit of Appropriation", "ps_otps": "PS / OTPS",
            "object_class": "Object Class"}


def caption_attr(col: str) -> str:
    return f" caption='{e(CAPTIONS[col])}'" if col in CAPTIONS else ""


def deps(ds: str, dims=(), calcs=(), extra_cols=()) -> str:
    out = []
    for c in calcs:
        out.append(calc_column(c, ds))
        out.append(f"<column-instance column='[{c}]' derivation='User' name='[usr:{c}:qk]' "
                   f"pivot='key' type='quantitative' />")
    for c in extra_cols:  # calcs referenced by other calcs
        out.append(calc_column(c, ds))
    for d in dims:
        out.append(f"<column{caption_attr(d)} datatype='string' name='[{d}]' role='dimension' type='nominal' />")
        out.append(f"<column-instance column='[{d}]' derivation='None' name='[none:{d}:nk]' "
                   f"pivot='key' type='nominal' />")
    return f"<datasource-dependencies datasource='{ds}'>\n" + "\n".join(out) + "\n</datasource-dependencies>"


def measure_names_filter(ds: str, calcs) -> str:
    members = "\n".join(
        f"<groupfilter function='member' level='[:Measure Names]' "
        f"member='&quot;[{ds}].[usr:{c}:qk]&quot;' />" for c in calcs)
    return (f"<filter class='categorical' column='[{ds}].[:Measure Names]'>"
            f"<groupfilter function='union' user:op='manual'>{members}</groupfilter></filter>")


def min_filter(ds: str, calc: str, minimum: float) -> str:
    return (f"<filter class='quantitative' column='[{ds}].[usr:{calc}:qk]' included-values='in-range'>"
            f"<min>{minimum}</min></filter>")


def worksheet(name: str, title: str, ds: str, ds_caption: str, dependencies: str, rows: str, cols: str,
              mark: str, encodings: str = "", filters: str = "", slices=(), sorts: str = "",
              mark_color: str | None = None, labels: bool = False, subtitle: str = "",
              line_end_labels: bool = False, axis_title: tuple[str, str, str] | None = None,
              cell_format: tuple[str, str] | None = None, cell_font_size: int | None = None) -> str:
    slice_xml = "".join(f"<column>{s}</column>" for s in slices)
    slice_xml = f"<slices>{slice_xml}</slices>" if slice_xml else ""
    fmt = []
    if mark_color:
        fmt.append(f"<format attr='mark-color' value='{mark_color}' />")
    if labels:
        fmt.append("<format attr='mark-labels-show' value='true' />")
        fmt.append("<format attr='mark-labels-cull' value='true' />")
        if line_end_labels:
            fmt.append("<format attr='mark-labels-mode' value='line-ends' />")
    pane_style = f"<style><style-rule element='mark'>{''.join(fmt)}</style-rule></style>" if fmt else ""
    axis_xml = ""
    if axis_title:  # (field, scope, title)
        field, scope, text = axis_title
        axis_xml = (f"\n      <style-rule element='axis'><format attr='title' class='0' field='{field}' "
                    f"scope='{scope}' value='{e(text)}' /></style-rule>")
    if cell_format:  # (field, Tableau number format) for the text in table cells
        axis_xml += (f"\n      <style-rule element='cell'><format attr='text-format' field='{cell_format[0]}' "
                     f"value='{e(cell_format[1])}' /></style-rule>")
    if cell_font_size:
        axis_xml += (f"\n      <style-rule element='cell'><format attr='font-size' value='{cell_font_size}' />"
                     f"<format attr='font-weight' value='bold' /></style-rule>")
    sub = (f"<run>Æ&#10;</run><run fontcolor='{INK_2}' fontsize='9'>{e(subtitle)}</run>" if subtitle else "")
    return f"""
<worksheet name='{e(name)}'>
  <layout-options><title><formatted-text><run bold='true' fontcolor='{INK}' fontsize='12'>{e(title)}</run>{sub}</formatted-text></title></layout-options>
  <table>
    <view>
      <datasources><datasource caption='{e(ds_caption)}' name='{ds}' /></datasources>
      {dependencies}
      {filters}
      {sorts}
      {slice_xml}
      <aggregation value='true' />
    </view>
    <style>
      <style-rule element='worksheet'>
        <format attr='display-field-labels' scope='cols' value='false' />
        <format attr='display-field-labels' scope='rows' value='false' />
      </style-rule>
      <style-rule element='table'>
        <format attr='show-null-value-warning' value='false' />
      </style-rule>{axis_xml}
    </style>
    <panes>
      <pane>
        <view><breakdown value='auto' /></view>
        <mark class='{mark}' />
        {f'<encodings>{encodings}</encodings>' if encodings else ''}
        {pane_style}
      </pane>
    </panes>
    <rows>{rows}</rows>
    <cols>{cols}</cols>
  </table>
</worksheet>"""


ANN_CAP, CYC_CAP = "Budget by Agency (annual)", "Budget Cycle"


def build_worksheets() -> list[str]:
    a = f"[{ANN}]"
    sheets = []

    # 1. KPI tiles
    kpi_calcs = ["Calculation_adopted_latest", "Calculation_cagr"]
    sheets.append(worksheet(
        "KPIs", "City-wide", ANN, ANN_CAP,
        deps(ANN, calcs=kpi_calcs, extra_cols=["Calculation_latest_fy"]),
        rows="", cols=f"{a}.[:Measure Names]", mark="Text",
        encodings=f"<text column='{a}.[Multiple Values]' />",
        filters=measure_names_filter(ANN, kpi_calcs), slices=[f"{a}.[:Measure Names]"], cell_font_size=16))

    # 2. Adopted vs modified, city-wide trend
    trend = ["Calculation_adopted_b", "Calculation_modified_b"]
    sheets.append(worksheet(
        "Budget Trend", "City-wide budget, adopted vs. modified ($B)", ANN, ANN_CAP,
        deps(ANN, dims=["fy_label"], calcs=trend),
        rows=f"{a}.[Multiple Values]", cols=f"{a}.[none:fy_label:nk]", mark="Line",
        encodings=f"<color column='{a}.[:Measure Names]' />",
        filters=measure_names_filter(ANN, trend), slices=[f"{a}.[:Measure Names]"], labels=True,
        line_end_labels=True, axis_title=(f"{a}.[Multiple Values]", "rows", "$ billions"),
        subtitle="Modified = adopted budget plus changes made during the year"))

    # 3. Largest agencies, latest adopted year
    sheets.append(worksheet(
        "Largest Agencies", "Largest agencies, latest adopted budget ($B)", ANN, ANN_CAP,
        deps(ANN, dims=["agency"], calcs=["Calculation_adopted_latest"], extra_cols=["Calculation_latest_fy"]),
        rows=f"{a}.[none:agency:nk]", cols=f"{a}.[usr:Calculation_adopted_latest:qk]", mark="Bar",
        filters=min_filter(ANN, "Calculation_adopted_latest", 1.5),
        slices=[f"{a}.[usr:Calculation_adopted_latest:qk]"],
        sorts=(f"<sort class='computed' column='{a}.[none:agency:nk]' direction='DESC' "
               f"using='{a}.[usr:Calculation_adopted_latest:qk]' />"),
        mark_color=BLUE, labels=True))

    # 4. Heatmap: spending by service area over time
    sheets.append(worksheet(
        "Service Area Heatmap", "Adopted budget by service area and fiscal year ($ billions)", ANN, ANN_CAP,
        deps(ANN, dims=["service_area", "fy_label"], calcs=["Calculation_adopted_b"]),
        rows=f"{a}.[none:service_area:nk]", cols=f"{a}.[none:fy_label:nk]", mark="Square",
        encodings=(f"<color column='{a}.[usr:Calculation_adopted_b:qk]' />"
                   f"<text column='{a}.[usr:Calculation_adopted_b:qk]' />"),
        sorts=(f"<sort class='computed' column='{a}.[none:service_area:nk]' direction='DESC' "
               f"using='{a}.[usr:Calculation_adopted_b:qk]' />"), labels=True,
        cell_format=(f"{a}.[usr:Calculation_adopted_b:qk]", "*0.0")))

    # 5. Growth by agency
    sheets.append(worksheet(
        "Agency Growth", "Annual growth, FY17 to latest adopted budget", ANN, ANN_CAP,
        deps(ANN, dims=["agency"], calcs=["Calculation_cagr", "Calculation_adopted_latest"],
             extra_cols=["Calculation_latest_fy"]),
        rows=f"{a}.[none:agency:nk]", cols=f"{a}.[usr:Calculation_cagr:qk]", mark="Bar",
        filters=min_filter(ANN, "Calculation_adopted_latest", 1.5),
        slices=[f"{a}.[usr:Calculation_adopted_latest:qk]"],
        sorts=(f"<sort class='computed' column='{a}.[none:agency:nk]' direction='DESC' "
               f"using='{a}.[usr:Calculation_cagr:qk]' />"),
        mark_color=BLUE, labels=True, subtitle="Agencies with at least $1.5B in the latest adopted budget"))

    # 6. Mid-year additions
    sheets.append(worksheet(
        "Mid-Year Changes", "Share added to the budget during the year", ANN, ANN_CAP,
        deps(ANN, dims=["fy_label"], calcs=["Calculation_midyear"]),
        rows=f"{a}.[usr:Calculation_midyear:qk]", cols=f"{a}.[none:fy_label:nk]", mark="Bar",
        mark_color=ORANGE, labels=True, subtitle="Modified budget vs. adopted budget, city-wide"))

    # 7. Budget cycle: how much the adopted budget moved from the Mayor's first proposal
    c = f"[{CYC}]"
    sheets.append(worksheet(
        "Budget Cycle", "Change from the Mayor's Preliminary budget to the Adopted budget ($B)", CYC, CYC_CAP,
        deps(CYC, dims=["fy_label"], calcs=["Calculation_prelim_to_adopted"]),
        rows=f"{c}.[usr:Calculation_prelim_to_adopted:qk]", cols=f"{c}.[none:fy_label:nk]", mark="Bar",
        mark_color=BLUE, labels=True,
        subtitle="Adopted (June) minus Preliminary (Jan/Feb), city-wide. FY17 has no Preliminary publication in the dataset."))
    return sheets


# ---------------------------------------------------------------- dashboards
def zone_sheet(zid: int, name: str, x: int, y: int, w: int, h: int, title: bool = True) -> str:
    return (f"<zone h='{h}' id='{zid}' name='{e(name)}' show-title='{str(title).lower()}' "
            f"w='{w}' x='{x}' y='{y}' />")


def zone_legend(zid: int, sheet: str, field: str, x: int, y: int, w: int, h: int) -> str:
    return (f"<zone h='{h}' id='{zid}' leg-item-layout='horz' name='{e(sheet)}' pane-specification-id='0' "
            f"param='{field}' show-title='false' type='color' w='{w}' x='{x}' y='{y}' />")


def zone_text(zid: int, text: str, sub: str, x: int, y: int, w: int, h: int) -> str:
    return (f"<zone h='{h}' id='{zid}' type='text' w='{w}' x='{x}' y='{y}'><formatted-text>"
            f"<run bold='true' fontcolor='{INK}' fontsize='20'>{e(text)}</run><run>Æ&#10;</run>"
            f"<run fontcolor='{INK_2}' fontsize='10'>{e(sub)}</run></formatted-text></zone>")


def dashboard(name: str, zones: list[str]) -> str:
    return f"""
<dashboard name='{e(name)}'>
  <style />
  <datasources>
    <datasource caption='{e(ANN_CAP)}' name='{ANN}' />
    <datasource caption='{e(CYC_CAP)}' name='{CYC}' />
  </datasources>
  <zones>
    <zone h='100000' id='1' type='layout-basic' w='100000' x='0' y='0'>
{''.join(zones)}
    </zone>
  </zones>
</dashboard>"""


SOURCE = ("Source: NYC Open Data, Expense Budget (mwzb-yiwb). Budgeted amounts, not actual spending. "
          "Net of intra-city transfers. Service areas are this project's grouping.")


def build_dashboards() -> list[str]:
    overview = dashboard("Overview", [
        zone_text(2, "NYC Expense Budget, FY2016–FY2027", SOURCE, 0, 0, 62000, 10000),
        zone_sheet(3, "KPIs", 62000, 0, 38000, 10000, title=False),
        zone_sheet(4, "Budget Trend", 0, 10000, 55000, 41000),
        zone_legend(7, "Budget Trend", f"[{ANN}].[:Measure Names]", 0, 51000, 55000, 4000),
        zone_sheet(5, "Largest Agencies", 55000, 10000, 45000, 90000),
        zone_sheet(6, "Service Area Heatmap", 0, 55000, 55000, 45000),
    ])
    growth = dashboard("Growth and Budget Cycle", [
        zone_text(2, "Where the budget grew, and how it changes each year", SOURCE, 0, 0, 100000, 10000),
        zone_sheet(3, "Agency Growth", 0, 10000, 45000, 90000),
        zone_sheet(4, "Mid-Year Changes", 45000, 10000, 55000, 42000),
        zone_sheet(5, "Budget Cycle", 45000, 52000, 55000, 48000),
    ])
    return [overview, growth]


SHEET_NAMES = ["KPIs", "Budget Trend", "Largest Agencies", "Service Area Heatmap",
               "Agency Growth", "Mid-Year Changes", "Budget Cycle"]
DASHBOARD_SHEETS = {
    "Overview": ["KPIs", "Budget Trend", "Largest Agencies", "Service Area Heatmap"],
    "Growth and Budget Cycle": ["Agency Growth", "Mid-Year Changes", "Budget Cycle"],
}


def worksheet_window(name: str) -> str:
    # Same card layout Tableau writes for a new sheet: filters/marks on the left, shelves on top.
    return f"""<window class='worksheet' name='{e(name)}'>
  <cards>
    <edge name='left'><strip size='160'><card type='pages' /><card type='filters' /><card type='marks' /></strip></edge>
    <edge name='top'>
      <strip size='2147483647'><card type='columns' /></strip>
      <strip size='2147483647'><card type='rows' /></strip>
      <strip size='31'><card type='title' /></strip>
    </edge>
  </cards>
</window>"""


def dashboard_window(name: str, sheets: list[str], maximized: bool) -> str:
    views = "".join(f"<viewpoint name='{e(s)}'><zoom type='entire-view' /></viewpoint>" for s in sheets)
    max_attr = " maximized='true'" if maximized else ""
    return (f"<window class='dashboard'{max_attr} name='{e(name)}'>"
            f"<viewpoints>{views}</viewpoints><active id='-1' /></window>")


def build_twb() -> str:
    ann_colors = measure_names_color_map(ANN, {"Calculation_adopted_b": BLUE, "Calculation_modified_b": ORANGE})
    windows = "\n".join(worksheet_window(n) for n in SHEET_NAMES)
    windows += "\n" + "\n".join(dashboard_window(d, s, i == 0) for i, (d, s) in enumerate(DASHBOARD_SHEETS.items()))
    return f"""<?xml version='1.0' encoding='utf-8' ?>
<workbook original-version='18.1' source-build='2026.1.2' source-platform='mac' version='18.1' xmlns:user='http://www.tableausoftware.com/xml/user'>
  <preferences>
    <preference name='ui.encoding.shelf.height' value='24' />
    <preference name='ui.shelf.height' value='26' />
  </preferences>
  <datasources>
{datasource(ANN, ANN_CAP, "tableau_budget_annual.csv", ANNUAL_COLS, ann_colors)}
{datasource(CYC, CYC_CAP, "tableau_budget_cycle.csv", CYCLE_COLS)}
  </datasources>
  <worksheets>
{''.join(build_worksheets())}
  </worksheets>
  <dashboards>
{''.join(build_dashboards())}
  </dashboards>
  <windows source-height='30'>
{windows}
  </windows>
</workbook>
"""


def main() -> None:
    twb = build_twb()
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(TWB_NAME, twb)
        for stem, cols in (("tableau_budget_annual", ANNUAL_COLS), ("tableau_budget_cycle", CYCLE_COLS)):
            hyper_path = Path(tmp) / f"{stem}.hyper"
            n = make_hyper(MARTS / f"{stem}.csv", cols, hyper_path)
            z.write(hyper_path, f"Data/{stem}.hyper")
            print(f"  {stem}.hyper: {n} rows")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
