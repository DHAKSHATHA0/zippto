-- 02_data_validation.sql
-- Verify data quality invariants inside DuckDB

SELECT
    COUNT(*) AS total_analytical_orders,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    SUM(CASE WHEN is_test THEN 1 ELSE 0 END) AS test_order_count,
    SUM(CASE WHEN status != 'DELIVERED' THEN 1 ELSE 0 END) AS non_delivered_count,
    SUM(CASE WHEN city NOT IN ('Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad') THEN 1 ELSE 0 END) AS non_canonical_city_count,
    SUM(CASE WHEN created_at_ist NOT LIKE '%+0530' THEN 1 ELSE 0 END) AS non_ist_timestamp_count,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refunded_gmv_inr), 2) AS refunded_gmv_inr,
    ROUND(SUM(net_gmv), 2) AS net_gmv_inr
FROM analytical_orders;
