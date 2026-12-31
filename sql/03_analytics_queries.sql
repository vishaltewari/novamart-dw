-- ============================================================
-- NovaMart Analytical Reporting Queries (OLAP)
-- ============================================================

USE novamart_dw;

-- ------------------------------------------------------------
-- 1. Monthly Revenue Growth (Month-over-Month % using LAG())
-- ------------------------------------------------------------
WITH monthly_revenue AS (
    SELECT
        d.year,
        d.month,
        DATE_FORMAT(d.full_date, '%Y-%m') AS sales_month,
        ROUND(SUM(f.total_revenue), 2)    AS total_revenue
    FROM Fact_Sales f
    JOIN Dim_Date d ON f.date_key = d.date_key
    GROUP BY d.year, d.month, DATE_FORMAT(d.full_date, '%Y-%m')
)
SELECT
    sales_month,
    total_revenue,
    LAG(total_revenue) OVER (ORDER BY year, month) AS prev_month_revenue,
    ROUND(
        ((total_revenue - LAG(total_revenue) OVER (ORDER BY year, month))
        / NULLIF(LAG(total_revenue) OVER (ORDER BY year, month), 0)) * 100,
        2
    ) AS mom_growth_pct
FROM monthly_revenue
ORDER BY year, month;


-- ------------------------------------------------------------
-- 2. Top 3 Regional Performers per Category (CTE + DENSE_RANK())
-- ------------------------------------------------------------
WITH regional_product_sales AS (
    SELECT
        s.region,
        p.category_name,
        p.product_name,
        SUM(f.quantity_sold)           AS total_units_sold,
        ROUND(SUM(f.total_revenue), 2) AS total_revenue
    FROM Fact_Sales f
    JOIN Dim_Store   s ON f.store_key   = s.store_key
    JOIN Dim_Product p ON f.product_key = p.product_key
    GROUP BY s.region, p.category_name, p.product_name
),
ranked_products AS (
    SELECT
        region,
        category_name,
        product_name,
        total_units_sold,
        total_revenue,
        DENSE_RANK() OVER (
            PARTITION BY region, category_name
            ORDER BY total_revenue DESC
        ) AS revenue_rank
    FROM regional_product_sales
)
SELECT
    region,
    category_name,
    revenue_rank,
    product_name,
    total_units_sold,
    total_revenue
FROM ranked_products
WHERE revenue_rank <= 3
ORDER BY region, category_name, revenue_rank;


-- ------------------------------------------------------------
-- 3. Customer Segmentation (Spending Tiers via CASE & Aggregation)
-- ------------------------------------------------------------
WITH customer_spend AS (
    SELECT
        c.customer_id,
        c.full_name,
        c.email,
        c.loyalty_tier,
        COUNT(DISTINCT f.order_id)     AS total_orders,
        ROUND(SUM(f.total_revenue), 2) AS lifetime_spend
    FROM Fact_Sales f
    JOIN Dim_Customer c ON f.customer_key = c.customer_key
    WHERE c.is_current = TRUE
    GROUP BY c.customer_id, c.full_name, c.email, c.loyalty_tier
)
SELECT
    CASE
        WHEN lifetime_spend >= 10000 THEN 'Gold'
        WHEN lifetime_spend >= 5000  THEN 'Silver'
        ELSE 'Bronze'
    END AS spending_tier,
    COUNT(*)                         AS customer_count,
    ROUND(AVG(lifetime_spend), 2)    AS avg_lifetime_spend,
    ROUND(SUM(lifetime_spend), 2)    AS tier_total_revenue
FROM customer_spend
GROUP BY spending_tier
ORDER BY tier_total_revenue DESC;


-- ------------------------------------------------------------
-- 4. Weekend vs. Weekday Performance (Volume, Units Sold, AOV)
-- ------------------------------------------------------------
SELECT
    CASE
        WHEN d.is_weekend = 1 THEN 'Weekend'
        ELSE 'Weekday'
    END AS day_type,
    COUNT(DISTINCT f.order_id)                                     AS total_orders,
    SUM(f.quantity_sold)                                           AS total_units_sold,
    ROUND(SUM(f.total_revenue), 2)                                 AS total_revenue,
    ROUND(SUM(f.total_revenue) / COUNT(DISTINCT f.order_id), 2)    AS avg_order_value
FROM Fact_Sales f
JOIN Dim_Date d ON f.date_key = d.date_key
GROUP BY day_type
ORDER BY total_revenue DESC;