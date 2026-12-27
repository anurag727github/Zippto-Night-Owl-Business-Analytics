-- SQLite queries over zippto_analysis.sqlite (built from data/processed/*.csv).
-- All timestamps in clean_delivered_orders and since_launch_orders are IST-normalized.
-- Raw-table queries (Q10, Q11) are documented below but cannot run until the raw dataset
-- is available to materialize raw_orders.

-- Q1: delivered orders after cleaning, all 16 weeks
SELECT COUNT(*) AS delivered_orders
FROM clean_delivered_orders;

-- Q2: net GMV by city since launch, ranked
SELECT city, ROUND(SUM(gmv + refund_gmv), 2) AS net_gmv
FROM since_launch_orders
GROUP BY city
ORDER BY net_gmv DESC;

-- Q3: night share (00:00–03:59 IST)
SELECT ROUND(100.0 * SUM(CASE WHEN hour BETWEEN 0 AND 3 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_share_pct
FROM since_launch_orders;

-- Q4: gross GMV AOV by band
SELECT CASE WHEN hour BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS band,
       ROUND(AVG(gmv), 2) AS aov
FROM since_launch_orders
GROUP BY band;

-- Q5: on-time delivery rate by band
SELECT CASE WHEN hour BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS band,
       ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct
FROM since_launch_orders
GROUP BY band;

-- Q6: contribution margin per order by band
-- store_cost_alloc covers all night store-nights (0 empty store-nights in processed summary.json).
SELECT CASE WHEN hour BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS band,
       ROUND(SUM(net_revenue - rider_cost - packaging_cost - store_cost_alloc) * 1.0 / COUNT(*), 2) AS contribution_margin_per_order
FROM since_launch_orders
GROUP BY band;

-- Q7: city with lowest night contribution margin per order
-- (matches night_cm_by_city when empty_store_nights = 0; fixed cost = ₹2,300 * night stores * nights)
SELECT city,
       COUNT(*) AS night_orders,
       ROUND(SUM(net_revenue - rider_cost - packaging_cost - store_cost_alloc) * 1.0 / COUNT(*), 2) AS night_cm_per_order
FROM since_launch_orders
WHERE hour BETWEEN 0 AND 3
GROUP BY city
ORDER BY night_cm_per_order ASC
LIMIT 1;

-- Q8: repeat rate among customers with >=1 night order
WITH night_customer_orders AS (
  SELECT customer_id, COUNT(*) AS night_orders
  FROM since_launch_orders
  WHERE hour BETWEEN 0 AND 3
  GROUP BY customer_id
)
SELECT ROUND(100.0 * AVG(CASE WHEN night_orders >= 2 THEN 1.0 ELSE 0.0 END), 2) AS night_repeat_rate_pct,
       SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
       COUNT(*) AS total_night_customers
FROM night_customer_orders;

-- Q9: refunded GMV / gross GMV by band
SELECT CASE WHEN hour BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS band,
       ROUND(100.0 * (-SUM(refund_gmv)) / SUM(gmv), 2) AS refund_rate_pct
FROM since_launch_orders
GROUP BY band;

-- Q10: [REQUIRES MISSING RAW DATA: raw_orders]
-- SELECT COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows
-- FROM raw_orders;
-- Reference count from processed data_quality_checks (not a raw_orders query):
-- SELECT rows_affected AS duplicate_rows FROM data_quality_checks WHERE issue = 'duplicate order rows';

-- Q11: [REQUIRES MISSING RAW DATA: raw_orders]
-- SELECT COUNT(*) AS utc_rows
-- FROM raw_orders
-- WHERE SUBSTR(created_at, -1) = 'Z';
-- Reference count from processed data_quality_checks (not a raw_orders query):
-- SELECT rows_affected AS utc_rows FROM data_quality_checks WHERE issue = 'UTC-stamped timestamps';

-- Q12: experiment night orders per assigned user
-- experiment_user_metrics includes all assigned users, including zero-order users.
SELECT experiment_group,
       COUNT(*) AS assigned_users,
       SUM(night_orders) AS night_orders,
       ROUND(SUM(night_orders) * 1.0 / COUNT(*), 4) AS night_orders_per_user
FROM experiment_user_metrics
GROUP BY experiment_group
ORDER BY experiment_group;
