# Project 04 — Marketing Mix Modeling (MMM), Budget Optimization & A/B Testing Suite

> **MBA-Level Multi-Skill Capstone** combining **SQL Data Auditing · Rigorous A/B Testing (SRM, Power/MDE, 95% CI) · Adstock + Hill-Saturation MMM · Constrained SLSQP Budget Optimization · CMO Decision Memo**

## Executive Summary
- **A/B Test Verdict (`n = 290,584` clean users):** Removed **3,893** mismatched rows; **SRM passed ($p = 0.947$)**. Treatment (**11.881%**) did **not** beat Control (**12.039%**) — lift **−0.158 pp** (95% CI `[−0.394, +0.078]`, $p = 0.190$). **Decision: DO NOT SHIP.**
- **MMM Budget Reallocation (`MMM R² = 0.887`, VIF ≤ 1.15):** **Radio** delivers **1.49×** marginal ROI while **Newspaper** delivers **0.00×**. Reallocating **−35% Newspaper → +35% Radio** inside ±35% guardrails lifts projected sales **+7.61%** at **zero incremental media budget**.

## Key Visuals
![A/B Test Readout and 95% Confidence Interval](visuals/01_ab_test_readout.png)
![Daily Conversion Stability and Power Curve](visuals/02_ab_daily_and_power.png)
![MMM Diminishing Returns Curves](visuals/03_mmm_saturation_curves.png)
![Constrained Budget Reallocation and Marginal ROI](visuals/04_mmm_budget_reallocation.png)

## Deliverables
- [`models/mmm_ab_decision_model.xlsx`](models/mmm_ab_decision_model.xlsx) — Executive Summary, MMM Optimization, and Power/MDE tables
- [`sql/marketing_ab.sql`](sql/marketing_ab.sql) — 4 tested SQLite audit & summary queries
- [`src/run_project_04.py`](src/run_project_04.py) — Full statistical & optimization pipeline
- [`docs/executive_memo.md`](docs/executive_memo.md) — CMO & Product decision memo

## Resume Bullet
> *Executed a rigorous e-commerce A/B test readout (**290K+ clean users**, SRM $p=0.947$, power/MDE analysis) preventing rollout of a non-performing redesign (**−0.16 pp, $p=0.19$**); built an Adstock + Hill-saturation MMM (**$R^2=0.887$**) with SLSQP budget optimization reallocating Newspaper (**0.0× mROI**) to Radio (**1.49× mROI**) for **+7.6% projected sales lift** at flat spend.*

## Reproduce
```bash
python src/run_project_04.py
```
