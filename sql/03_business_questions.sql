-- 03_business_questions.sql
-- All 12 business questions from questions.md

-- Q1: Total delivered orders across all 16 weeks
SELECT COUNT(*) AS total_delivered_orders FROM analytical_orders;

-- Q2: Net GMV (GMV minus refunds) by city since launch, ranked
SELECT
    city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refunded_gmv_inr), 2) AS refunded_gmv_inr,
    ROUND(SUM(net_gmv), 2) AS net_gmv_inr,
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank
FROM analytical_orders
WHERE is_since_launch
GROUP BY city
ORDER BY net_gmv_inr DESC;

-- Q3: Night-order share (%) since launch
SELECT
    SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
    COUNT(*) AS total_orders_since_launch,
    ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_share_pct
FROM analytical_orders
WHERE is_since_launch;

-- Q4: Average order value (GMV) of night and day orders since launch
SELECT
    day_night,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS avg_order_value_inr
FROM analytical_orders
WHERE is_since_launch
GROUP BY day_night
ORDER BY day_night;

-- Q5: On-time delivery % (delivered_minutes <= promised_minutes) for night and day since launch
SELECT
    day_night,
    COUNT(*) AS orders,
    SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(100.0 * SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END) / COUNT(*), 4) AS on_time_pct
FROM analytical_orders
WHERE is_since_launch
GROUP BY day_night
ORDER BY day_night;

-- Q6: Contribution margin per order for night and day since launch (including zero-order store-nights)
WITH store_nights AS (
    SELECT COUNT(*) * 2300.0 AS total_night_store_cost
    FROM stores s
    CROSS JOIN generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL '1 day') AS t(dt)
    WHERE s.night_enabled
),
order_margins AS (
    SELECT
        day_night,
        COUNT(*) AS orders,
        SUM(0.22 * (gmv - discount - refunded_gmv_inr) + delivery_fee) AS net_revenue_contribution,
        SUM(rider_cost_per_order) AS total_rider_cost,
        SUM(7.0) AS total_packaging_cost
    FROM analytical_orders
    WHERE is_since_launch
    GROUP BY day_night
)
SELECT
    om.day_night,
    om.orders,
    ROUND(om.net_revenue_contribution, 2) AS net_revenue_contribution_inr,
    ROUND(om.total_rider_cost, 2) AS rider_cost_inr,
    ROUND(om.total_packaging_cost, 2) AS packaging_cost_inr,
    CASE WHEN om.day_night = 'Night' THEN ROUND(sn.total_night_store_cost, 2) ELSE 0.0 END AS night_store_cost_inr,
    ROUND(
        om.net_revenue_contribution - om.total_rider_cost - om.total_packaging_cost
        - CASE WHEN om.day_night = 'Night' THEN sn.total_night_store_cost ELSE 0.0 END,
        2
    ) AS total_contribution_margin_inr,
    ROUND(
        (om.net_revenue_contribution - om.total_rider_cost - om.total_packaging_cost
        - CASE WHEN om.day_night = 'Night' THEN sn.total_night_store_cost ELSE 0.0 END) / om.orders,
        2
    ) AS contribution_margin_per_order_inr
FROM order_margins om
CROSS JOIN store_nights sn
ORDER BY om.day_night;

-- Q7: City with the most negative night contribution margin per order
WITH city_store_nights AS (
    SELECT
        s.city,
        COUNT(*) * 2300.0 AS night_store_cost_inr
    FROM stores s
    CROSS JOIN generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL '1 day') AS t(dt)
    WHERE s.night_enabled
    GROUP BY s.city
),
city_night_orders AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(0.22 * (gmv - discount - refunded_gmv_inr) + delivery_fee) AS net_rev,
        SUM(rider_cost_per_order) AS rider_cost,
        SUM(7.0) AS packaging_cost
    FROM analytical_orders
    WHERE is_since_launch AND is_night
    GROUP BY city
)
SELECT
    cno.city,
    cno.night_orders,
    ROUND(cno.net_rev - cno.rider_cost - cno.packaging_cost - csn.night_store_cost_inr, 2) AS total_night_cm_inr,
    ROUND((cno.net_rev - cno.rider_cost - cno.packaging_cost - csn.night_store_cost_inr) / cno.night_orders, 2) AS night_cm_per_order_inr
FROM city_night_orders cno
JOIN city_store_nights csn USING (city)
ORDER BY night_cm_per_order_inr ASC;

-- Q8: Night repeat rate (customers with >= 2 night orders / customers with >= 1 night order)
WITH cust_night AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM analytical_orders
    WHERE is_since_launch AND is_night
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers_1plus,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers_2plus,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_repeat_rate_pct
FROM cust_night;

-- Q9: Refund rate (refunded GMV as % of GMV) for night and day orders since launch
SELECT
    day_night,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refunded_gmv_inr), 2) AS refunded_gmv_inr,
    ROUND(100.0 * SUM(refunded_gmv_inr) / SUM(gmv), 4) AS refund_rate_pct
FROM analytical_orders
WHERE is_since_launch
GROUP BY day_night
ORDER BY day_night;

-- Q10 & Q11 are verified from raw/audit tables (also exposed in business_questions.py)

-- Q12: Experiment night orders per assigned user (free_delivery vs control) and % lift
WITH assigned AS (
    SELECT experiment_group, COUNT(*) AS assigned_users
    FROM experiment_assignment
    GROUP BY experiment_group
),
night_orders AS (
    SELECT experiment_group, COUNT(*) AS night_orders
    FROM analytical_orders
    WHERE is_since_launch AND is_night
    GROUP BY experiment_group
)
SELECT
    a.experiment_group,
    a.assigned_users,
    COALESCE(n.night_orders, 0) AS night_orders,
    ROUND(COALESCE(n.night_orders, 0) * 1.0 / a.assigned_users, 6) AS night_orders_per_assigned_user
FROM assigned a
LEFT JOIN night_orders n USING (experiment_group)
ORDER BY a.experiment_group;
