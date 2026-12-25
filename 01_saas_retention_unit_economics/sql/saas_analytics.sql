-- ============================================================================
-- PROJECT 01: SaaS / Subscription Revenue Retention, Churn & Unit Economics
-- Dialect: SQLite 3.x (portable CTE + window-function SQL)
-- Dataset: IBM Telco Customer Churn (7,043 real accounts) +
--          deterministically derived monthly subscription billing ledger
--          (explicitly reconstructed from tenure, MonthlyCharges, TotalCharges,
--           and Churn status — see README Assumptions & Methodology).
-- ============================================================================

-- 1. DATA QUALITY & BASELINE KPI AUDIT
-- Verifies row counts, blank TotalCharges (new tenure=0 accounts), and baseline churn.
SELECT
    COUNT(*) AS total_accounts,
    SUM(CASE WHEN tenure = 0 THEN 1 ELSE 0 END) AS zero_tenure_accounts,
    SUM(CASE WHEN TRIM(TotalCharges) = '' OR TotalCharges IS NULL THEN 1 ELSE 0 END) AS blank_total_charges,
    ROUND(100.0 * AVG(churn_flag), 2) AS logo_churn_rate_pct,
    ROUND(SUM(MonthlyCharges), 2) AS total_historical_mrr_exposure,
    ROUND(SUM(CASE WHEN churn_flag = 1 THEN MonthlyCharges ELSE 0 END), 2) AS churned_mrr,
    ROUND(100.0 * SUM(CASE WHEN churn_flag = 1 THEN MonthlyCharges ELSE 0 END)
          / SUM(MonthlyCharges), 2) AS revenue_churn_pct
FROM customers;


-- 2. CHURN & REVENUE LEAKAGE BY CONTRACT TYPE & PAYMENT METHOD
-- Pinpoints exact segments driving disproportionate MRR loss.
WITH segment_metrics AS (
    SELECT
        Contract,
        PaymentMethod,
        COUNT(*) AS accounts,
        SUM(churn_flag) AS churned_accounts,
        ROUND(SUM(MonthlyCharges), 2) AS total_mrr,
        ROUND(SUM(CASE WHEN churn_flag = 1 THEN MonthlyCharges ELSE 0 END), 2) AS churned_mrr,
        ROUND(AVG(tenure), 1) AS avg_tenure_months,
        ROUND(AVG(MonthlyCharges), 2) AS avg_arpu
    FROM customers
    GROUP BY Contract, PaymentMethod
)
SELECT
    Contract,
    PaymentMethod,
    accounts,
    churned_accounts,
    ROUND(100.0 * churned_accounts / accounts, 2) AS churn_rate_pct,
    avg_arpu,
    avg_tenure_months,
    churned_mrr,
    ROUND(100.0 * churned_mrr / SUM(churned_mrr) OVER (), 2) AS share_of_total_churned_mrr_pct,
    RANK() OVER (ORDER BY churned_mrr DESC) AS mrr_loss_rank
FROM segment_metrics
ORDER BY churned_mrr DESC;


-- 3. TENURE BUCKET HAZARD & EARLY-LIFE CHURN PROFILE
-- Identifies the "onboarding danger zone" where intervention pays back fastest.
WITH tenure_bands AS (
    SELECT
        customerID,
        MonthlyCharges,
        churn_flag,
        CASE
            WHEN tenure = 0 THEN '00_New_M0'
            WHEN tenure BETWEEN 1 AND 6 THEN '01_M1-M6'
            WHEN tenure BETWEEN 7 AND 12 THEN '02_M7-M12'
            WHEN tenure BETWEEN 13 AND 24 THEN '03_M13-M24'
            WHEN tenure BETWEEN 25 AND 48 THEN '04_M25-M48'
            ELSE '05_M49-M72'
        END AS tenure_band
    FROM customers
)
SELECT
    tenure_band,
    COUNT(*) AS accounts,
    SUM(churn_flag) AS churned_accounts,
    ROUND(100.0 * AVG(churn_flag), 2) AS churn_rate_pct,
    ROUND(SUM(MonthlyCharges), 2) AS mrr_at_risk_total,
    ROUND(SUM(CASE WHEN churn_flag = 1 THEN MonthlyCharges ELSE 0 END), 2) AS churned_mrr,
    ROUND(SUM(CASE WHEN churn_flag = 1 THEN MonthlyCharges ELSE 0 END) * 12, 2) AS annualized_arr_lost
FROM tenure_bands
GROUP BY tenure_band
ORDER BY tenure_band;


-- 4. SERVICE ADOPTION & STICKINESS (MULTI-PRODUCT MOAT)
-- Measures how add-on security/support/backup products compress churn.
WITH addon_counts AS (
    SELECT
        customerID,
        churn_flag,
        MonthlyCharges,
        tenure,
        InternetService,
        (CASE WHEN OnlineSecurity = 'Yes' THEN 1 ELSE 0 END +
         CASE WHEN OnlineBackup = 'Yes' THEN 1 ELSE 0 END +
         CASE WHEN DeviceProtection = 'Yes' THEN 1 ELSE 0 END +
         CASE WHEN TechSupport = 'Yes' THEN 1 ELSE 0 END +
         CASE WHEN StreamingTV = 'Yes' THEN 1 ELSE 0 END +
         CASE WHEN StreamingMovies = 'Yes' THEN 1 ELSE 0 END) AS addon_count
    FROM customers
    WHERE InternetService <> 'No'
)
SELECT
    InternetService,
    addon_count,
    COUNT(*) AS accounts,
    ROUND(100.0 * AVG(churn_flag), 2) AS churn_rate_pct,
    ROUND(AVG(MonthlyCharges), 2) AS avg_mrr,
    ROUND(AVG(tenure), 1) AS avg_tenure_months
FROM addon_counts
GROUP BY InternetService, addon_count
ORDER BY InternetService, addon_count;


-- 5. MRR WATERFALL (NEW / EXPANSION / CONTRACTION / CHURN / ENDING MRR)
-- Uses LAG() window function across the reconstructed monthly billing ledger.
WITH customer_monthly AS (
    SELECT
        customerID,
        month_index,
        period_month,
        mrr,
        LAG(mrr, 1, 0.0) OVER (PARTITION BY customerID ORDER BY month_index) AS prev_mrr
    FROM monthly_ledger
),
movements AS (
    SELECT
        period_month,
        month_index,
        SUM(prev_mrr) AS starting_mrr,
        SUM(CASE WHEN prev_mrr = 0 AND mrr > 0 THEN mrr ELSE 0 END) AS new_mrr,
        SUM(CASE WHEN prev_mrr > 0 AND mrr > prev_mrr THEN mrr - prev_mrr ELSE 0 END) AS expansion_mrr,
        SUM(CASE WHEN prev_mrr > 0 AND mrr > 0 AND mrr < prev_mrr THEN mrr - prev_mrr ELSE 0 END) AS contraction_mrr,
        SUM(CASE WHEN prev_mrr > 0 AND mrr = 0 THEN -prev_mrr ELSE 0 END) AS churned_mrr,
        SUM(mrr) AS ending_mrr
    FROM customer_monthly
    GROUP BY period_month, month_index
)
SELECT
    period_month,
    month_index,
    ROUND(starting_mrr, 2) AS starting_mrr,
    ROUND(new_mrr, 2) AS new_mrr,
    ROUND(expansion_mrr, 2) AS expansion_mrr,
    ROUND(contraction_mrr, 2) AS contraction_mrr,
    ROUND(churned_mrr, 2) AS churned_mrr,
    ROUND(ending_mrr, 2) AS ending_mrr,
    ROUND(CASE WHEN starting_mrr > 0
               THEN 100.0 * (starting_mrr + expansion_mrr + contraction_mrr + churned_mrr) / starting_mrr
               ELSE 100.0 END, 2) AS monthly_nrr_pct,
    ROUND(CASE WHEN starting_mrr > 0
               THEN 100.0 * (starting_mrr + contraction_mrr + churned_mrr) / starting_mrr
               ELSE 100.0 END, 2) AS monthly_grr_pct
FROM movements
ORDER BY month_index;


-- 6. COHORT RETENTION MATRIX (LOGO & REVENUE RETENTION BY QUARTERLY COHORT)
WITH cohort_base AS (
    SELECT
        cohort_quarter,
        COUNT(DISTINCT customerID) AS cohort_size,
        SUM(CASE WHEN months_since_join = 0 THEN mrr ELSE 0 END) AS cohort_m0_mrr
    FROM monthly_ledger
    WHERE months_since_join = 0 AND mrr > 0
    GROUP BY cohort_quarter
),
cohort_activity AS (
    SELECT
        l.cohort_quarter,
        l.months_since_join,
        COUNT(DISTINCT CASE WHEN l.mrr > 0 THEN l.customerID END) AS active_logos,
        SUM(l.mrr) AS active_mrr
    FROM monthly_ledger l
    GROUP BY l.cohort_quarter, l.months_since_join
)
SELECT
    a.cohort_quarter,
    a.months_since_join,
    b.cohort_size,
    a.active_logos,
    ROUND(100.0 * a.active_logos / b.cohort_size, 2) AS logo_retention_pct,
    ROUND(b.cohort_m0_mrr, 2) AS cohort_m0_mrr,
    ROUND(a.active_mrr, 2) AS active_mrr,
    ROUND(100.0 * a.active_mrr / NULLIF(b.cohort_m0_mrr, 0), 2) AS revenue_retention_pct
FROM cohort_activity a
JOIN cohort_base b ON a.cohort_quarter = b.cohort_quarter
WHERE a.months_since_join IN (0, 3, 6, 12, 18, 24, 36, 48, 60)
ORDER BY a.cohort_quarter, a.months_since_join;


-- 7. HIGH-VALUE ACTIVE ACCOUNTS FOR RETENTION PRIORITIZATION
-- Ranks retained customers by MonthlyCharges (ARPU) within Contract tier using NTILE.
SELECT
    customerID,
    Contract,
    PaymentMethod,
    InternetService,
    tenure,
    MonthlyCharges,
    NTILE(4) OVER (ORDER BY MonthlyCharges DESC) AS arpu_quartile,
    CASE
        WHEN Contract = 'Month-to-month' AND tenure <= 12 AND MonthlyCharges >= 70 THEN 'Critical_HighARPU_Early'
        WHEN Contract = 'Month-to-month' AND PaymentMethod = 'Electronic check' THEN 'High_Risk_Echeck_MTM'
        WHEN Contract = 'Month-to-month' THEN 'Moderate_Risk_MTM'
        ELSE 'Low_Risk_Committed'
    END AS rule_based_risk_tier
FROM customers
WHERE churn_flag = 0
ORDER BY MonthlyCharges DESC
LIMIT 25;
