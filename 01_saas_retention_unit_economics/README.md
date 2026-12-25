# Project 01 — SaaS / Subscription Revenue Retention, Churn & Unit Economics Engine

> **MBA-Level Multi-Skill Capstone** combining **SQL (CTEs & Window Functions) · Python ML (Profit-Weighted Optimization) · Dynamic 5-Tab Excel Financial Modeling · Executive BI · C-Suite Memo**

## Executive Summary
- **Problem:** Among **7,043 customer accounts**, logo churn is **26.54%** while revenue churn is **30.50%** (**\$139,131** churned MRR), proving higher-ARPU customers churn disproportionately faster.
- **Root Cause:** **86.86%** of churned MRR comes from **Month-to-month** contracts. *Month-to-month + Electronic check* alone drives **55.57%** (**\$77,316/mo**) of all MRR losses, and early-life **M1–M6** accounts churn at **53.33%**.
- **Recommendation:** Deploy a **Gradient Boosting** model (**Test ROC-AUC = 0.8471**) at the **profit-optimal 0.42 probability cutoff** rather than blanket discounting or a naive 0.50 threshold:
  - **Blanket Offer (Everyone):** **−\$181,647/yr** (destroys margin via cannibalization)
  - **Naive 0.50 Cutoff:** **+\$121,600/yr**
  - **Profit-Optimal 0.42 Cutoff:** **+\$134,675/yr net GP lift (92.4% ROI)** — flagging **616 active accounts** (**\$246.8K** expected 12-mo GP at risk)

---

## Business Metric Tree
```
Active ARR ($3.80M | 5,174 active accounts | $61.27 avg ARPU)
 ├── New MRR (FY25 Ledger: +$78.9K)
 ├── Expansion MRR (Add-ons & tier drift: +$1.0K)
 ├── Contraction MRR (-$1.0K)
 └── Churned MRR (-$81.8K)  ← 86.9% Month-to-month | 55.6% MTM + Electronic check
```

## Key Visuals

### 1. MRR Bridge & Revenue Leakage Diagnostics
![FY2025 MRR Bridge](visuals/01_mrr_waterfall.png)
![Segment MRR Loss & Tenure Hazard](visuals/03_churn_drivers_segment.png)

### 2. Cohort Retention Matrix
![Quarterly Cohort Retention Heatmap](visuals/02_cohort_retention_heatmap.png)

### 3. Machine Learning & Profit-Weighted Retention Policy
![ROC Curves and Permutation Importance](visuals/04_ml_roc_and_importance.png)
![Profit-Weighted Threshold Optimization Curve](visuals/05_profit_threshold_curve.png)

---

## Model Comparison (Stratified 25% Holdout, n = 1,761)
| Model | 5-Fold CV AUC | Test ROC-AUC | Test PR-AUC | KS Stat | Brier Score |
|---|---:|---:|---:|---:|---:|
| **Gradient Boosting** | 0.8451 | **0.8471** | **0.6557** | **0.5548** | **0.1351** |
| Logistic Regression | 0.8444 | 0.8465 | 0.6377 | 0.5381 | 0.1363 |
| Random Forest | 0.8458 | 0.8452 | 0.6511 | 0.5527 | 0.1361 |

---

## Deliverables & File Structure
| Asset | Description |
|---|---|
| [`dashboard.html`](dashboard.html) | Interactive executive dashboard (MRR bridge, segment table, profit cutoff simulator) |
| [`models/saas_unit_economics_model.xlsx`](models/saas_unit_economics_model.xlsx) | 5-tab **formula-driven** Excel model (`Executive_Summary`, `Assumptions_Scenarios`, `3Yr_Unit_Economics`, `Sensitivity_Analysis`, `Segment_Data`) |
| [`sql/saas_analytics.sql`](sql/saas_analytics.sql) | 7 tested SQLite queries (`LAG`, `RANK`, `NTILE`, `SUM OVER`, MRR waterfall, cohort matrix) |
| [`src/run_project_01.py`](src/run_project_01.py) | Fully reproducible end-to-end Python pipeline |
| [`docs/executive_memo.md`](docs/executive_memo.md) | 1-page C-suite decision memo & 90-day rollout plan |
| [`data/processed/scored_active_accounts.csv`](data/processed/scored_active_accounts.csv) | Actionable list of 5,174 active accounts ranked by expected 12-month GP at risk |

## Assumptions & Data Transparency
- **Primary Source:** Real [IBM Telco Customer Churn](https://github.com/IBM/telco-customer-churn-on-icp4d) dataset (**7,043** accounts; **11** blank `TotalCharges` rows for `tenure = 0` audited and filled as `0.0`).
- **Modeled Assumptions:** Monthly ledger movements are deterministically reconstructed from each customer's actual `tenure`, `MonthlyCharges`, `TotalCharges`, and `Churn` status. Financial policy assumptions (75% GM, 20% × 6-mo discount, \$25 outreach, 35% save rate, 12-mo retention horizon) are centralized and editable in the Excel `Assumptions_Scenarios` tab.

## Resume Bullet
> *Built an end-to-end SaaS retention & unit economics engine (**SQL, Python, Excel, BI**) on 7,043 accounts featuring an MRR waterfall, cohort retention matrix, Gradient Boosting churn model (**0.847 ROC-AUC**), and 3-year formula-driven scenario workbook; replaced naive discounting (**−\$182K/yr**) with a profit-optimal 0.42 cutoff projecting **+\$135K/yr net GP lift (92% ROI)** across 616 flagged active accounts.*

## How to Reproduce
```bash
python src/run_project_01.py
```
