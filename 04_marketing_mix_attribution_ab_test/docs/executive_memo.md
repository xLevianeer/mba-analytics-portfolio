# Executive Decision Memo — Marketing Mix Optimization & A/B Test Readout

**TO:** Chief Marketing Officer, VP of Growth, Head of Product  
**FROM:** Marketing & Product Analytics  
**DATE:** December 2026  
**SUBJECT:** Kill Decision on Landing Page Redesign & Flat-Budget Media Reallocation (+7.61% Lift)

## 1. A/B Experiment Readout (`n = 290,584` Clean Users)
- **Data Integrity Audit:** Removed **3,893** mismatched `group ≠ landing_page` rows and **1** duplicate user from 294,478 raw logs. **SRM Check Passed** ($\chi^2 = 0.0045$, **$p = 0.947$** — valid 50/50 randomization).
- **Results:** Control (`old_page`) **12.039%** vs. Treatment (`new_page`) **11.881%**.
  - Absolute lift: **−0.158 pp** (relative **−1.31%**)
  - 95% CI: **[−0.394 pp, +0.078 pp]** · Two-sided **$p = 0.190$**
  - Experiment powered to detect **0.338 pp MDE** at 80% power, $\alpha = 0.05$.
- **Decision: DO NOT SHIP.** Avoid engineering rollout cost and negative risk; redirect sprint capacity to high-intent funnel friction tests.

## 2. Marketing Mix Model & Budget Optimization (`R² = 0.887`, VIF ≤ 1.15)
| Channel | Current Spend (\$K/p) | Optimal Spend (\$K/p) | Shift | Marginal ROI | Verdict |
|---|---:|---:|---:|---:|---|
| **Radio** | \$23.26K (11.6%) | **\$31.41K (15.6%)** | **+35.0%** | **1.49×** | **Scale** (under-invested) |
| **TV** | \$147.04K (73.2%) | \$149.59K (74.5%) | +1.7% | 0.40× | Hold (near saturation) |
| **Newspaper** | \$30.55K (15.2%) | **\$19.86K (9.9%)** | **−35.0%** | **0.00×** | **Cut** (redeploy spend) |

- **Impact at Zero Extra Budget:** Reallocating the same **\$200.86K/period** lifts expected sales from **15.53K → 16.71K units (+7.61%)**, worth **+\$2.36M** incremental contribution over 200 periods (at \$10 unit margin).
