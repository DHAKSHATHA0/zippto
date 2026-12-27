-- 07_weekly_analysis.sql
-- Week-wise performance across all 16 weeks (Night vs Day)

WITH weekly_store_nights AS (
    SELECT
        (((CAST(dt AS DATE) - DATE '2026-08-03') // 7) + 1) AS week_number,
        COUNT(*) * 2300.0 AS night_store_cost_inr
    FROM stores s
    CROSS JOIN generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL '1 day') AS t(dt)
    WHERE s.night_enabled
    GROUP BY 1
)
SELECT
    o.week_number,
    o.day_night,
    COUNT(*) AS orders,
    COUNT(DISTINCT o.customer_id) AS active_customers,
    ROUND(SUM(o.net_gmv), 2) AS net_gmv_inr,
    ROUND(AVG(o.gmv), 2) AS aov_inr,
    ROUND(100.0 * SUM(CASE WHEN o.is_on_time THEN 1 ELSE 0 END) / COUNT(*), 2) AS on_time_pct,
    ROUND(
        SUM(0.22 * (o.gmv - o.discount - o.refunded_gmv_inr) + o.delivery_fee - o.rider_cost_per_order - 7.0)
        - CASE WHEN o.day_night = 'Night' THEN COALESCE(wsn.night_store_cost_inr, 0.0) ELSE 0.0 END,
        2
    ) AS contribution_margin_inr
FROM analytical_orders o
LEFT JOIN weekly_store_nights wsn ON o.week_number = wsn.week_number
GROUP BY o.week_number, o.day_night, wsn.night_store_cost_inr
ORDER BY o.week_number, o.day_night;
