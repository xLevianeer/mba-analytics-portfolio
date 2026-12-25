-- ============================================================================
-- PROJECT 04: Marketing Mix Modeling, Attribution & A/B Experimentation Suite
-- Dialect: SQLite 3.x
-- Tables: ab_raw (294,478 rows), ab_clean, ad_spend (200 periods)
-- ============================================================================

-- 1. A/B TEST DATA QUALITY & ASSIGNMENT INTEGRITY AUDIT
SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT user_id) AS distinct_users,
    COUNT(*) - COUNT(DISTINCT user_id) AS duplicate_user_rows,
    SUM(CASE WHEN ("group" = 'treatment' AND landing_page <> 'new_page')
              OR ("group" = 'control' AND landing_page <> 'old_page') THEN 1 ELSE 0 END) AS mismatched_assignment_rows,
    ROUND(100.0 * AVG(converted), 4) AS raw_conversion_pct
FROM ab_raw;


-- 2. CLEAN A/B CONVERSION SUMMARY (CONTROL vs TREATMENT)
SELECT
    "group" AS experiment_arm,
    landing_page,
    COUNT(*) AS users,
    SUM(converted) AS conversions,
    ROUND(100.0 * AVG(converted), 4) AS conversion_rate_pct
FROM ab_clean
GROUP BY "group", landing_page
ORDER BY "group";


-- 3. DAILY EXPERIMENT CONVERSION TREND (NOVELTY & STABILITY CHECK)
SELECT
    SUBSTR(timestamp, 1, 10) AS visit_date,
    SUM(CASE WHEN "group" = 'control' THEN 1 ELSE 0 END) AS control_users,
    SUM(CASE WHEN "group" = 'treatment' THEN 1 ELSE 0 END) AS treatment_users,
    ROUND(100.0 * AVG(CASE WHEN "group" = 'control' THEN converted END), 3) AS control_cvr_pct,
    ROUND(100.0 * AVG(CASE WHEN "group" = 'treatment' THEN converted END), 3) AS treatment_cvr_pct
FROM ab_clean
GROUP BY SUBSTR(timestamp, 1, 10)
ORDER BY visit_date;


-- 4. ADVERTISING SPEND EFFICIENCY & SHARE OF VOICE SUMMARY
SELECT
    COUNT(*) AS periods,
    ROUND(SUM(TV), 2) AS total_tv_spend_k,
    ROUND(SUM(radio), 2) AS total_radio_spend_k,
    ROUND(SUM(newspaper), 2) AS total_newspaper_spend_k,
    ROUND(SUM(TV + radio + newspaper), 2) AS total_media_spend_k,
    ROUND(100.0 * SUM(TV) / SUM(TV + radio + newspaper), 2) AS tv_share_pct,
    ROUND(100.0 * SUM(radio) / SUM(TV + radio + newspaper), 2) AS radio_share_pct,
    ROUND(100.0 * SUM(newspaper) / SUM(TV + radio + newspaper), 2) AS newspaper_share_pct,
    ROUND(SUM(sales), 2) AS total_sales_units_k
FROM ad_spend;
