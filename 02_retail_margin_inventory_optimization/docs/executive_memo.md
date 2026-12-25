# Executive Decision Memo — Retail Margin Bridge, Pricing & Inventory Optimization

**TO:** Chief Operating Officer, VP of Merchandising, CFO  
**FROM:** Business & Data Analytics  
**DATE:** December 2026  
**SUBJECT:** Reversing Gross Margin Erosion via a 20% Discount Cap & Service-Level Reset  
**RECOMMENDATION:** **Approve** a strict **20% maximum discount cap** (affecting only **14.0%** of order lines) paired with a SKU-level turnaround plan for *Tables, Bookcases,* and *Supplies* and **Ridge ML demand planning (12.3% WAPE)**. Projected profit lift: **+\$93.9K** (+811 bps margin) even under conservative `-1.2` demand elasticity.

---

## 1. Executive Context & PVM Bridge (FY2014 → FY2015)
Across **5,009 order lines** (4 years, 1,729 SKUs, 793 customers), total revenue reached **\$1.10M** with **\$132.6K** profit (**12.06% margin**) and **5.91%** order return rate (**\$59.5K** returned sales exposure).

| PVM Profit Bridge Component | Impact (\$) | Narrative |
|---|---:|---|
| **FY2014 Gross Profit** | **\$41,813** | 13.39% margin on \$312.2K sales |
| Volume Effect | +\$12,129 | Strong unit growth tailwind |
| Category Mix Effect | +\$1,219 | Slight shift toward higher-margin tech |
| **Price / Discount Effect** | **−\$4,409** | Aggressive discounting offset volume gains |
| **Unit Cost Effect** | **−\$6,037** | Implied COGS/freight drag |
| **FY2015 Gross Profit (Reconciled)** | **\$44,715** | **12.50% margin (−89 bps YoY)** · diff = \$0.00 |

## 2. Key Diagnostics
1. **Hard Cliff at 20% Discount:**
   - `0%` discount: **29.0% margin** (**0.0%** unprofitable lines; **\$147.9K** profit).
   - `11–20%` discount: **12.1% margin** (**12.0%** unprofitable lines; **\$46.6K** profit).
   - `21–30%` discount: **−10.5% margin** (**92.0%** unprofitable lines; **−\$5.1K**).
   - `>40%` discount: **−85.0% margin** (**100.0%** unprofitable lines; **−\$51.5K**).
2. **Three Sub-Categories Bleed Profit:** *Tables* (**−\$9,401**, 27.0% avg discount, 8.3% return rate), *Bookcases* (**−\$2,008**, 20.3% avg discount), and *Supplies* (**−\$754**). Meanwhile *South* region trails at **7.71% margin** vs. *East* at **13.46%**.
3. **Forecasting & Inventory:** On the FY2015 holdout, **Ridge Regression (Lags + Fourier)** achieves **12.3% WAPE** (`$2,389` implied error cost) vs. Seasonal ETS (**14.2%**, `$8,599`) and Seasonal Naive (**22.5%**, `$13,614`). Real shipping lead time averages **3.96 ± 1.74 days** → **EOQ = 227.8 units**, **99.0% risk-optimal service level** (ROP = **295.1 units**, SS working capital = **\$11.4K**).

## 3. Recommended 90-Day Action Plan
| Phase | Action | Expected Impact |
|---|---|---|
| Days 1–30 | Enforce automated ERP discount approval gate at **>20%**; eliminate >40% discounting | **+\$93.9K** modeled profit recovery (20.2% margin) |
| Days 15–60 | Renegotiate vendor costs / delist bottom loss-making *Tables* & *Bookcases* SKUs; audit *South* region pricing | Recover up to **\$12.2K** direct sub-category losses |
| Days 30–90 | Deploy monthly Ridge ML forecast + ABC–XYZ differentiated replenishment (99% SL for A-tier vs. lower buffer for C-Z tail) | Reduce annual forecast error cost by **82%** vs. naive |

## 4. Assumptions & Limitations
- Discount-cap simulation applies a conservative **−12% unit demand drop per 10 pp discount reduction** (elasticity `= -1.2`); live rollout should A/B test by region before company-wide mandate.
- Holding rate (**22%/yr**), PO setup cost (**\$45**), and stockout penalty (**1.35× margin**) are editable directly on the Excel `EOQ_Safety_Stock` tab.
