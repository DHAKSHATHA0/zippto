-- 01_database_inspection.sql
-- Inspect tables, row counts, and date boundaries in zippto_analytics.duckdb

SELECT 'cleaned_orders' AS table_name, COUNT(*) AS row_count FROM cleaned_orders
UNION ALL SELECT 'analytical_orders', COUNT(*) FROM analytical_orders
UNION ALL SELECT 'refunds', COUNT(*) FROM refunds
UNION ALL SELECT 'order_refunds', COUNT(*) FROM order_refunds
UNION ALL SELECT 'customers', COUNT(*) FROM customers
UNION ALL SELECT 'riders', COUNT(*) FROM riders
UNION ALL SELECT 'stores', COUNT(*) FROM stores
UNION ALL SELECT 'experiment_assignment', COUNT(*) FROM experiment_assignment
UNION ALL SELECT 'cost_rider_by_hour', COUNT(*) FROM cost_rider_by_hour;

SELECT
    MIN(order_date) AS min_order_date,
    MAX(order_date) AS max_order_date,
    MIN(week_number) AS min_week,
    MAX(week_number) AS max_week,
    COUNT(DISTINCT order_date) AS total_days
FROM analytical_orders;
