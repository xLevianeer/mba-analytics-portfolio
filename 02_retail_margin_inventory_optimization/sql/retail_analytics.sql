-- ============================================================================
-- PROJECT 02: Retail Margin Bridge, Pricing & Inventory Optimization
-- Dialect: SQLite 3.x (normalized 5-table star schema)
-- Tables: Orders, Product, Customer, People, Returns
-- ============================================================================

-- 1. EXECUTIVE BASELINE & RETURN RATE AUDIT
WITH order_level AS (
    SELECT
        o.order_id,
        MAX(CASE WHEN r.returned = 'Yes' THEN 1 ELSE 0 END) AS is_returned,
        SUM(o.sales) AS order_sales,
        SUM(o.profit) AS order_profit
    FROM orders o
    LEFT JOIN returns r ON o.order_id = r.order_id
    GROUP BY o.order_id
)
SELECT
    COUNT(*) AS total_orders,
    (SELECT COUNT(*) FROM orders) AS total_order_lines,
    (SELECT COUNT(DISTINCT product_id) FROM orders) AS active_skus,
    (SELECT COUNT(DISTINCT customer_id) FROM orders) AS active_customers,
    ROUND(SUM(order_sales), 2) AS total_sales,
    ROUND(SUM(order_profit), 2) AS total_profit,
    ROUND(100.0 * SUM(order_profit) / NULLIF(SUM(order_sales), 0), 2) AS gross_margin_pct,
    SUM(is_returned) AS returned_orders,
    ROUND(100.0 * AVG(is_returned), 2) AS order_return_rate_pct,
    ROUND(SUM(CASE WHEN is_returned = 1 THEN order_sales ELSE 0 END), 2) AS returned_sales_exposure
FROM order_level;


-- 2. DISCOUNT BAND MARGIN DESTRUCTION ANALYSIS (PRICING POWER AUDIT)
WITH disc_bands AS (
    SELECT
        sales,
        profit,
        quantity,
        discount,
        CASE
            WHEN discount = 0 THEN '00_No_Discount'
            WHEN discount <= 0.10 THEN '01_1-10%'
            WHEN discount <= 0.20 THEN '02_11-20%'
            WHEN discount <= 0.30 THEN '03_21-30%'
            WHEN discount <= 0.40 THEN '04_31-40%'
            ELSE '05_Over_40%'
        END AS discount_band
    FROM orders
)
SELECT
    discount_band,
    COUNT(*) AS order_lines,
    SUM(quantity) AS units_sold,
    ROUND(SUM(sales), 2) AS total_sales,
    ROUND(SUM(profit), 2) AS total_profit,
    ROUND(100.0 * SUM(profit) / NULLIF(SUM(sales), 0), 2) AS margin_pct,
    ROUND(100.0 * SUM(CASE WHEN profit < 0 THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct_unprofitable_lines,
    ROUND(SUM(CASE WHEN profit < 0 THEN profit ELSE 0 END), 2) AS loss_dollars_on_red_lines
FROM disc_bands
GROUP BY discount_band
ORDER BY discount_band;


-- 3. YEAR-OVER-YEAR CATEGORY PVM INPUTS (FY2014 vs FY2015)
SELECT
    o.order_year,
    p.category,
    SUM(o.quantity) AS units,
    ROUND(SUM(o.sales), 2) AS sales,
    ROUND(SUM(o.sales - o.profit), 2) AS implied_cost,
    ROUND(SUM(o.profit), 2) AS profit,
    ROUND(AVG(o.discount) * 100, 2) AS avg_discount_pct,
    ROUND(100.0 * SUM(o.profit) / NULLIF(SUM(o.sales), 0), 2) AS margin_pct,
    ROUND(SUM(o.sales) / NULLIF(SUM(o.quantity), 0), 2) AS avg_unit_price,
    ROUND(SUM(o.profit) / NULLIF(SUM(o.quantity), 0), 2) AS avg_unit_profit
FROM orders o
JOIN product p ON o.product_id = p.product_id
WHERE o.order_year IN (2012, 2013, 2014, 2015)
GROUP BY o.order_year, p.category
ORDER BY o.order_year, p.category;


-- 4. SUB-CATEGORY PROFITABILITY, DISCOUNTING & RETURN EXPOSURE
SELECT
    p.category,
    p.sub_category,
    COUNT(DISTINCT o.product_id) AS sku_count,
    SUM(o.quantity) AS units_sold,
    ROUND(SUM(o.sales), 2) AS total_sales,
    ROUND(SUM(o.profit), 2) AS total_profit,
    ROUND(100.0 * SUM(o.profit) / NULLIF(SUM(o.sales), 0), 2) AS margin_pct,
    ROUND(AVG(o.discount) * 100, 2) AS avg_discount_pct,
    ROUND(100.0 * SUM(CASE WHEN r.returned = 'Yes' THEN 1 ELSE 0 END) / COUNT(*), 2) AS line_return_rate_pct,
    RANK() OVER (ORDER BY SUM(o.profit) ASC) AS worst_profit_rank
FROM orders o
JOIN product p ON o.product_id = p.product_id
LEFT JOIN returns r ON o.order_id = r.order_id
GROUP BY p.category, p.sub_category
ORDER BY total_profit ASC;


-- 5. REGIONAL & MANAGER SCORECARD (STAR SCHEMA JOIN WITH PEOPLE + RETURNS)
SELECT
    c.region,
    pe.person AS regional_manager,
    COUNT(DISTINCT o.order_id) AS orders,
    COUNT(DISTINCT o.customer_id) AS customers,
    ROUND(SUM(o.sales), 2) AS total_sales,
    ROUND(SUM(o.profit), 2) AS total_profit,
    ROUND(100.0 * SUM(o.profit) / NULLIF(SUM(o.sales), 0), 2) AS margin_pct,
    ROUND(AVG(o.discount) * 100, 2) AS avg_discount_pct,
    ROUND(100.0 * COUNT(DISTINCT CASE WHEN r.returned = 'Yes' THEN o.order_id END)
          / NULLIF(COUNT(DISTINCT o.order_id), 0), 2) AS return_rate_pct,
    ROUND(AVG(o.ship_days), 2) AS avg_ship_days
FROM orders o
JOIN customer c ON o.customer_id = c.customer_id
LEFT JOIN people pe ON c.region = pe.region
LEFT JOIN returns r ON o.order_id = r.order_id
GROUP BY c.region, pe.person
ORDER BY total_profit DESC;


-- 6. TOP 15 PROFIT-BLEEDING SKUs (MARKDOWN / DELIST CANDIDATES)
WITH sku_perf AS (
    SELECT
        o.product_id,
        p.category,
        p.sub_category,
        p.product_name,
        COUNT(*) AS lines,
        SUM(o.quantity) AS units,
        ROUND(SUM(o.sales), 2) AS sales,
        ROUND(SUM(o.profit), 2) AS profit,
        ROUND(AVG(o.discount) * 100, 1) AS avg_disc_pct,
        ROUND(100.0 * SUM(o.profit) / NULLIF(SUM(o.sales), 0), 2) AS margin_pct
    FROM orders o
    JOIN product p ON o.product_id = p.product_id
    GROUP BY o.product_id, p.category, p.sub_category, p.product_name
)
SELECT *
FROM sku_perf
ORDER BY profit ASC
LIMIT 15;


-- 7. MONTHLY DEMAND TIME SERIES BY CATEGORY (FORECASTING & SAFETY STOCK INPUT)
SELECT
    o.order_month,
    p.category,
    SUM(o.quantity) AS units_demanded,
    ROUND(SUM(o.sales), 2) AS sales,
    ROUND(SUM(o.profit), 2) AS profit,
    ROUND(AVG(o.discount) * 100, 2) AS avg_discount_pct
FROM orders o
JOIN product p ON o.product_id = p.product_id
GROUP BY o.order_month, p.category
ORDER BY o.order_month, p.category;
