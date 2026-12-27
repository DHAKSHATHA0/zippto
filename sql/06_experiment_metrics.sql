-- 06_experiment_metrics.sql
-- A/B Experiment summary (free_delivery vs control) using assigned-user denominator

WITH assigned AS (
    SELECT experiment_group, COUNT(*) AS assigned_users
    FROM experiment_assignment
    GROUP BY experiment_group
),
night_perf AS (
    SELECT
        experiment_group,
        COUNT(*) AS night_orders,
        COUNT(DISTINCT customer_id) AS night_ordering_users,
        SUM(gmv) AS night_gross_gmv,
        SUM(net_gmv) AS night_net_gmv,
        SUM(0.22 * (gmv - discount - refunded_gmv_inr) + delivery_fee - rider_cost_per_order - 7.0) AS night_cm_before_store
    FROM analytical_orders
    WHERE is_since_launch AND is_night
    GROUP BY experiment_group
),
all_perf AS (
    SELECT
        experiment_group,
        COUNT(*) AS total_orders_since_launch,
        SUM(net_gmv) AS total_net_gmv
    FROM analytical_orders
    WHERE is_since_launch
    GROUP BY experiment_group
)
SELECT
    a.experiment_group,
    a.assigned_users,
    n.night_ordering_users,
    ROUND(100.0 * n.night_ordering_users / a.assigned_users, 4) AS night_penetration_pct,
    n.night_orders,
    ROUND(n.night_orders * 1.0 / a.assigned_users, 6) AS night_orders_per_assigned_user,
    ROUND(n.night_gross_gmv / n.night_orders, 2) AS night_aov_inr,
    ROUND(n.night_cm_before_store / a.assigned_users, 2) AS night_cm_before_store_per_assigned_user,
    al.total_orders_since_launch,
    ROUND(al.total_orders_since_launch * 1.0 / a.assigned_users, 6) AS total_orders_per_assigned_user
FROM assigned a
JOIN night_perf n USING (experiment_group)
JOIN all_perf al USING (experiment_group)
ORDER BY a.experiment_group;
