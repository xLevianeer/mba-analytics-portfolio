# Project 05 — AI-Powered Voice-of-Customer (VoC) & Cost-to-Serve Analytics

> **MBA-Level Multi-Skill Capstone** combining **NLP Sentiment & Root-Cause Classification (Human Gold Evaluated) · SQL Cost-to-Serve Prioritization · Zero-Hallucination Automated Anomaly Brief · As-Is/To-Be Process Map & BRD · Formula-Driven ROI Workbook**

## Executive Summary
- **Scale:** Analyzed **14,640 real US Airline customer tweets** (9,178 negative) across 6 carriers using handle-stripped TF-IDF + Logistic NLP classifiers so models learn genuine complaint language rather than carrier-name shortcuts.
- **Honest Gold-Standard Validation:** Sentiment Classifier achieved **78.48% accuracy (0.738 macro-F1)**; 6-class Operational Root-Cause Classifier achieved **72.43% accuracy (0.728 weighted-F1)** against human-labeled ground truth.
- **Core MBA Insight:** Ranking by raw volume hides true cost. Joining themes to handling, voucher, and churn benchmarks exposes **\$933.5K** in modeled incident exposure and prioritizes **\$298.6K** in addressable CX automation savings—plus **3 statistically flagged daily anomaly spikes** ($z \ge 1.8\sigma$).

## Key Visuals
![Naive Volume vs MBA Dollars at Risk](visuals/01_volume_vs_dollars_at_risk.png)
![Airline Negative Sentiment Benchmark](visuals/02_airline_sentiment_benchmark.png)
![NLP Confusion Matrix vs Human Gold Labels](visuals/03_nlp_confusion_matrix.png)
![CX Automation ROI Roadmap](visuals/04_cx_roi_roadmap.png)

## Deliverables
- [`docs/automated_exec_brief.md`](docs/automated_exec_brief.md) — Deterministic, zero-hallucination weekly anomaly brief
- [`docs/process_map_and_brd.md`](docs/process_map_and_brd.md) — As-Is vs. To-Be Mermaid process map, functional requirements & RACI
- [`models/voc_cost_to_serve_model.xlsx`](models/voc_cost_to_serve_model.xlsx) — Formula-driven ROI Roadmap & Airline Benchmark workbook
- [`sql/voc_analytics.sql`](sql/voc_analytics.sql) — 3 tested SQLite ranking & spike-detection queries
- [`src/run_project_05.py`](src/run_project_05.py) — End-to-end NLP + SQL + Brief pipeline

## Resume Bullet
> *Built an AI-augmented Voice-of-Customer pipeline (**Python NLP, SQL, Excel, BRD**) on **14,640 real airline complaints**, validating sentiment (**78.5% acc**) and root-cause (**72.4% acc**) models against human gold labels; linked themes to unit cost-to-serve data (**\$933.5K exposure**), automated z-score anomaly briefs, and authored a To-Be process BRD targeting **\$298.6K** in deflection savings.*

## Reproduce
```bash
python src/run_project_05.py
```
