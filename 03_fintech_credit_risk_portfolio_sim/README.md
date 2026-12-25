# Project 03 — Fintech Credit Risk, Pricing & Portfolio Risk Simulator

> **MBA-Level Multi-Skill Capstone** combining **Credit SQL Analytics · PD Modeling & Calibration (AUC 0.931) · Profit-Maximizing Approval Cutoff · 10,000-Trial Monte Carlo Macro Stress Testing · Formula-Driven Credit Committee Workbook**

## Executive Summary
- **Problem:** Across **32,574 loans** (**\$312.32M** exposure), the portfolio defaults at **21.82%** (**24.68%** dollar-weighted), creating **−\$14.49M** net loss under an "approve all" baseline at 65% LGD and 5.5% funding/servicing.
- **Key Drivers:** **Grades D–G** default at **59%–98%** despite APRs of only 15%–20%, and **DTI ≥ 30%** jumps default rates from **20.9% → 61.8%+**.
- **Recommendation:** Deploy **Gradient Boosting** (**Test AUC = 0.9306, Gini = 0.861, KS = 0.719**) at **PD ≤ 0.07** (**49.5% approval rate**) to swing profit from **−\$14.49M → +\$3.01M (+\$17.49M lift)**, backed by a Monte Carlo stress capital buffer (**95% VaR = −\$11.73M** under a severe 2.25× PD shock).

## Key Visuals
![Loan Grade Risk-Return Pricing Gap](visuals/01_grade_risk_return.png)
![DTI Bands and High-Risk Segments](visuals/02_dti_and_intent_risk.png)
![ROC and Calibration Curve](visuals/03_roc_and_calibration.png)
![Profit-Maximizing Approval Cutoff](visuals/04_profit_approval_cutoff.png)
![10,000-Trial Monte Carlo Macro Stress Test](visuals/05_monte_carlo_stress_test.png)

## Deliverables
- [`models/credit_risk_committee_model.xlsx`](models/credit_risk_committee_model.xlsx) — 4-tab dynamic workbook (`Executive_Summary`, `Grade_Spread_Model`, `Monte_Carlo_Stress`, `Model_Benchmark`)
- [`sql/credit_risk.sql`](sql/credit_risk.sql) — 5 SQLite credit analytics queries
- [`src/run_project_03.py`](src/run_project_03.py) — Reproducible ML + optimization + Monte Carlo pipeline
- [`docs/credit_committee_memo.md`](docs/credit_committee_memo.md) — Credit Committee decision memo

## Resume Bullet
> *Built an institutional credit-risk engine (**SQL, Python, Excel, Monte Carlo**) across **32,574 loans (\$312.3M exposure)** with calibrated PD modeling (**0.931 AUC, 0.719 KS**) and 10,000-trial downturn stress tests; identified severe Grade D–G mispricing and recommended a PD ≤ 0.07 cutoff lifting net profit by **+\$17.5M** vs. approve-all baseline.*

## Reproduce
```bash
python src/run_project_03.py
```
