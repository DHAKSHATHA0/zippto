-- 05_customer_analytics.sql
-- Customer segmentation and night repeat / daytime spillover metrics (since launch)

WITH cust_orders AS (
    SELECT
        customer_id,
        SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
        SUM(CASE WHEN NOT is_night THEN 1 ELSE 0 END) AS day_orders,
        COUNT(*) AS total_orders,
        SUM(net_gmv) AS total_net_gmv
    FROM analytical_orders
    WHERE is_since_launch
    GROUP BY customer_id
),
segmented AS (
    SELECT
        customer_id,
        night_orders,
        day_orders,
        total_orders,
        total_net_gmv,
        CASE
            WHEN night_orders > 0 AND day_orders > 0 THEN 'Hybrid'
            WHEN night_orders > 0 AND day_orders = 0 THEN 'Night-Only'
            ELSE 'Day-Only'
        END AS segment
    FROM cust_orders
)
SELECT
    segment,
    COUNT(*) AS customers,
    ROUND(AVG(total_orders), 3) AS avg_total_orders,
    ROUND(AVG(night_orders), 3) AS avg_night_orders,
    ROUND(AVG(day_orders), 3) AS avg_day_orders,
    ROUND(AVG(total_net_gmv), 2) AS avg_net_gmv_inr,
    ROUND(SUM(total_net_gmv), 2) AS total_net_gmv_inr
FROM segmented
GROUP BY segment
ORDER BY customers DESC;
