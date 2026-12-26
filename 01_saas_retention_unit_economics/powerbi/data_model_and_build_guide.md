# Power BI Build Guide — Project 01 (SaaS Retention)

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
