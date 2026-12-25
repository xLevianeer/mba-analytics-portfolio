# Credit Committee Decision Memo — Consumer Lending Risk & Stress Test

**TO:** Chief Risk Officer, Credit Committee, CFO  
**FROM:** Risk & Business Analytics  
**DATE:** December 2026  
**SUBJECT:** Risk-Adjusted Approval Policy & Capital Adequacy Across \$312.3M Loan Portfolio  
**RECOMMENDATION:** **Approve** tightening underwriting to a **Gradient Boosting PD cutoff of 0.07** (approving **49.5%** of volume) and immediately **repricing or halting Grades D–G** (59%–98% default rates). Swing in net portfolio profit: **−\$14.49M → +\$3.01M (+\$17.49M improvement)**.

## 1. Portfolio Snapshot & Pricing Gap
Across **32,574 clean loans** (**\$312.32M** exposure, **21.82%** default rate, **24.68%** dollar-weighted default rate):
- **DTI Cliff:** Default rates jump **3×** past 30% Loan-to-Income — `<10%` (**11.5%**), `20–29%` (**20.9%**), `30–39%` (**61.8%**), `40%+` (**73.6%**).
- **Severe Under-Pricing in Grades D–G:** Grade D defaults at **59.0%** for just **15.4% APR** (**−37.6%** est. net spread); Grade G defaults at **98.4%** for **20.2% APR**.
- **Prior Default Flag:** Borrowers with prior defaults on file default at **37.8%** vs. **18.4%** without.

## 2. Model Performance & Policy Optimization (25% Holdout)
| Model | CV AUC | Test AUC | Gini | KS | PR-AUC | Brier |
|---|---:|---:|---:|---:|---:|---:|
| **Gradient Boosting** | 0.9411 | **0.9306** | **0.8613** | **0.7191** | **0.8799** | **0.0594** |
| Random Forest | 0.9277 | 0.9154 | 0.8309 | 0.6990 | 0.8619 | 0.0655 |
| Logistic Regression (Scorecard) | 0.8726 | 0.8584 | 0.7169 | 0.5872 | 0.7114 | 0.1053 |

*Unit Economics:* LGD = **65%**, Cost of Funds + Servicing = **5.5%**.
- **Approve All:** **−\$14.49M** expected net profit.
- **Optimal Cutoff (PD ≤ 0.07):** **+\$3.01M** net profit (**49.5%** approval rate, **+\$17.49M swing**).

## 3. 10,000-Trial Monte Carlo Macro Stress Test (Recommended Portfolio)
Even after tightening to PD ≤ 0.07, **correlated wrong-way LGD shocks** expose tail capital risk:
- **Severe Recession (2.25× PD):** Mean **−\$4.16M**, **95% VaR = −\$11.73M**, **P1 Tail = −\$15.94M**, Probability of Loss = **88.2%**.
- **Action:** Maintain **≥\$11.7M–\$15.9M economic capital buffer** *or* raise Grade A–C APRs by +250–350 bps to insulate spreads through a downturn.
