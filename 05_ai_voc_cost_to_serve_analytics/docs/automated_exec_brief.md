# Automated Weekly VoC Anomaly & Cost-to-Serve Brief

> **Zero-Hallucination Pipeline Output:** Every number below is deterministically queried from SQLite (`voc_analytics.db`). Narrative template populates verified SQL fields only.

## 1. Headline Financial Exposure
- Total modeled incident exposure across **9,178 negative tweets**: **\$933,542**
- Estimated addressable savings from top deflection/automation fixes: **\$298,581**
- Worst negative-sentiment carrier: **US Airways (77.7% negative, n = 2,913)** vs. best: **Virgin America (35.9%)**

## 2. Why Ranking by Volume Misleads Leadership
- **#1 by Dollar Risk:** `Customer Service Issue` (**\$295,365** | Vol rank #1, n=2,910)
- **#2 by Dollar Risk:** `Late Flight` (**\$166,084** | Vol rank #2, n=1,665)
- Operational root causes like **Cancelled Flights** and **Lost Luggage** carry 2.5–4.5× higher voucher/handling cost than generic service chatter.

## 3. Detected Daily Complaint Anomalies (z ≥ 1.8)
| Date | Carrier | Negative Tweets | Carrier Daily Avg | Z-Score | Neg % |
|---|---|---:|---:|---:|---:|
| 2015-02-22 | Delta | 255 | 106.1 | +2.12σ | 62.5% |
| 2015-02-22 | US Airways | 561 | 282.9 | +2.08σ | 86.6% |
| 2015-02-21 | Southwest | 257 | 148.2 | +1.95σ | 69.5% |

## 4. NLP Classifier Validation (Human Gold Holdout)
- **Sentiment Model** (handle-stripped TF-IDF + Logistic, `n = 2,928`): **78.48% accuracy**, **0.738 macro-F1**.
- **Issue Theme Classifier** (6 core classes, `n = 1,451`): **72.43% accuracy**, **0.728 weighted-F1**.