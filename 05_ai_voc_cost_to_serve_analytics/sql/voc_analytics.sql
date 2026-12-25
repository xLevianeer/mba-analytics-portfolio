-- ============================================================================
-- PROJECT 05: AI-Powered Voice-of-Customer (VoC) & Cost-to-Serve Analytics
-- Dialect: SQLite 3.x
-- Tables: voc_tweets (14,640 real tweets), theme_cost_benchmarks
-- ============================================================================

-- 1. OVERALL SENTIMENT & AIRLINE BENCHMARK
SELECT
    airline,
    COUNT(*) AS total_mentions,
    SUM(CASE WHEN airline_sentiment = 'negative' THEN 1 ELSE 0 END) AS negative_mentions,
    ROUND(100.0 * AVG(CASE WHEN airline_sentiment = 'negative' THEN 1.0 ELSE 0.0 END), 2) AS negative_rate_pct,
    SUM(CASE WHEN airline_sentiment = 'positive' THEN 1 ELSE 0 END) AS positive_mentions,
    ROUND(AVG(retweet_count), 3) AS avg_viral_retweets
FROM voc_tweets
GROUP BY airline
ORDER BY negative_rate_pct DESC;


-- 2. COST-TO-SERVE RANKING BY ISSUE THEME (VOLUME vs. DOLLARS AT RISK)
-- Joins operational complaint categories to explicit benchmark unit costs.
SELECT
    t.negativereason AS issue_theme,
    COUNT(*) AS complaint_volume,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS volume_share_pct,
    b.unit_handling_cost_usd,
    b.avg_comp_voucher_usd,
    b.churn_risk_mult,
    ROUND(COUNT(*) * (b.unit_handling_cost_usd + b.avg_comp_voucher_usd * 0.35), 2) AS est_direct_cost_usd,
    ROUND(COUNT(*) * (b.unit_handling_cost_usd + b.avg_comp_voucher_usd * 0.35 + b.churn_risk_mult * 45.0), 2) AS est_total_dollars_at_risk,
    RANK() OVER (ORDER BY COUNT(*) DESC) AS rank_by_volume,
    RANK() OVER (ORDER BY COUNT(*) * (b.unit_handling_cost_usd + b.avg_comp_voucher_usd * 0.35 + b.churn_risk_mult * 45.0) DESC) AS rank_by_dollars_at_risk
FROM voc_tweets t
JOIN theme_cost_benchmarks b ON t.negativereason = b.issue_theme
WHERE t.airline_sentiment = 'negative'
  AND t.negativereason IS NOT NULL
GROUP BY t.negativereason, b.unit_handling_cost_usd, b.avg_comp_voucher_usd, b.churn_risk_mult
ORDER BY est_total_dollars_at_risk DESC;


-- 3. DAILY NEGATIVE COMPLAINT SPIKE MONITOR (ANOMALY BRIEF INPUT)
SELECT
    SUBSTR(tweet_created, 1, 10) AS complaint_date,
    airline,
    COUNT(*) AS total_tweets,
    SUM(CASE WHEN airline_sentiment = 'negative' THEN 1 ELSE 0 END) AS negative_tweets,
    ROUND(100.0 * AVG(CASE WHEN airline_sentiment = 'negative' THEN 1.0 ELSE 0.0 END), 1) AS neg_pct
FROM voc_tweets
GROUP BY SUBSTR(tweet_created, 1, 10), airline
ORDER BY complaint_date, airline;
