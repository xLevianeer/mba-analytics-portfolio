# MBA Business & Data Analytics Portfolio — 5 Cross-Functional Capstone Projects

A reproducible, executive-grade portfolio showcasing **5 end-to-end MBA-level Business & Data Analyst projects** across **SaaS, Retail/Supply Chain, Fintech/Risk, Marketing/Experimentation, and AI/CX Operations**.

Unlike toy Kaggle notebooks, every project is built around a **concrete business decision, quantified financial trade-off, live formula-driven Excel workbook, tested SQL layer, and C-suite memo or BRD**.

🌐 **Interactive Portfolio Hub:** Open [`index.html`](index.html) (or enable GitHub Pages on `main`!).

---

## Project Portfolio Matrix

| # | Project & Domain | Core Skills Demonstrated | Key Verified Result | Deliverables |
|---|---|---|---|---|
| **01** | [**SaaS Retention, Churn & Unit Economics**](01_saas_retention_unit_economics/) | SQLite CTE/Window SQL · Gradient Boosting · Profit Thresholding · 5-Tab Excel · Memo | **0.847 AUC** · Cutoff **0.42** yields **+\$134.7K/yr** (92% ROI) vs. **−\$181.6K/yr** blanket discounting | [README](01_saas_retention_unit_economics/README.md) · [Dashboard](01_saas_retention_unit_economics/dashboard.html) · [Excel](01_saas_retention_unit_economics/models/saas_unit_economics_model.xlsx) |
| **02** | [**Retail Margin Bridge, Pricing & Inventory**](02_retail_margin_inventory_optimization/) | 5-Table Star-Schema SQL · Exact PVM Bridge · ABC–XYZ · Forecasting · EOQ/Safety Stock | Exact FY14→FY15 PVM (`$0` diff) · 20% cap = **+\$93.9K profit** · **12.3% WAPE** Ridge forecast | [README](02_retail_margin_inventory_optimization/README.md) · [Dashboard](02_retail_margin_inventory_optimization/dashboard.html) · [Excel](02_retail_margin_inventory_optimization/models/retail_margin_inventory_model.xlsx) |
| **03** | [**Fintech Credit Risk & Monte Carlo Stress**](03_fintech_credit_risk_portfolio_sim/) | Credit SQL · Calibrated PD ML · Profit Approval Cutoff · 10K Monte Carlo VaR · Memo | **0.931 AUC / 0.719 KS** · PD ≤ 0.07 swings profit **−\$14.5M → +\$3.0M (+\$17.5M)** | [README](03_fintech_credit_risk_portfolio_sim/README.md) · [Dashboard](03_fintech_credit_risk_portfolio_sim/dashboard.html) · [Excel](03_fintech_credit_risk_portfolio_sim/models/credit_risk_committee_model.xlsx) |
| **04** | [**Marketing Mix (MMM) & A/B Test Suite**](04_marketing_mix_attribution_ab_test/) | Experiment Audit · SRM & Power/MDE · Adstock + Hill MMM · SLSQP Optimization | **290.6K clean A/B users** (kill decision: −0.16 pp, *p*=0.19) · MMM **+7.6% sales lift** at flat spend | [README](04_marketing_mix_attribution_ab_test/README.md) · [Dashboard](04_marketing_mix_attribution_ab_test/dashboard.html) · [Excel](04_marketing_mix_attribution_ab_test/models/mmm_ab_decision_model.xlsx) |
| **05** | [**AI Voice-of-Customer & Cost-to-Serve**](05_ai_voc_cost_to_serve_analytics/) | NLP Classifiers (Gold Eval) · Cost-to-Serve SQL · Anomaly Brief · Mermaid BRD | **78.5% sent. / 72.4% theme acc** · **\$933.5K risk** · **\$298.6K** savings · 3 spikes caught | [README](05_ai_voc_cost_to_serve_analytics/README.md) · [Dashboard](05_ai_voc_cost_to_serve_analytics/dashboard.html) · [BRD](05_ai_voc_cost_to_serve_analytics/docs/process_map_and_brd.md) |

---

## Core Tech Stack & Competencies
- **SQL & Data Modeling:** SQLite, Star Schemas, CTEs, Window Functions (`LAG`, `RANK`, `NTILE`, `SUM OVER`), Data Quality Audits
- **Python & Analytics:** `pandas`, `numpy`, `scipy` (SLSQP optimization, power analysis, Monte Carlo, chi-square/z-tests), `scikit-learn` (CV pipelines, calibration, permutation importance, TF-IDF NLP)
- **Financial & Operational Modeling:** Live formula-driven Excel workbooks (`openpyxl`), 3-year SaaS unit economics, Base/Bull/Bear scenarios, 2-way sensitivity tables, EOQ & safety stock
- **BI & Visualization (Tableau + Power BI):** Real packaged **Tableau `.twbx` / `.twb` workbooks** (compatible with Tableau Public 2026.3, complete with calculated fields/LODs, worksheets & executive dashboards) + **Power BI developer packs** (`measures.dax`, `power_query.m`, star-schema build guides & clean CSVs) + offline interactive HTML dashboards
- **Executive Communication:** McKinsey/Amazon-style decision memos, Credit Committee briefs, As-Is/To-Be Mermaid process maps, BRDs, publication-grade Matplotlib/Seaborn visuals

## Data Transparency & Reproducibility
All 5 projects run on **real public benchmark datasets** (`IBM Telco Customer Churn`, `SampleSuperstore 5-Table`, `Credit Risk Dataset`, `Udacity E-Commerce A/B Test`, `Advertising Spend`, `Twitter US Airline Sentiment`). Every financial assumption (GM%, LGD, cost of funds, carrying cost, unit complaint cost) is explicitly labeled and editable inside each project's Excel workbook.

Run any project independently:
```bash
python 01_saas_retention_unit_economics/src/run_project_01.py
python 02_retail_margin_inventory_optimization/src/run_project_02.py
python 03_fintech_credit_risk_portfolio_sim/src/run_project_03.py
python 04_marketing_mix_attribution_ab_test/src/run_project_04.py
python 05_ai_voc_cost_to_serve_analytics/src/run_project_05.py
```

---

## Ready-to-Use Resume Bullets
- **SaaS:** *Built an end-to-end SaaS retention & unit economics engine (**SQL, Python, Excel, BI**) on 7,043 accounts featuring an MRR waterfall, cohort matrix, Gradient Boosting churn model (**0.847 ROC-AUC**), and 3-year scenario model; replaced blanket discounting (**−\$182K/yr**) with a profit-optimal 0.42 cutoff projecting **+\$135K/yr net GP lift (92% ROI)**.*
- **Retail:** *Engineered a 5-table retail analytics suite (**SQL, Python, Excel**) across \$1.10M sales and 1,729 SKUs with an exact FY14–FY15 PVM margin bridge, ABC–XYZ matrix, and EOQ/safety stock frontier; modeled a 20% discount cap yielding **+\$93.9K profit (+811 bps margin)** alongside a **12.3% WAPE** Ridge demand forecast.*
- **Fintech:** *Developed an institutional credit-risk engine (**SQL, Python, Excel, Monte Carlo**) across **32,574 loans (\$312.3M exposure)** with calibrated PD modeling (**0.931 AUC, 0.719 KS**) and 10,000-trial downturn stress tests; recommended a PD ≤ 0.07 cutoff lifting net profit by **+\$17.5M** vs. approve-all baseline.*
- **Marketing:** *Executed a rigorous e-commerce A/B test (**290.6K clean users**, SRM *p*=0.947) halting rollout of a non-performing redesign (−0.16 pp, *p*=0.19); built an Adstock + Hill-saturation MMM (*R²*=0.887) reallocating Newspaper (0.0× mROI) to Radio (1.49× mROI) for **+7.6% sales lift** at flat spend.*
- **AI / CX:** *Built an AI-augmented Voice-of-Customer pipeline (**Python NLP, SQL, Excel, BRD**) on **14,640 airline complaints** (78.5% sentiment / 72.4% theme accuracy vs. gold labels), ranking issues by cost-to-serve (**\$933.5K risk**), automating z-score anomaly briefs, and scoping To-Be workflows targeting **\$298.6K** in deflection savings.*
