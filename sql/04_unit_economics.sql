-- 04_unit_economics.sql
-- Unit economics breakdown by city, hour, day/night, store, and week (since launch)

-- City-level Night vs Day unit economics
WITH city_store_nights AS (
    SELECT
        s.city,
        COUNT(*) * 2300.0 AS night_store_cost_inr
    FROM stores s
    CROSS JOIN generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL '1 day') AS t(dt)
    WHERE s.night_enabled
    GROUP BY s.city
)
SELECT
    o.city,
    o.day_night,
    COUNT(*) AS orders,
    ROUND(SUM(o.gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(o.discount), 2) AS discount_inr,
    ROUND(SUM(o.refunded_gmv_inr), 2) AS refunded_gmv_inr,
    ROUND(SUM(o.net_gmv), 2) AS net_gmv_inr,
    ROUND(SUM(0.22 * (o.gmv - o.discount)), 2) AS goods_gross_profit_inr,
    ROUND(SUM(o.delivery_fee), 2) AS delivery_fee_inr,
    ROUND(SUM(0.22 * o.refunded_gmv_inr), 2) AS refund_margin_impact_inr,
    ROUND(SUM(0.22 * (o.gmv - o.discount - o.refunded_gmv_inr) + o.delivery_fee), 2) AS net_revenue_contribution_inr,
    ROUND(SUM(o.rider_cost_per_order), 2) AS rider_cost_inr,
    ROUND(SUM(7.0), 2) AS packaging_cost_inr,
    CASE WHEN o.day_night = 'Night' THEN ROUND(csn.night_store_cost_inr, 2) ELSE 0.0 END AS store_cost_inr,
    ROUND(
        SUM(0.22 * (o.gmv - o.discount - o.refunded_gmv_inr) + o.delivery_fee)
        - SUM(o.rider_cost_per_order) - SUM(7.0)
        - CASE WHEN o.day_night = 'Night' THEN csn.night_store_cost_inr ELSE 0.0 END,
        2
    ) AS contribution_margin_inr,
    ROUND(
        (SUM(0.22 * (o.gmv - o.discount - o.refunded_gmv_inr) + o.delivery_fee)
        - SUM(o.rider_cost_per_order) - SUM(7.0)
        - CASE WHEN o.day_night = 'Night' THEN csn.night_store_cost_inr ELSE 0.0 END) / COUNT(*),
        2
    ) AS contribution_margin_per_order_inr
FROM analytical_orders o
JOIN city_store_nights csn USING (city)
WHERE o.is_since_launch
GROUP BY o.city, o.day_night, csn.night_store_cost_inr
ORDER BY o.city, o.day_night;
