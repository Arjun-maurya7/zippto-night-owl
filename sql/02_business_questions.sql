-- Zippto Night Owl: The 12 Business Questions (DuckDB SQL)
-- Source warehouse: data/processed/zippto_night_owl.duckdb
-- Conventions:
--   * Night = hour_ist IN (0, 1, 2, 3) [00:00, 04:00) IST
--   * Since launch = is_post_launch = TRUE (>= 2026-09-28 00:00:00 IST)
--   * Delivered orders only = table delivered_orders (non-test, deduplicated)
--   * Refunds are aggregated in delivered_orders.refund_gmv (negative values),
--     linked strictly by original_order_id.
--   * Store-night fixed cost = Rs 2,300 per night-enabled store per night
--     across all 896 rows in store_nights_spine.

-- [Q1] How many delivered orders are there after cleaning (all 16 weeks)?
SELECT COUNT(*) AS delivered_orders_all_16_weeks
FROM delivered_orders;

-- [Q2] What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.
SELECT
    ROW_NUMBER() OVER (ORDER BY SUM(gmv + refund_gmv) DESC) AS rank,
    city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(ABS(refund_gmv)), 2) AS refunded_gmv_inr,
    ROUND(SUM(gmv + refund_gmv), 2) AS net_gmv_inr
FROM delivered_orders
WHERE is_post_launch = TRUE
GROUP BY city
ORDER BY net_gmv_inr DESC;

-- [Q3] What share of orders since launch are night orders (%)?
SELECT
    COUNT(*) AS total_post_launch_orders,
    SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
    SUM(CASE WHEN NOT is_night THEN 1 ELSE 0 END) AS day_orders,
    ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_order_share_pct
FROM delivered_orders
WHERE is_post_launch = TRUE;

-- [Q4] What is the average order value (GMV) of night orders and of day orders since launch?
SELECT
    hour_band,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(AVG(gmv), 2) AS avg_order_value_gmv_inr
FROM delivered_orders
WHERE is_post_launch = TRUE
GROUP BY hour_band
ORDER BY hour_band DESC;

-- [Q5] What is the on-time % (delivered within promised minutes) for night and day since launch?
SELECT
    hour_band,
    COUNT(*) AS delivered_orders,
    SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(100.0 * SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) / COUNT(*), 4) AS on_time_pct
FROM delivered_orders
WHERE is_post_launch = TRUE
GROUP BY hour_band
ORDER BY hour_band DESC;

-- [Q6] Contribution margin per order for night and day since launch (primary refund-adjusted + unadjusted sensitivity)
WITH store_cost_by_store_night AS (
    SELECT
        store_id,
        night_date_ist,
        delivered_night_orders,
        2300.0 AS store_night_cost,
        CASE WHEN delivered_night_orders > 0 THEN 2300.0 / delivered_night_orders ELSE 0.0 END AS alloc_cost_per_order
    FROM store_nights_spine
),
orders_enriched AS (
    SELECT
        d.hour_band,
        d.is_night,
        d.gmv,
        d.discount,
        d.refund_gmv,
        d.delivery_fee,
        d.rider_cost_per_order AS rider_cost,
        7.0 AS packaging_cost,
        CASE WHEN d.is_night THEN COALESCE(sc.alloc_cost_per_order, 0.0) ELSE 0.0 END AS store_cost_alloc
    FROM delivered_orders d
    LEFT JOIN store_cost_by_store_night sc
        ON d.is_night = TRUE
       AND d.store_id = sc.store_id
       AND d.order_date_ist = sc.night_date_ist
    WHERE d.is_post_launch = TRUE
),
store_cost_total AS (
    SELECT SUM(store_night_cost) AS total_night_store_cost FROM store_cost_by_store_night
)
SELECT
    o.hour_band,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(0.22 * (o.gmv + o.refund_gmv - o.discount) + o.delivery_fee), 2) AS net_rev_refund_adj_inr,
    ROUND(SUM(0.22 * (o.gmv - o.discount) + o.delivery_fee), 2) AS net_rev_unadj_inr,
    ROUND(SUM(o.rider_cost), 2) AS rider_cost_inr,
    ROUND(SUM(o.packaging_cost), 2) AS packaging_cost_inr,
    ROUND(CASE WHEN o.hour_band = 'night' THEN MAX(t.total_night_store_cost) ELSE 0.0 END, 2) AS store_cost_inr,
    ROUND(
        (SUM(0.22 * (o.gmv + o.refund_gmv - o.discount) + o.delivery_fee)
         - SUM(o.rider_cost) - SUM(o.packaging_cost)
         - CASE WHEN o.hour_band = 'night' THEN MAX(t.total_night_store_cost) ELSE 0.0 END) / COUNT(*),
        2
    ) AS cm_per_order_refund_adj_inr,
    ROUND(
        (SUM(0.22 * (o.gmv - o.discount) + o.delivery_fee)
         - SUM(o.rider_cost) - SUM(o.packaging_cost)
         - CASE WHEN o.hour_band = 'night' THEN MAX(t.total_night_store_cost) ELSE 0.0 END) / COUNT(*),
        2
    ) AS cm_per_order_unadj_inr
FROM orders_enriched o
CROSS JOIN store_cost_total t
GROUP BY o.hour_band
ORDER BY o.hour_band DESC;

-- [Q7] Which city has the most negative contribution margin per night order? (All 4 cities ranked)
WITH store_cost_by_city AS (
    SELECT
        city,
        COUNT(*) AS store_nights,
        COUNT(*) * 2300.0 AS total_store_cost
    FROM store_nights_spine
    GROUP BY city
),
night_orders_by_city AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(0.22 * (gmv + refund_gmv - discount) + delivery_fee) AS net_rev_refund_adj,
        SUM(0.22 * (gmv - discount) + delivery_fee) AS net_rev_unadj,
        SUM(rider_cost_per_order) AS rider_cost,
        COUNT(*) * 7.0 AS packaging_cost
    FROM delivered_orders
    WHERE is_post_launch = TRUE AND is_night = TRUE
    GROUP BY city
)
SELECT
    ROW_NUMBER() OVER (
        ORDER BY (n.net_rev_refund_adj - n.rider_cost - n.packaging_cost - s.total_store_cost) / n.night_orders ASC
    ) AS worst_rank,
    n.city,
    n.night_orders,
    s.store_nights,
    ROUND(s.total_store_cost, 2) AS store_cost_inr,
    ROUND((n.net_rev_refund_adj - n.rider_cost - n.packaging_cost - s.total_store_cost), 2) AS total_cm_refund_adj_inr,
    ROUND((n.net_rev_refund_adj - n.rider_cost - n.packaging_cost - s.total_store_cost) / n.night_orders, 2) AS cm_per_order_refund_adj_inr,
    ROUND((n.net_rev_unadj - n.rider_cost - n.packaging_cost - s.total_store_cost) / n.night_orders, 2) AS cm_per_order_unadj_inr
FROM night_orders_by_city n
INNER JOIN store_cost_by_city s ON n.city = s.city
ORDER BY cm_per_order_refund_adj_inr ASC;

-- [Q8] Night repeat rate: of customers with >= 1 night order since launch, what % placed >= 2?
WITH cust_night AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders
    FROM delivered_orders
    WHERE is_post_launch = TRUE AND is_night = TRUE
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS customers_with_1plus_night_orders,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS customers_with_2plus_night_orders,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_repeat_rate_pct
FROM cust_night;

-- [Q9] Refund rate (refunded GMV as % of GMV) for night and day orders since launch
SELECT
    hour_band,
    COUNT(*) AS delivered_orders,
    SUM(CASE WHEN has_refund THEN 1 ELSE 0 END) AS refunded_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(ABS(refund_gmv)), 2) AS refunded_gmv_inr,
    ROUND(100.0 * SUM(ABS(refund_gmv)) / SUM(gmv), 4) AS refund_rate_gmv_pct
FROM delivered_orders
WHERE is_post_launch = TRUE
GROUP BY hour_band
ORDER BY hour_band DESC;

-- [Q10] How many duplicate order rows did you remove? (Exact + cross-system breakdown)
SELECT
    (SELECT before_count FROM data_quality_audit WHERE metric = 'exact_duplicates_removed') AS exact_duplicates_removed,
    (SELECT before_count FROM data_quality_audit WHERE metric = 'cross_system_duplicates_removed') AS cross_system_duplicates_removed,
    (SELECT before_count FROM data_quality_audit WHERE metric = 'total_duplicates_removed') AS total_duplicates_removed;

-- [Q11] How many raw rows have timestamps stamped in UTC?
SELECT COUNT(*) AS raw_utc_rows
FROM raw_orders_audit
WHERE source_system = 'legacy_pos'
  AND created_at LIKE '%Z';

-- [Q12] Experiment: night orders per assigned user (all assigned users incl. zero-order) & % lift
WITH night_by_cust AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders
    FROM delivered_orders
    WHERE is_post_launch = TRUE AND is_night = TRUE
    GROUP BY customer_id
),
by_group AS (
    SELECT
        e.experiment_group,
        COUNT(*) AS assigned_users,
        SUM(COALESCE(n.night_orders, 0)) AS night_orders,
        SUM(COALESCE(n.night_orders, 0))::DOUBLE / COUNT(*) AS night_orders_per_user
    FROM experiment_assignment_clean e
    LEFT JOIN night_by_cust n ON e.customer_id = n.customer_id
    GROUP BY e.experiment_group
)
SELECT
    MAX(CASE WHEN experiment_group = 'free_delivery' THEN assigned_users END) AS treatment_users,
    MAX(CASE WHEN experiment_group = 'free_delivery' THEN night_orders END) AS treatment_night_orders,
    ROUND(MAX(CASE WHEN experiment_group = 'free_delivery' THEN night_orders_per_user END), 6) AS treatment_orders_per_user,
    MAX(CASE WHEN experiment_group = 'control' THEN assigned_users END) AS control_users,
    MAX(CASE WHEN experiment_group = 'control' THEN night_orders END) AS control_night_orders,
    ROUND(MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END), 6) AS control_orders_per_user,
    ROUND(
        ((MAX(CASE WHEN experiment_group = 'free_delivery' THEN night_orders_per_user END)
          / MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END)) - 1.0) * 100.0,
        4
    ) AS pct_lift
FROM by_group;
