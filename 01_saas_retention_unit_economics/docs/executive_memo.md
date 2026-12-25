# Executive Decision Memo — SaaS Retention & Unit Economics

**TO:** Chief Executive Officer, CFO, VP of Customer Success  
**FROM:** Business & Data Analytics  
**DATE:** December 2026  
**SUBJECT:** Profit-Optimal Retention Strategy to Protect \$3.80M Active ARR  
**RECOMMENDATION:** **Approve** a targeted ML-driven retention program (probability cutoff **0.42**, targeting **616 active accounts**) alongside an **Electronic Check → Auto-Pay migration** and **M1–M6 onboarding sprint**. Expected net annual gross profit lift: **+\$134.7K/yr** (**92.4% ROI**), vs. **−\$181.6K/yr** loss from blanket discounting.

---

## 1. Situation & Problem Statement
Analysis of **7,043 customer accounts** (IBM Telco Customer Churn benchmark) reveals a classic "leaky bucket" growth constraint:
- **Logo churn is 26.54%**, while **revenue churn is 30.50%** (**\$139,131** historical monthly churned MRR). Higher-ARPU accounts churn disproportionately faster.
- In our reconstructed FY2025 steady-state MRR ledger, **+\$78.9K** in New MRR barely offset **−\$81.8K** in Churned MRR, leaving Ending MRR **−\$2.8K lower** (`$319.8K → $317.0K`) with average monthly NRR at **97.85%**.

## 2. Root-Cause Findings (SQL + ML Diagnostics)
1. **Contract structure drives 86.86% of churned MRR:** Month-to-month accounts account for nearly 9 in 10 lost dollars.
2. **One payment-contract pocket dominates:** *Month-to-month + Electronic check* accounts (`n = 1,850`, avg ARPU **\$74.99**) churn at **53.73%**, driving **\$77,316** (**55.57%**) of total churned MRR—single-handedly exceeding all other segments combined.
3. **Onboarding danger zone (Months 1–6):** Customers in M1–M6 churn at **53.33%** (**\$49,896** monthly churned MRR / **\$598.8K** annualized ARR lost), falling to **9.51%** past Month 49.
4. **Top model-validated drivers (Gradient Boosting, Test ROC-AUC = 0.8471, PR-AUC = 0.6557, KS = 0.555):** Permutation AUC drop ranks `Contract` (0.082), `tenure` (0.049), `InternetService` (0.010), `TotalCharges` (0.010), and `MonthlyCharges` (0.008) highest.

## 3. Decision Trade-Off: Why Naive Discounting Destroys Value
Using explicit economics (**75% GM**, **20% discount × 6 months**, **\$25 CS outreach/account**, **35% save rate on true churners**, **12-month retained horizon**):

| Policy | Prob. Cutoff | % Base Targeted | Annualized Net GP Gain | ROI | Verdict |
|---|---:|---:|---:|---:|---|
| Do Nothing (Status Quo) | 1.00 | 0.0% | \$0 | — | Baseline |
| Blanket Offer (Everyone) | 0.00 | 100.0% | **−\$181,647** | Negative | **Destroys Margin** |
| Naive 0.50 ML Cutoff | 0.50 | 20.0% | +\$121,600 | — | Leaves \$13.1K on table |
| **Profit-Optimal ML Policy** | **0.42** | **25.8%** | **+\$134,675** | **92.4%** | **Recommended** |

- Deploying the **0.42 cutoff** on the **5,174 active accounts** flags **616 high-risk accounts** representing **\$246,775** in expected 12-month gross profit at risk.

## 4. Recommended 90-Day Action Plan
| Phase | Owner | Initiative | Target KPI |
|---|---|---|---|
| Days 1–30 | CS & RevOps | Launch targeted 20%/6-mo offer **only** to top-decile risk active accounts (616 scored IDs exported) as a **90/10 holdout A/B test** | Measure true save rate vs. 35% assumption |
| Days 15–60 | Payments / Growth | Offer \$10 one-time bill credit to migrate *Month-to-month + Electronic check* users to auto-pay & 1-year contract | Reduce segment churn from 53.7% toward <38% |
| Days 30–90 | Product / Onboarding | High-touch M1–M6 onboarding + bundle security/tech-support add-ons to build switching costs | Cut M1–M6 hazard from 53.3% by ≥6 pp |

## 5. Key Assumptions, Risks & Next Steps
- **Reconstructed ledger transparency:** Because IBM Telco is a cross-sectional snapshot, monthly MRR waterfall movements are deterministically reconstructed from each account's real `tenure`, `MonthlyCharges`, `TotalCharges`, and `Churn` status. Before live deployment, rerun `sql/saas_analytics.sql` on real ERP/Stripe event tables.
- **Causal uplift caveat:** Propensity models predict *risk of churn*, not *persuadability*. A 10% holdout control group is mandatory during Days 1–30 to validate true incremental save rate before scaling spend.
- **Cannibalization risk:** Never show discounts inside self-serve cancellation flows to low-risk annual accounts; enforce CRM eligibility rules from the scored output file.
