"""
Generate real, Tableau Public 2026.3-compatible packaged workbooks (.twb + .twbx)
AND production-ready Power BI developer packs (measures.dax, power_query.m,
data_model_and_build_guide.md, clean CSVs) for ALL 5 MBA capstone projects.

Note on Power BI (.pbix): Power BI Desktop compiles .pbix as a proprietary binary
format and is not installed on this machine. Rather than creating a fake/corrupt
.pbix, each project includes a complete, copy-paste-ready DAX + Power Query M +
star-schema guide + clean CSV pack so any user can assemble the .pbix in <5 min.
"""

import html
import shutil
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
import pandas as pd

BASE = Path(__file__).resolve().parent


def xe(s: str) -> str:
    return html.escape(str(s), quote=True)


def make_twb_xml(
    ds_name: str,
    ds_caption: str,
    csv_filename: str,
    csv_dir: str,
    columns: list[dict],
    calcs: list[dict],
    worksheets: list[dict],
    dashboard_name: str,
    dashboard_title: str,
    dashboard_subtitle: str,
    dash_sheets: list[str],
) -> str:
    """
    Build valid Tableau 18.1 / 2026.3 XML workbook using a textscan CSV connection.
    Inside .twbx, csv_dir='Data' points to Data/<csv_filename>.
    """
    col_xml = []
    for c in calcs:
        fmt_attr = f" default-format='{xe(c['format'])}'" if c.get("format") else ""
        col_xml.append(
            f"      <column caption='{xe(c['caption'])}' datatype='{c['datatype']}'{fmt_attr} "
            f"name='[{c['id']}]' role='{c['role']}' type='{c['type']}'>\n"
            f"        <calculation class='tableau' formula='{xe(c['formula'])}' />\n"
            f"      </column>"
        )
    for col in columns:
        fmt_attr = f" default-format='{xe(col['format'])}'" if col.get("format") else ""
        col_xml.append(
            f"      <column datatype='{col['datatype']}'{fmt_attr} "
            f"name='[{col['name']}]' role='{col['role']}' type='{col['type']}' />"
        )

    # Metadata records for CSV textscan
    meta_records = []
    for i, col in enumerate(columns):
        t_type = {"string": "string", "real": "real", "integer": "integer", "date": "date"}.get(col["datatype"], "string")
        meta_records.append(
            f"          <metadata-record class='column'>\n"
            f"            <remote-name>{xe(col['name'])}</remote-name>\n"
            f"            <remote-type>{129 if t_type=='string' else (5 if t_type=='real' else 20)}</remote-type>\n"
            f"            <local-name>[{col['name']}]</local-name>\n"
            f"            <parent-name>[{csv_filename}]</parent-name>\n"
            f"            <remote-alias>{xe(col['name'])}</remote-alias>\n"
            f"            <ordinal>{i}</ordinal>\n"
            f"            <local-type>{t_type}</local-type>\n"
            f"            <aggregation>{'Sum' if col['role']=='measure' else 'Count'}</aggregation>\n"
            f"            <contains-null>true</contains-null>\n"
            f"          </metadata-record>"
        )

    ws_xml = []
    win_ws_xml = []
    for ws in worksheets:
        deps = []
        used_calcs = [c for c in calcs if c["id"] in ws.get("calcs", [])]
        for c in used_calcs:
            fmt_attr = f" default-format='{xe(c['format'])}'" if c.get("format") else ""
            deps.append(
                f"            <column caption='{xe(c['caption'])}' datatype='{c['datatype']}'{fmt_attr} "
                f"name='[{c['id']}]' role='{c['role']}' type='{c['type']}'>\n"
                f"              <calculation class='tableau' formula='{xe(c['formula'])}' />\n"
                f"            </column>"
            )
        for cname in ws.get("raw_cols", []):
            col = next(x for x in columns if x["name"] == cname)
            fmt_attr = f" default-format='{xe(col['format'])}'" if col.get("format") else ""
            deps.append(
                f"            <column datatype='{col['datatype']}'{fmt_attr} "
                f"name='[{col['name']}]' role='{col['role']}' type='{col['type']}' />"
            )
        for ci in ws["instances"]:
            deps.append(
                f"            <column-instance column='[{ci['col']}]' derivation='{ci['deriv']}' "
                f"name='[{ci['name']}]' pivot='key' type='{ci['type']}' />"
            )

        color_enc = ""
        if ws.get("color"):
            color_enc = f"              <color column='[{ds_name}].[{ws['color']}]' />\n"
        text_enc = ""
        if ws.get("label"):
            text_enc = f"              <text column='[{ds_name}].[{ws['label']}]' />\n"

        filter_xml = ""
        if ws.get("measure_names_filter"):
            members = "\n".join(
                f"              <groupfilter function='member' level='[:Measure Names]' member='&quot;[{ds_name}].[{m}]&quot;' />"
                for m in ws["measure_names_filter"]
            )
            filter_xml = (
                f"          <filter class='categorical' column='[{ds_name}].[:Measure Names]'>\n"
                f"            <groupfilter function='union' user:op='manual'>\n{members}\n            </groupfilter>\n"
                f"          </filter>\n"
                f"          <slices><column>[{ds_name}].[:Measure Names]</column></slices>\n"
            )

        ws_xml.append(
            f"    <worksheet name='{xe(ws['name'])}'>\n"
            f"      <layout-options>\n"
            f"        <title><formatted-text><run bold='true' fontcolor='#0F2942' fontsize='12'>{xe(ws['title'])}</run></formatted-text></title>\n"
            f"      </layout-options>\n"
            f"      <table>\n"
            f"        <view>\n"
            f"          <datasources><datasource caption='{xe(ds_caption)}' name='{ds_name}' /></datasources>\n"
            f"          <datasource-dependencies datasource='{ds_name}'>\n"
            + "\n".join(deps) + "\n"
            f"          </datasource-dependencies>\n"
            + filter_xml +
            f"          <aggregation value='true' />\n"
            f"        </view>\n"
            f"        <style>\n"
            f"          <style-rule element='table'><format attr='band-size' scope='rows' value='1' /></style-rule>\n"
            f"        </style>\n"
            f"        <panes>\n"
            f"          <pane selection-relaxation-option='selection-relaxation-allow'>\n"
            f"            <view><breakdown value='auto' /></view>\n"
            f"            <mark class='{ws.get('mark', 'Bar')}' />\n"
            f"            <encodings>\n{color_enc}{text_enc}            </encodings>\n"
            f"            <style><style-rule element='mark'><format attr='mark-labels-show' value='true' /></style-rule></style>\n"
            f"          </pane>\n"
            f"        </panes>\n"
            f"        <rows>{xe(ws['rows'])}</rows>\n"
            f"        <cols>{xe(ws['cols'])}</cols>\n"
            f"      </table>\n"
            f"    </worksheet>"
        )
        win_ws_xml.append(
            f"    <window class='worksheet' name='{xe(ws['name'])}'>\n"
            f"      <cards>\n"
            f"        <edge name='left'><strip size='160'><card type='pages' /><card type='filters' /><card type='marks' /></strip></edge>\n"
            f"        <edge name='top'><strip size='2147483647'><card type='columns' /></strip><strip size='2147483647'><card type='rows' /></strip><strip size='31'><card type='title' /></strip></edge>\n"
            f"      </cards>\n"
            f"    </window>"
        )

    # Dashboard layout zones (header + subtitle + sheets stacked cleanly in 2 rows or 1-top/2-bottom)
    n_ds = len(dash_sheets)
    zones = [
        f"            <zone forceUpdate='true' h='8000' id='1' type='text' w='97600' x='1200' y='1500'>\n"
        f"              <formatted-text><run bold='true' fontcolor='#0F2942' fontsize='15'>{xe(dashboard_title)}</run></formatted-text>\n"
        f"              <zone-style><format attr='margin' value='2' /><format attr='padding' value='6' /><format attr='background-color' value='#E6F4F1' /></zone-style>\n"
        f"            </zone>",
        f"            <zone forceUpdate='true' h='5500' id='2' type='text' w='97600' x='1200' y='9500'>\n"
        f"              <formatted-text><run fontcolor='#334155' fontsize='10'>{xe(dashboard_subtitle)}</run></formatted-text>\n"
        f"              <zone-style><format attr='margin' value='2' /><format attr='padding' value='4' /><format attr='background-color' value='#F8FAFC' /></zone-style>\n"
        f"            </zone>",
    ]
    if n_ds == 2:
        zones.append(f"            <zone h='40000' id='3' name='{xe(dash_sheets[0])}' w='97600' x='1200' y='16000'><zone-style><format attr='margin' value='4' /></zone-style></zone>")
        zones.append(f"            <zone h='41000' id='4' name='{xe(dash_sheets[1])}' w='97600' x='1200' y='57000'><zone-style><format attr='margin' value='4' /></zone-style></zone>")
    else:
        zones.append(f"            <zone h='40000' id='3' name='{xe(dash_sheets[0])}' w='48000' x='1200' y='16000'><zone-style><format attr='margin' value='4' /></zone-style></zone>")
        zones.append(f"            <zone h='40000' id='4' name='{xe(dash_sheets[1])}' w='48600' x='50200' y='16000'><zone-style><format attr='margin' value='4' /></zone-style></zone>")
        zones.append(f"            <zone h='41000' id='5' name='{xe(dash_sheets[2])}' w='97600' x='1200' y='57000'><zone-style><format attr='margin' value='4' /></zone-style></zone>")

    vps = "\n".join(f"        <viewpoint name='{xe(s)}' />" for s in dash_sheets)

    return (
        "<?xml version='1.0' encoding='utf-8' ?>\n"
        "<workbook original-version='18.1' source-build='2026.3.0 (20263.26.1214.1327)' source-platform='win' version='18.1' xmlns:user='http://www.tableausoftware.com/xml/user'>\n"
        "  <preferences />\n"
        "  <datasources>\n"
        f"    <datasource caption='{xe(ds_caption)}' inline='true' name='{ds_name}' version='18.1'>\n"
        "      <connection class='federated'>\n"
        "        <named-connections>\n"
        f"          <named-connection caption='{xe(csv_filename)}' name='textscan.{ds_name.split('.')[-1]}'>\n"
        f"            <connection class='textscan' directory='{xe(csv_dir)}' filename='{xe(csv_filename)}' password='' server='' />\n"
        "          </named-connection>\n"
        "        </named-connections>\n"
        f"        <relation connection='textscan.{ds_name.split('.')[-1]}' name='{xe(csv_filename)}' table='[{xe(csv_filename)}]' type='table'>\n"
        "          <columns character-set='UTF-8' header='yes' locale='en_US' separator=',' />\n"
        "        </relation>\n"
        "        <metadata-records>\n"
        + "\n".join(meta_records) + "\n"
        "        </metadata-records>\n"
        "      </connection>\n"
        + "\n".join(col_xml) + "\n"
        "    </datasource>\n"
        "  </datasources>\n"
        "  <worksheets>\n"
        + "\n".join(ws_xml) + "\n"
        "  </worksheets>\n"
        "  <dashboards>\n"
        f"    <dashboard name='{xe(dashboard_name)}'>\n"
        "      <style />\n"
        "      <size maxheight='820' maxwidth='1260' minheight='820' minwidth='1260' />\n"
        "      <zones>\n"
        "        <zone h='100000' id='100' type='layout-basic' w='100000' x='0' y='0'>\n"
        "          <zone h='98000' id='101' type='layout-flow' param='vert' w='98000' x='1000' y='1000'>\n"
        + "\n".join(zones) + "\n"
        "          </zone>\n"
        "        </zone>\n"
        "      </zones>\n"
        "    </dashboard>\n"
        "  </dashboards>\n"
        "  <windows source-height='30'>\n"
        + "\n".join(win_ws_xml) + "\n"
        f"    <window class='dashboard' maximized='true' name='{xe(dashboard_name)}'>\n"
        f"      <viewpoints>\n{vps}\n      </viewpoints>\n"
        "      <active id='-1' />\n"
        "    </window>\n"
        "  </windows>\n"
        "</workbook>\n"
    )


def save_tableau_and_package(proj_dir: Path, slug: str, csv_src: Path, twb_kwargs: dict):
    tab_dir = proj_dir / "tableau"
    tab_dir.mkdir(parents=True, exist_ok=True)
    csv_name = csv_src.name

    # Standalone .twb referencing sibling Data folder inside tableau/
    data_sub = tab_dir / "Data"
    data_sub.mkdir(exist_ok=True)
    shutil.copy2(csv_src, data_sub / csv_name)

    xml_str = make_twb_xml(csv_filename=csv_name, csv_dir="Data", **twb_kwargs)
    # Validate XML strictly!
    ET.fromstring(xml_str.encode("utf-8"))

    twb_path = tab_dir / f"{slug}.twb"
    twb_path.write_text(xml_str, encoding="utf-8")

    # Packaged .twbx zip with .twb + Data/<csv_name>
    twbx_path = tab_dir / f"{slug}.twbx"
    with zipfile.ZipFile(twbx_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(twb_path, arcname=f"{slug}.twb")
        zf.write(csv_src, arcname=f"Data/{csv_name}")

    return twb_path, twbx_path


def save_powerbi_pack(proj_dir: Path, csv_files: list[Path], dax_text: str, pq_text: str, guide_md: str):
    pbi_dir = proj_dir / "powerbi"
    pbi_data = pbi_dir / "data"
    pbi_data.mkdir(parents=True, exist_ok=True)
    for f in csv_files:
        shutil.copy2(f, pbi_data / f.name)
    (pbi_dir / "measures.dax").write_text(dax_text, encoding="utf-8")
    (pbi_dir / "power_query.m").write_text(pq_text, encoding="utf-8")
    (pbi_dir / "data_model_and_build_guide.md").write_text(guide_md, encoding="utf-8")
    return pbi_dir


def build_all():
    # =========================================================================
    # PROJECT 01 — SaaS Retention & Unit Economics
    # =========================================================================
    p1 = BASE / "01_saas_retention_unit_economics"
    df1 = pd.read_csv(p1 / "data/raw/Telco-Customer-Churn.csv")
    df1["TotalCharges"] = pd.to_numeric(df1["TotalCharges"], errors="coerce").fillna(0.0)
    df1["ChurnFlag"] = (df1["Churn"] == "Yes").astype(int)
    p1_clean = p1 / "data/processed/tableau_telco_clean.csv"
    df1.to_csv(p1_clean, index=False)

    ds1 = "federated.saas01"
    save_tableau_and_package(p1, "SaaS_Retention_Dashboard", p1_clean, dict(
        ds_name=ds1, ds_caption="Telco Churn (SaaS Benchmark)",
        columns=[
            {"name": "customerID", "datatype": "string", "role": "dimension", "type": "nominal"},
            {"name": "Contract", "datatype": "string", "role": "dimension", "type": "nominal"},
            {"name": "PaymentMethod", "datatype": "string", "role": "dimension", "type": "nominal"},
            {"name": "InternetService", "datatype": "string", "role": "dimension", "type": "nominal"},
            {"name": "Churn", "datatype": "string", "role": "dimension", "type": "nominal"},
            {"name": "tenure", "datatype": "integer", "role": "measure", "type": "quantitative"},
            {"name": "MonthlyCharges", "datatype": "real", "role": "measure", "type": "quantitative", "format": 'c"$"#,##0.00'},
            {"name": "TotalCharges", "datatype": "real", "role": "measure", "type": "quantitative", "format": 'c"$"#,##0.00'},
            {"name": "ChurnFlag", "datatype": "integer", "role": "measure", "type": "quantitative"},
        ],
        calcs=[
            {"id": "Calc_ChurnRate", "caption": "Logo Churn Rate %", "datatype": "real", "role": "measure", "type": "quantitative", "format": "p0.0%", "formula": "AVG([ChurnFlag])"},
            {"id": "Calc_ChurnedMRR", "caption": "Churned MRR ($)", "datatype": "real", "role": "measure", "type": "quantitative", "format": 'c"$"#,##0', "formula": "SUM(IF [Churn] = \"Yes\" THEN [MonthlyCharges] ELSE 0 END)"},
            {"id": "Calc_RevChurn", "caption": "Revenue Churn %", "datatype": "real", "role": "measure", "type": "quantitative", "format": "p0.0%", "formula": "[Calc_ChurnedMRR] / SUM([MonthlyCharges])"},
            {"id": "Calc_TenureBand", "caption": "Tenure Band", "datatype": "string", "role": "dimension", "type": "nominal", "formula": 'IF [tenure] <= 6 THEN "1. M0-M6" ELSEIF [tenure] <= 12 THEN "2. M7-M12" ELSEIF [tenure] <= 24 THEN "3. M13-M24" ELSEIF [tenure] <= 48 THEN "4. M25-M48" ELSE "5. M49-M72" END'},
        ],
        worksheets=[
            {
                "name": "Churned MRR by Contract", "title": "Churned MRR ($) by Contract & Payment Method",
                "calcs": ["Calc_ChurnedMRR", "Calc_ChurnRate"], "raw_cols": ["Contract", "PaymentMethod"],
                "instances": [
                    {"col": "Contract", "deriv": "None", "name": "none:Contract:nk", "type": "nominal"},
                    {"col": "PaymentMethod", "deriv": "None", "name": "none:PaymentMethod:nk", "type": "nominal"},
                    {"col": "Calc_ChurnedMRR", "deriv": "User", "name": "usr:Calc_ChurnedMRR:qk", "type": "quantitative"},
                    {"col": "Calc_ChurnRate", "deriv": "User", "name": "usr:Calc_ChurnRate:qk", "type": "quantitative"},
                ],
                "mark": "Bar", "color": "usr:Calc_ChurnRate:qk", "label": "usr:Calc_ChurnedMRR:qk",
                "rows": f"([{ds1}].[none:Contract:nk] / [{ds1}].[none:PaymentMethod:nk])",
                "cols": f"[{ds1}].[usr:Calc_ChurnedMRR:qk]",
            },
            {
                "name": "Tenure Hazard Curve", "title": "Logo Churn Rate % by Tenure Band (Onboarding Risk)",
                "calcs": ["Calc_TenureBand", "Calc_ChurnRate"], "raw_cols": [],
                "instances": [
                    {"col": "Calc_TenureBand", "deriv": "None", "name": "none:Calc_TenureBand:nk", "type": "nominal"},
                    {"col": "Calc_ChurnRate", "deriv": "User", "name": "usr:Calc_ChurnRate:qk", "type": "quantitative"},
                ],
                "mark": "Line", "label": "usr:Calc_ChurnRate:qk",
                "rows": f"[{ds1}].[usr:Calc_ChurnRate:qk]",
                "cols": f"[{ds1}].[none:Calc_TenureBand:nk]",
            },
            {
                "name": "Segment KPI Summary", "title": "Executive Segment Table — MRR, Churned MRR & Rev Churn %",
                "calcs": ["Calc_ChurnedMRR", "Calc_ChurnRate", "Calc_RevChurn"], "raw_cols": ["Contract", "MonthlyCharges"],
                "instances": [
                    {"col": "Contract", "deriv": "None", "name": "none:Contract:nk", "type": "nominal"},
                    {"col": "MonthlyCharges", "deriv": "Sum", "name": "sum:MonthlyCharges:qk", "type": "quantitative"},
                    {"col": "Calc_ChurnedMRR", "deriv": "User", "name": "usr:Calc_ChurnedMRR:qk", "type": "quantitative"},
                    {"col": "Calc_ChurnRate", "deriv": "User", "name": "usr:Calc_ChurnRate:qk", "type": "quantitative"},
                    {"col": "Calc_RevChurn", "deriv": "User", "name": "usr:Calc_RevChurn:qk", "type": "quantitative"},
                ],
                "measure_names_filter": ["sum:MonthlyCharges:qk", "usr:Calc_ChurnedMRR:qk", "usr:Calc_ChurnRate:qk", "usr:Calc_RevChurn:qk"],
                "mark": "Automatic", "label": "Multiple Values",
                "rows": f"[{ds1}].[none:Contract:nk]",
                "cols": f"[{ds1}].[:Measure Names]",
            },
        ],
        dashboard_name="Executive Retention Dashboard",
        dashboard_title="SaaS Retention, Churn & MRR Leakage — Executive Dashboard",
        dashboard_subtitle="7,043 accounts | Logo Churn: 26.5% | Rev Churn: 30.5% | 86.9% of churned MRR is Month-to-month | Open worksheets to explore filters & tooltips.",
        dash_sheets=["Churned MRR by Contract", "Tenure Hazard Curve", "Segment KPI Summary"],
    ))
    save_powerbi_pack(
        p1,
        [p1_clean, p1 / "data/processed/sql_05_mrr_waterfall.csv", p1 / "data/processed/scored_active_accounts.csv"],
        dax_text="""// ============================================================
// Project 01 — SaaS Retention & Unit Economics DAX Measures
// Table: tableau_telco_clean
// ============================================================

Total Accounts = COUNTROWS(tableau_telco_clean)

Active Accounts = CALCULATE([Total Accounts], tableau_telco_clean[Churn] = "No")

Churned Accounts = CALCULATE([Total Accounts], tableau_telco_clean[Churn] = "Yes")

Logo Churn Rate % = DIVIDE([Churned Accounts], [Total Accounts], 0)

Total MRR Exposure = SUM(tableau_telco_clean[MonthlyCharges])

Active MRR = CALCULATE([Total MRR Exposure], tableau_telco_clean[Churn] = "No")

Active ARR = [Active MRR] * 12

Churned MRR = CALCULATE([Total MRR Exposure], tableau_telco_clean[Churn] = "Yes")

Revenue Churn % = DIVIDE([Churned MRR], [Total MRR Exposure], 0)

Avg Active ARPU = CALCULATE(AVERAGE(tableau_telco_clean[MonthlyCharges]), tableau_telco_clean[Churn] = "No")

MTM Share of Churned MRR % =
    DIVIDE(
        CALCULATE([Churned MRR], tableau_telco_clean[Contract] = "Month-to-month"),
        [Churned MRR],
        0
    )

Indicative LTV (75% GM) = DIVIDE([Avg Active ARPU] * 0.75, [Logo Churn Rate %], 0)
""",
        pq_text="""// Power Query M — Import Project 01 clean CSV (update folder path to your local powerbi/data folder)
let
    Source = Csv.Document(File.Contents("C:\\Users\\Subrat\\Downloads\\Games\\mba-analytics-portfolio\\01_saas_retention_unit_economics\\powerbi\\data\\tableau_telco_clean.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.None]),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(PromotedHeaders, {
        {"customerID", type text}, {"Contract", type text}, {"PaymentMethod", type text},
        {"InternetService", type text}, {"tenure", Int64.Type}, {"MonthlyCharges", Currency.Type},
        {"TotalCharges", Currency.Type}, {"Churn", type text}, {"ChurnFlag", Int64.Type}
    }),
    TenureBand = Table.AddColumn(Typed, "TenureBand", each
        if [tenure] <= 6 then "1. M0-M6"
        else if [tenure] <= 12 then "2. M7-M12"
        else if [tenure] <= 24 then "3. M13-M24"
        else if [tenure] <= 48 then "4. M25-M48"
        else "5. M49-M72", type text)
in
    TenureBand
""",
        guide_md="""# Power BI Build Guide — Project 01 (SaaS Retention)

> **Why no `.pbix` binary?** Power BI Desktop is not installed on this machine and `.pbix` is a proprietary binary format. Use `power_query.m` + `measures.dax` + `data/*.csv` below to assemble the live `.pbix` in ~5 minutes.

## Star Schema
```mermaid
erDiagram
    tableau_telco_clean ||--o| scored_active_accounts : "customerID (1:1)"
    sql_05_mrr_waterfall {
        string period_month
        double starting_mrr
        double new_mrr
        double churned_mrr
        double ending_mrr
    }
```

## Recommended 2-Page Report Layout
1. **Page 1 — Executive Retention Overview:** 5 KPI Cards (`Active ARR`, `Logo Churn %`, `Revenue Churn %`, `Churned MRR`, `MTM Share %`), Clustered Bar (`Churned MRR` by `Contract` & `PaymentMethod`), Line Chart (`Logo Churn %` by `TenureBand`), Slicers (`Contract`, `InternetService`).
2. **Page 2 — Actionable Target List:** Table from `scored_active_accounts.csv` sorted by `expected_12m_gp_at_risk` descending with slicer on `recommended_action`.
""",
    )

    # =========================================================================
    # PROJECT 02 — Retail Margin Bridge, Pricing & Inventory
    # =========================================================================
    p2 = BASE / "02_retail_margin_inventory_optimization"
    sheets = pd.read_excel(p2 / "data/raw/SampleSuperstore.xlsx", sheet_name=None)
    ord_df = (
        sheets["Orders"]
        .merge(sheets["Product"].drop_duplicates("Product ID"), on="Product ID", how="left")
        .merge(sheets["Customer"].drop_duplicates("Customer ID"), on="Customer ID", how="left")
        .merge(sheets["Returns"].drop_duplicates("Order ID"), on="Order ID", how="left")
    )
    ord_df["Returned"] = ord_df["Returned"].fillna("No")
    ord_df["Order Date"] = pd.to_datetime(ord_df["Order Date"]).dt.strftime("%Y-%m-%d")
    p2_clean = p2 / "data/processed/tableau_retail_flat.csv"
    ord_df.to_csv(p2_clean, index=False)

    ds2 = "federated.retail02"
    save_tableau_and_package(p2, "Retail_Margin_Inventory_Dashboard", p2_clean, dict(
        ds_name=ds2, ds_caption="Retail Star Schema (Flat Extract)",
        columns=[
            {"name": "Order ID", "datatype": "string", "role": "dimension", "type": "nominal"},
            {"name": "Order Date", "datatype": "date", "role": "dimension", "type": "ordinal"},
            {"name": "Category", "datatype": "string", "role": "dimension", "type": "nominal"},
            {"name": "Sub-Category", "datatype": "string", "role": "dimension", "type": "nominal"},
            {"name": "Region", "datatype": "string", "role": "dimension", "type": "nominal"},
            {"name": "Segment", "datatype": "string", "role": "dimension", "type": "nominal"},
            {"name": "Returned", "datatype": "string", "role": "dimension", "type": "nominal"},
            {"name": "Sales", "datatype": "real", "role": "measure", "type": "quantitative", "format": 'c"$"#,##0'},
            {"name": "Profit", "datatype": "real", "role": "measure", "type": "quantitative", "format": 'c"$"#,##0'},
            {"name": "Quantity", "datatype": "integer", "role": "measure", "type": "quantitative"},
            {"name": "Discount", "datatype": "real", "role": "measure", "type": "quantitative", "format": "p0.0%"},
        ],
        calcs=[
            {"id": "Calc_GM", "caption": "Gross Margin %", "datatype": "real", "role": "measure", "type": "quantitative", "format": "p0.0%", "formula": "SUM([Profit]) / SUM([Sales])"},
            {"id": "Calc_DiscBand", "caption": "Discount Band", "datatype": "string", "role": "dimension", "type": "nominal", "formula": 'IF [Discount] = 0 THEN "1. No Discount" ELSEIF [Discount] <= 0.1 THEN "2. 1-10%" ELSEIF [Discount] <= 0.2 THEN "3. 11-20%" ELSEIF [Discount] <= 0.3 THEN "4. 21-30%" ELSEIF [Discount] <= 0.4 THEN "5. 31-40%" ELSE "6. Over 40%" END'},
            {"id": "Calc_CustLTV", "caption": "Customer Lifetime Sales (LOD)", "datatype": "real", "role": "measure", "type": "quantitative", "format": 'c"$"#,##0', "formula": "{ FIXED [Region], [Segment] : SUM([Sales]) }"},
        ],
        worksheets=[
            {
                "name": "Discount Margin Cliff", "title": "Gross Margin % by Discount Band (>20% Turns Negative)",
                "calcs": ["Calc_DiscBand", "Calc_GM"], "raw_cols": [],
                "instances": [
                    {"col": "Calc_DiscBand", "deriv": "None", "name": "none:Calc_DiscBand:nk", "type": "nominal"},
                    {"col": "Calc_GM", "deriv": "User", "name": "usr:Calc_GM:qk", "type": "quantitative"},
                ],
                "mark": "Bar", "color": "usr:Calc_GM:qk", "label": "usr:Calc_GM:qk",
                "rows": f"[{ds2}].[usr:Calc_GM:qk]",
                "cols": f"[{ds2}].[none:Calc_DiscBand:nk]",
            },
            {
                "name": "Sub-Category Profit", "title": "Total Profit ($) by Category & Sub-Category",
                "calcs": ["Calc_GM"], "raw_cols": ["Category", "Sub-Category", "Profit"],
                "instances": [
                    {"col": "Category", "deriv": "None", "name": "none:Category:nk", "type": "nominal"},
                    {"col": "Sub-Category", "deriv": "None", "name": "none:Sub-Category:nk", "type": "nominal"},
                    {"col": "Profit", "deriv": "Sum", "name": "sum:Profit:qk", "type": "quantitative"},
                    {"col": "Calc_GM", "deriv": "User", "name": "usr:Calc_GM:qk", "type": "quantitative"},
                ],
                "mark": "Bar", "color": "sum:Profit:qk", "label": "sum:Profit:qk",
                "rows": f"([{ds2}].[none:Category:nk] / [{ds2}].[none:Sub-Category:nk])",
                "cols": f"[{ds2}].[sum:Profit:qk]",
            },
            {
                "name": "Regional Scorecard", "title": "Regional Sales, Profit & Gross Margin %",
                "calcs": ["Calc_GM"], "raw_cols": ["Region", "Sales", "Profit"],
                "instances": [
                    {"col": "Region", "deriv": "None", "name": "none:Region:nk", "type": "nominal"},
                    {"col": "Sales", "deriv": "Sum", "name": "sum:Sales:qk", "type": "quantitative"},
                    {"col": "Profit", "deriv": "Sum", "name": "sum:Profit:qk", "type": "quantitative"},
                    {"col": "Calc_GM", "deriv": "User", "name": "usr:Calc_GM:qk", "type": "quantitative"},
                ],
                "measure_names_filter": ["sum:Sales:qk", "sum:Profit:qk", "usr:Calc_GM:qk"],
                "mark": "Automatic", "label": "Multiple Values",
                "rows": f"[{ds2}].[none:Region:nk]",
                "cols": f"[{ds2}].[:Measure Names]",
            },
        ],
        dashboard_name="Executive Margin Dashboard",
        dashboard_title="Retail Margin Bridge & Pricing Discipline — Executive Dashboard",
        dashboard_subtitle="$1.10M Sales | 12.1% Margin | Discounts >40% yield -85% margin (-$51.5K) | Capping at 20% lifts modeled profit by +$93.9K.",
        dash_sheets=["Discount Margin Cliff", "Sub-Category Profit", "Regional Scorecard"],
    ))
    save_powerbi_pack(
        p2,
        [p2_clean, p2 / "data/processed/abc_xyz_skus.csv", p2 / "data/processed/safety_stock_frontier.csv"],
        dax_text="""// Project 02 — Retail Margin Bridge & Inventory DAX Measures
Total Sales = SUM(tableau_retail_flat[Sales])
Total Profit = SUM(tableau_retail_flat[Profit])
Gross Margin % = DIVIDE([Total Profit], [Total Sales], 0)
Units Sold = SUM(tableau_retail_flat[Quantity])
Avg Discount % = AVERAGE(tableau_retail_flat[Discount])
Returned Orders = CALCULATE(DISTINCTCOUNT(tableau_retail_flat[Order ID]), tableau_retail_flat[Returned] = "Yes")
Order Return Rate % = DIVIDE([Returned Orders], DISTINCTCOUNT(tableau_retail_flat[Order ID]), 0)
Loss on Red Lines = CALCULATE(SUM(tableau_retail_flat[Profit]), tableau_retail_flat[Profit] < 0)
Unprofitable Lines % = DIVIDE(CALCULATE(COUNTROWS(tableau_retail_flat), tableau_retail_flat[Profit] < 0), COUNTROWS(tableau_retail_flat), 0)
""",
        pq_text="""// Power Query M — Project 02 Retail Flat Extract
let
    Source = Csv.Document(File.Contents("C:\\Users\\Subrat\\Downloads\\Games\\mba-analytics-portfolio\\02_retail_margin_inventory_optimization\\powerbi\\data\\tableau_retail_flat.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Headers, {{"Order Date", type date}, {"Sales", Currency.Type}, {"Profit", Currency.Type}, {"Quantity", Int64.Type}, {"Discount", Percentage.Type}})
in
    Typed
""",
        guide_md="""# Power BI Build Guide — Project 02 (Retail Margin & Inventory)
Load `SampleSuperstore.xlsx` (or `powerbi/data/tableau_retail_flat.csv`), paste `measures.dax`, and build:
- **Page 1:** PVM Waterfall, Margin % by Discount Band, Sub-Category Profit Bar, Regional Manager Card.
- **Page 2:** ABC–XYZ Matrix (`abc_xyz_skus.csv`) + Safety Stock Cost Frontier (`safety_stock_frontier.csv`).
""",
    )

    # =========================================================================
    # PROJECT 03 — Fintech Credit Risk & Monte Carlo Stress
    # =========================================================================
    p3 = BASE / "03_fintech_credit_risk_portfolio_sim"
    df3 = pd.read_csv(p3 / "data/raw/credit_risk_dataset.csv")
    df3 = df3[df3["person_age"] <= 100].copy()
    df3["loan_int_rate"] = df3["loan_int_rate"].fillna(df3.groupby("loan_grade")["loan_int_rate"].transform("median"))
    p3_clean = p3 / "data/processed/tableau_credit_clean.csv"
    df3.to_csv(p3_clean, index=False)

    ds3 = "federated.credit03"
    save_tableau_and_package(p3, "Fintech_Credit_Risk_Dashboard", p3_clean, dict(
        ds_name=ds3, ds_caption="Consumer Loan Portfolio (32.5K Loans)",
        columns=[
            {"name": "loan_grade", "datatype": "string", "role": "dimension", "type": "nominal"},
            {"name": "loan_intent", "datatype": "string", "role": "dimension", "type": "nominal"},
            {"name": "person_home_ownership", "datatype": "string", "role": "dimension", "type": "nominal"},
            {"name": "cb_person_default_on_file", "datatype": "string", "role": "dimension", "type": "nominal"},
            {"name": "loan_amnt", "datatype": "real", "role": "measure", "type": "quantitative", "format": 'c"$"#,##0'},
            {"name": "loan_int_rate", "datatype": "real", "role": "measure", "type": "quantitative", "format": "0.0"},
            {"name": "loan_percent_income", "datatype": "real", "role": "measure", "type": "quantitative", "format": "p0.0%"},
            {"name": "loan_status", "datatype": "integer", "role": "measure", "type": "quantitative"},
        ],
        calcs=[
            {"id": "Calc_DefRate", "caption": "Default Rate (PD %)", "datatype": "real", "role": "measure", "type": "quantitative", "format": "p0.0%", "formula": "AVG([loan_status])"},
            {"id": "Calc_ExpLoss", "caption": "Est. Expected Loss (LGD=65%)", "datatype": "real", "role": "measure", "type": "quantitative", "format": 'c"$"#,##0', "formula": "SUM(IF [loan_status]=1 THEN [loan_amnt] * 0.65 ELSE 0 END)"},
            {"id": "Calc_DTIBand", "caption": "DTI Band", "datatype": "string", "role": "dimension", "type": "nominal", "formula": 'IF [loan_percent_income] < 0.1 THEN "1. <10%" ELSEIF [loan_percent_income] < 0.2 THEN "2. 10-19%" ELSEIF [loan_percent_income] < 0.3 THEN "3. 20-29%" ELSEIF [loan_percent_income] < 0.4 THEN "4. 30-39%" ELSE "5. 40%+" END'},
        ],
        worksheets=[
            {
                "name": "Default Rate by Grade", "title": "Observed Default Rate (PD %) by Loan Grade (A–G)",
                "calcs": ["Calc_DefRate"], "raw_cols": ["loan_grade"],
                "instances": [
                    {"col": "loan_grade", "deriv": "None", "name": "none:loan_grade:nk", "type": "nominal"},
                    {"col": "Calc_DefRate", "deriv": "User", "name": "usr:Calc_DefRate:qk", "type": "quantitative"},
                ],
                "mark": "Bar", "color": "usr:Calc_DefRate:qk", "label": "usr:Calc_DefRate:qk",
                "rows": f"[{ds3}].[usr:Calc_DefRate:qk]",
                "cols": f"[{ds3}].[none:loan_grade:nk]",
            },
            {
                "name": "DTI Risk Cliff", "title": "Default Rate Jumps 3x Past 30% Loan-to-Income",
                "calcs": ["Calc_DTIBand", "Calc_DefRate"], "raw_cols": [],
                "instances": [
                    {"col": "Calc_DTIBand", "deriv": "None", "name": "none:Calc_DTIBand:nk", "type": "nominal"},
                    {"col": "Calc_DefRate", "deriv": "User", "name": "usr:Calc_DefRate:qk", "type": "quantitative"},
                ],
                "mark": "Bar", "color": "usr:Calc_DefRate:qk", "label": "usr:Calc_DefRate:qk",
                "rows": f"[{ds3}].[usr:Calc_DefRate:qk]",
                "cols": f"[{ds3}].[none:Calc_DTIBand:nk]",
            },
            {
                "name": "Grade Exposure Summary", "title": "Loan Grade Exposure, Avg APR & Expected Loss",
                "calcs": ["Calc_DefRate", "Calc_ExpLoss"], "raw_cols": ["loan_grade", "loan_amnt", "loan_int_rate"],
                "instances": [
                    {"col": "loan_grade", "deriv": "None", "name": "none:loan_grade:nk", "type": "nominal"},
                    {"col": "loan_amnt", "deriv": "Sum", "name": "sum:loan_amnt:qk", "type": "quantitative"},
                    {"col": "loan_int_rate", "deriv": "Avg", "name": "avg:loan_int_rate:qk", "type": "quantitative"},
                    {"col": "Calc_DefRate", "deriv": "User", "name": "usr:Calc_DefRate:qk", "type": "quantitative"},
                    {"col": "Calc_ExpLoss", "deriv": "User", "name": "usr:Calc_ExpLoss:qk", "type": "quantitative"},
                ],
                "measure_names_filter": ["sum:loan_amnt:qk", "avg:loan_int_rate:qk", "usr:Calc_DefRate:qk", "usr:Calc_ExpLoss:qk"],
                "mark": "Automatic", "label": "Multiple Values",
                "rows": f"[{ds3}].[none:loan_grade:nk]",
                "cols": f"[{ds3}].[:Measure Names]",
            },
        ],
        dashboard_name="Credit Risk Committee Dashboard",
        dashboard_title="Fintech Credit Risk & Pricing Gap — Committee Dashboard",
        dashboard_subtitle="32,574 loans ($312.3M) | Baseline Default: 21.8% | Grades D–G default 59–98% | GB Optimal Cutoff (PD <= 0.07) swings profit +$17.5M.",
        dash_sheets=["Default Rate by Grade", "DTI Risk Cliff", "Grade Exposure Summary"],
    ))
    save_powerbi_pack(
        p3,
        [p3_clean, p3 / "data/processed/profit_approval_curve.csv"],
        dax_text="""// Project 03 — Fintech Credit Risk DAX Measures
Total Exposure = SUM(tableau_credit_clean[loan_amnt])
Total Loans = COUNTROWS(tableau_credit_clean)
Default Rate (PD %) = AVERAGE(tableau_credit_clean[loan_status])
Avg APR % = AVERAGE(tableau_credit_clean[loan_int_rate]) / 100
Est Expected Loss (65% LGD) = SUMX(FILTER(tableau_credit_clean, tableau_credit_clean[loan_status] = 1), tableau_credit_clean[loan_amnt] * 0.65)
Est Net Spread % = ([Avg APR %] * (1 - [Default Rate (PD %)])) - (0.65 * [Default Rate (PD %)]) - 0.055
""",
        pq_text="""// Power Query M — Project 03 Credit Risk
let
    Source = Csv.Document(File.Contents("C:\\Users\\Subrat\\Downloads\\Games\\mba-analytics-portfolio\\03_fintech_credit_risk_portfolio_sim\\powerbi\\data\\tableau_credit_clean.csv"), [Delimiter=",", Encoding=65001]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Headers, {{"loan_amnt", Currency.Type}, {"loan_int_rate", type number}, {"loan_percent_income", Percentage.Type}, {"loan_status", Int64.Type}})
in
    Typed
""",
        guide_md="""# Power BI Build Guide — Project 03 (Fintech Credit Risk)
Import `tableau_credit_clean.csv` & `profit_approval_curve.csv`, paste `measures.dax`, add slicers on `loan_grade`, `loan_intent`, and `person_home_ownership`.
""",
    )

    # =========================================================================
    # PROJECT 04 — Marketing Mix Modeling & A/B Test
    # =========================================================================
    p4 = BASE / "04_marketing_mix_attribution_ab_test"
    p4_csv = p4 / "data/processed/sql_03_ab_daily.csv"
    ds4 = "federated.mkt04"
    save_tableau_and_package(p4, "Marketing_AB_MMM_Dashboard", p4_csv, dict(
        ds_name=ds4, ds_caption="A/B Daily Conversion Trend (290K Users)",
        columns=[
            {"name": "visit_date", "datatype": "date", "role": "dimension", "type": "ordinal"},
            {"name": "control_users", "datatype": "integer", "role": "measure", "type": "quantitative"},
            {"name": "treatment_users", "datatype": "integer", "role": "measure", "type": "quantitative"},
            {"name": "control_cvr_pct", "datatype": "real", "role": "measure", "type": "quantitative", "format": "0.00"},
            {"name": "treatment_cvr_pct", "datatype": "real", "role": "measure", "type": "quantitative", "format": "0.00"},
        ],
        calcs=[
            {"id": "Calc_LiftPP", "caption": "Daily Lift (Trt - Ctrl pp)", "datatype": "real", "role": "measure", "type": "quantitative", "format": "+0.00;-0.00", "formula": "AVG([treatment_cvr_pct]) - AVG([control_cvr_pct])"},
            {"id": "Calc_TotalUsers", "caption": "Total Daily Users", "datatype": "integer", "role": "measure", "type": "quantitative", "formula": "SUM([control_users]) + SUM([treatment_users])"},
        ],
        worksheets=[
            {
                "name": "Daily Lift (pp)", "title": "Daily Conversion Lift (Treatment − Control, pp)",
                "calcs": ["Calc_LiftPP"], "raw_cols": ["visit_date"],
                "instances": [
                    {"col": "visit_date", "deriv": "None", "name": "none:visit_date:ok", "type": "ordinal"},
                    {"col": "Calc_LiftPP", "deriv": "User", "name": "usr:Calc_LiftPP:qk", "type": "quantitative"},
                ],
                "mark": "Bar", "color": "usr:Calc_LiftPP:qk", "label": "usr:Calc_LiftPP:qk",
                "rows": f"[{ds4}].[usr:Calc_LiftPP:qk]",
                "cols": f"[{ds4}].[none:visit_date:ok]",
            },
            {
                "name": "Daily Traffic Split", "title": "Daily Users — Control vs. Treatment (SRM Check)",
                "calcs": ["Calc_TotalUsers"], "raw_cols": ["visit_date", "control_users", "treatment_users"],
                "instances": [
                    {"col": "visit_date", "deriv": "None", "name": "none:visit_date:ok", "type": "ordinal"},
                    {"col": "control_users", "deriv": "Sum", "name": "sum:control_users:qk", "type": "quantitative"},
                    {"col": "treatment_users", "deriv": "Sum", "name": "sum:treatment_users:qk", "type": "quantitative"},
                ],
                "measure_names_filter": ["sum:control_users:qk", "sum:treatment_users:qk"],
                "mark": "Bar", "label": "Multiple Values",
                "rows": f"[{ds4}].[:Measure Names]",
                "cols": f"[{ds4}].[none:visit_date:ok]",
            },
        ],
        dashboard_name="AB Experimentation Dashboard",
        dashboard_title="E-Commerce A/B Test Readout — DO NOT SHIP",
        dashboard_subtitle="290,584 clean users | SRM p = 0.947 (Pass) | Overall Lift: -0.158 pp (p = 0.190) | Pair with MMM optimization (+7.6% flat-budget lift).",
        dash_sheets=["Daily Lift (pp)", "Daily Traffic Split"],
    ))
    save_powerbi_pack(
        p4,
        [p4 / "data/processed/sql_03_ab_daily.csv", p4 / "data/processed/mmm_channel_optimization.csv", p4 / "data/processed/ab_power_analysis.csv"],
        dax_text="""// Project 04 — Marketing Mix & A/B Test DAX Measures
Control Avg CVR % = AVERAGE(sql_03_ab_daily[control_cvr_pct])
Treatment Avg CVR % = AVERAGE(sql_03_ab_daily[treatment_cvr_pct])
Observed Lift (pp) = [Treatment Avg CVR %] - [Control Avg CVR %]
Current Total Media Spend ($K) = SUM(mmm_channel_optimization[current_spend_k])
Optimal Total Media Spend ($K) = SUM(mmm_channel_optimization[optimal_spend_k])
Radio Marginal ROI = CALCULATE(AVERAGE(mmm_channel_optimization[marginal_roi_at_curr_x]), mmm_channel_optimization[channel] = "Radio")
""",
        pq_text="""// Power Query M — Project 04 MMM Channel Table
let
    Source = Csv.Document(File.Contents("C:\\Users\\Subrat\\Downloads\\Games\\mba-analytics-portfolio\\04_marketing_mix_attribution_ab_test\\powerbi\\data\\mmm_channel_optimization.csv"), [Delimiter=",", Encoding=65001]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Headers, {{"current_spend_k", type number}, {"optimal_spend_k", type number}, {"marginal_roi_at_curr_x", type number}})
in
    Typed
""",
        guide_md="""# Power BI Build Guide — Project 04 (MMM & A/B Test)
Import all 3 CSVs from `powerbi/data/`, apply `measures.dax`, and display Current vs. Optimal Spend clustered bars alongside the daily A/B lift chart.
""",
    )

    # =========================================================================
    # PROJECT 05 — AI Voice-of-Customer & Cost-to-Serve
    # =========================================================================
    p5 = BASE / "05_ai_voc_cost_to_serve_analytics"
    p5_csv = p5 / "data/processed/roi_prioritized_roadmap.csv"
    ds5 = "federated.voc05"
    save_tableau_and_package(p5, "VoC_Cost_to_Serve_Dashboard", p5_csv, dict(
        ds_name=ds5, ds_caption="VoC Themes & Cost-to-Serve ROI",
        columns=[
            {"name": "issue_theme", "datatype": "string", "role": "dimension", "type": "nominal"},
            {"name": "complaint_volume", "datatype": "integer", "role": "measure", "type": "quantitative"},
            {"name": "est_total_dollars_at_risk", "datatype": "real", "role": "measure", "type": "quantitative", "format": 'c"$"#,##0'},
            {"name": "est_annualized_savings_usd", "datatype": "real", "role": "measure", "type": "quantitative", "format": 'c"$"#,##0'},
            {"name": "est_deflection_pct", "datatype": "real", "role": "measure", "type": "quantitative", "format": "p0%"},
        ],
        calcs=[
            {"id": "Calc_CostPerComplaint", "caption": "Cost per Incident ($)", "datatype": "real", "role": "measure", "type": "quantitative", "format": 'c"$"#,##0', "formula": "SUM([est_total_dollars_at_risk]) / SUM([complaint_volume])"},
        ],
        worksheets=[
            {
                "name": "Dollars at Risk by Theme", "title": "Modeled Dollars at Risk ($) by Root-Cause Theme",
                "calcs": ["Calc_CostPerComplaint"], "raw_cols": ["issue_theme", "est_total_dollars_at_risk"],
                "instances": [
                    {"col": "issue_theme", "deriv": "None", "name": "none:issue_theme:nk", "type": "nominal"},
                    {"col": "est_total_dollars_at_risk", "deriv": "Sum", "name": "sum:est_total_dollars_at_risk:qk", "type": "quantitative"},
                    {"col": "Calc_CostPerComplaint", "deriv": "User", "name": "usr:Calc_CostPerComplaint:qk", "type": "quantitative"},
                ],
                "mark": "Bar", "color": "usr:Calc_CostPerComplaint:qk", "label": "sum:est_total_dollars_at_risk:qk",
                "rows": f"[{ds5}].[none:issue_theme:nk]",
                "cols": f"[{ds5}].[sum:est_total_dollars_at_risk:qk]",
            },
            {
                "name": "Addressable Savings ROI", "title": "CX Automation Roadmap — Addressable Savings ($)",
                "calcs": [], "raw_cols": ["issue_theme", "est_annualized_savings_usd"],
                "instances": [
                    {"col": "issue_theme", "deriv": "None", "name": "none:issue_theme:nk", "type": "nominal"},
                    {"col": "est_annualized_savings_usd", "deriv": "Sum", "name": "sum:est_annualized_savings_usd:qk", "type": "quantitative"},
                ],
                "mark": "Bar", "label": "sum:est_annualized_savings_usd:qk",
                "rows": f"[{ds5}].[none:issue_theme:nk]",
                "cols": f"[{ds5}].[sum:est_annualized_savings_usd:qk]",
            },
        ],
        dashboard_name="VoC Cost-to-Serve Dashboard",
        dashboard_title="AI Voice-of-Customer & Cost-to-Serve — Executive Dashboard",
        dashboard_subtitle="14,640 airline tweets | $933.5K modeled incident risk | $298.6K addressable savings | NLP: 78.5% sentiment / 72.4% theme acc.",
        dash_sheets=["Dollars at Risk by Theme", "Addressable Savings ROI"],
    ))
    save_powerbi_pack(
        p5,
        [p5_csv, p5 / "data/processed/sql_01_airline_benchmark.csv", p5 / "data/processed/sql_03_daily_spikes.csv"],
        dax_text="""// Project 05 — AI VoC & Cost-to-Serve DAX Measures
Total Complaints = SUM(roi_prioritized_roadmap[complaint_volume])
Total Dollars at Risk = SUM(roi_prioritized_roadmap[est_total_dollars_at_risk])
Addressable Savings = SUM(roi_prioritized_roadmap[est_annualized_savings_usd])
Weighted Cost per Complaint = DIVIDE([Total Dollars at Risk], [Total Complaints], 0)
Avg Airline Negative Rate % = AVERAGE(sql_01_airline_benchmark[negative_rate_pct]) / 100
""",
        pq_text="""// Power Query M — Project 05 VoC ROI Roadmap
let
    Source = Csv.Document(File.Contents("C:\\Users\\Subrat\\Downloads\\Games\\mba-analytics-portfolio\\05_ai_voc_cost_to_serve_analytics\\powerbi\\data\\roi_prioritized_roadmap.csv"), [Delimiter=",", Encoding=65001]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Headers, {{"complaint_volume", Int64.Type}, {"est_total_dollars_at_risk", Currency.Type}, {"est_annualized_savings_usd", Currency.Type}})
in
    Typed
""",
        guide_md="""# Power BI Build Guide — Project 05 (AI VoC & Cost-to-Serve)
Import the 3 CSVs from `powerbi/data/`, paste `measures.dax`, and plot `issue_theme` ranked by `Total Dollars at Risk` alongside daily carrier spikes (`sql_03_daily_spikes.csv`).
""",
    )

    print("SUCCESS: Built Tableau .twb/.twbx + Power BI DAX/M/CSV packs for all 5 projects!")


if __name__ == "__main__":
    build_all()
