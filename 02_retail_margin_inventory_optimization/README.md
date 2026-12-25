# Project 02 — Retail Margin Bridge, Pricing & Inventory Optimization

> **MBA-Level Multi-Skill Capstone** combining **Star-Schema SQL · Exact PVM Margin Bridge · ABC–XYZ Segmentation · Demand Forecasting (WAPE/Bias) · EOQ & Safety Stock Optimization · 5-Tab Live Excel Model**

## Executive Summary
- **Problem:** Across **5,009 order lines** (**\$1.10M** sales, **\$132.6K** profit, **12.06%** margin), FY2015 sales grew +14.6% while gross margin compressed **−89 bps** (`13.39% → 12.50%`).
- **Root Cause:** Discounts above **20%** fall off a profitability cliff: **92%** of `21–30%` lines and **100%** of `>40%` lines lose money (**−85.0% margin**, **−\$51.5K**). *Tables* (**−\$9.4K**), *Bookcases* (**−\$2.0K**), and *Supplies* (**−\$0.8K**) drive the losses.
- **Recommendation:** Cap discounts at **≤20%** (affecting only **14.0%** of lines) to unlock **+\$93.9K** projected profit (even with conservative `-1.2` demand elasticity) and adopt **Ridge ML forecasting (12.3% WAPE)** with **EOQ = 228 units** and **99.0%** risk-optimal service level.

## Key Visuals
![FY2014 to FY2015 Gross Profit Bridge](visuals/01_pvm_margin_bridge.png)
![Discount Margin Erosion and Cap Simulation](visuals/02_discount_margin_erosion.png)
![Sub-Category Profitability and Discount Exposure](visuals/03_subcategory_profit_returns.png)
![ABC-XYZ SKU Segmentation Matrix](visuals/04_abc_xyz_matrix.png)
![Demand Forecasting and Safety Stock Efficient Frontier](visuals/05_forecast_and_safety_stock.png)

## Forecasting Benchmark (FY2015 Holdout, 12 Months)
| Model | WAPE % | Bias % | MAE (Units) | Implied Error Cost |
|---|---:|---:|---:|---:|
| **Ridge Regression (Lags + Fourier)** | **12.30%** | −6.24% | **66.0** | **\$2,389** |
| Seasonal ETS (Trend × Season) | 14.21% | +14.20% | 76.2 | \$8,599 |
| Seasonal Naive | 22.48% | +22.48% | 120.7 | \$13,614 |

## Deliverables
| Asset | Description |
|---|---|
| [`dashboard.html`](dashboard.html) | Interactive executive dashboard (discount-cap simulator, PVM bridge, forecast chart) |
| [`models/retail_margin_inventory_model.xlsx`](models/retail_margin_inventory_model.xlsx) | 5-tab formula-driven Excel workbook (`Executive_Summary`, `Discount_Policy_Sim`, `EOQ_Safety_Stock`, `PVM_Bridge`, `SubCategory_Data`) |
| [`sql/retail_analytics.sql`](sql/retail_analytics.sql) | 7 tested star-schema SQL queries across `Orders`, `Product`, `Customer`, `People`, `Returns` |
| [`src/run_project_02.py`](src/run_project_02.py) | End-to-end reproducible Python pipeline |
| [`docs/executive_memo.md`](docs/executive_memo.md) | 1-page COO/CFO executive memo |

## Resume Bullet
> *Built a normalized 5-table retail analytics engine (**SQL, Python, Excel, BI**) across \$1.10M in sales and 1,729 SKUs featuring an exact FY14–FY15 Price-Volume-Mix bridge, ABC–XYZ segmentation, and EOQ/safety stock frontier; identified −\$51.5K in >40% discount leakage and modeled a 20% cap projecting **+\$93.9K profit (+811 bps margin)** alongside a **12.3% WAPE** Ridge demand forecast.*

## Reproduce
```bash
python src/run_project_02.py
```
