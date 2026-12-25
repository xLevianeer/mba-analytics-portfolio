-- ============================================================================
-- PROJECT 03: Fintech Credit Risk, Pricing & Portfolio Risk Simulator
-- Dialect: SQLite 3.x
-- Dataset: credit_risk_dataset.csv (32,581 loan records)
-- ============================================================================

-- 1. PORTFOLIO BASELINE & DATA QUALITY AUDIT
SELECT
    COUNT(*) AS total_loans,
    ROUND(SUM(loan_amnt), 2) AS total_exposure_dollars,
    ROUND(AVG(loan_amnt), 2) AS avg_loan_size,
    ROUND(AVG(loan_int_rate), 2) AS avg_interest_rate_pct,
    ROUND(100.0 * AVG(loan_status), 2) AS portfolio_default_rate_pct,
    ROUND(100.0 * SUM(CASE WHEN loan_status = 1 THEN loan_amnt ELSE 0 END) / SUM(loan_amnt), 2) AS dollar_weighted_default_pct,
    SUM(CASE WHEN loan_int_rate IS NULL THEN 1 ELSE 0 END) AS missing_int_rate_rows,
    SUM(CASE WHEN person_emp_length IS NULL THEN 1 ELSE 0 END) AS missing_emp_len_rows
FROM loans_clean;


-- 2. RISK-RETURN PROFILE BY LOAN GRADE (A–G)
-- Measures whether higher interest rates compensate for higher default losses.
WITH grade_stats AS (
    SELECT
        loan_grade,
        COUNT(*) AS loans,
        SUM(loan_amnt) AS exposure,
        AVG(loan_int_rate) AS avg_apr_pct,
        AVG(loan_status) AS pd_rate,
        SUM(CASE WHEN loan_status = 1 THEN loan_amnt ELSE 0 END) AS defaulted_principal
    FROM loans_clean
    GROUP BY loan_grade
)
SELECT
    loan_grade,
    loans,
    ROUND(exposure, 2) AS total_exposure,
    ROUND(100.0 * exposure / SUM(exposure) OVER (), 2) AS exposure_share_pct,
    ROUND(avg_apr_pct, 2) AS avg_apr_pct,
    ROUND(100.0 * pd_rate, 2) AS default_rate_pct,
    -- Illustrative LGD = 65%, Funding + Servicing = 5.5%
    ROUND(100.0 * ((avg_apr_pct / 100.0) * (1 - pd_rate) - (0.65 * pd_rate) - 0.055), 2) AS est_net_spread_pct,
    ROUND(defaulted_principal * 0.65, 2) AS est_expected_loss_dollars
FROM grade_stats
ORDER BY loan_grade;


-- 3. DEFAULT RISK BY LOAN INTENT & HOME OWNERSHIP
SELECT
    loan_intent,
    person_home_ownership,
    COUNT(*) AS loans,
    ROUND(AVG(loan_int_rate), 2) AS avg_apr_pct,
    ROUND(100.0 * AVG(loan_status), 2) AS default_rate_pct,
    ROUND(SUM(loan_amnt), 2) AS total_exposure
FROM loans_clean
GROUP BY loan_intent, person_home_ownership
HAVING COUNT(*) >= 100
ORDER BY default_rate_pct DESC;


-- 4. DEBT-TO-INCOME (LOAN % OF INCOME) CONCENTRATION BANDS
WITH dti_bands AS (
    SELECT
        *,
        CASE
            WHEN loan_percent_income < 0.10 THEN '01_<10%'
            WHEN loan_percent_income < 0.20 THEN '02_10-19%'
            WHEN loan_percent_income < 0.30 THEN '03_20-29%'
            WHEN loan_percent_income < 0.40 THEN '04_30-39%'
            ELSE '05_40%+'
        END AS dti_band
    FROM loans_clean
)
SELECT
    dti_band,
    COUNT(*) AS loans,
    ROUND(AVG(loan_amnt), 2) AS avg_loan,
    ROUND(AVG(loan_int_rate), 2) AS avg_apr_pct,
    ROUND(100.0 * AVG(loan_status), 2) AS default_rate_pct,
    ROUND(100.0 * SUM(CASE WHEN loan_status = 1 THEN loan_amnt ELSE 0 END) / SUM(loan_amnt), 2) AS dollar_default_pct
FROM dti_bands
GROUP BY dti_band
ORDER BY dti_band;


-- 5. PRIOR CREDIT BUREAU DEFAULT FLAG IMPACT
SELECT
    cb_person_default_on_file AS prior_default_flag,
    COUNT(*) AS loans,
    ROUND(AVG(loan_int_rate), 2) AS avg_apr_pct,
    ROUND(100.0 * AVG(loan_status), 2) AS default_rate_pct,
    ROUND(AVG(person_income), 2) AS avg_income,
    ROUND(SUM(loan_amnt), 2) AS total_exposure
FROM loans_clean
GROUP BY cb_person_default_on_file;
