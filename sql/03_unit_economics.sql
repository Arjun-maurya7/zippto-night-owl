-- Zippto Night Owl: M2 Unit Economics (DuckDB SQL)
-- All calculations are post-launch (>= 2026-09-28 00:00:00 IST), delivered_orders only.
-- Primary net revenue (refund-adjusted) = 0.22 * (GMV + refund_gmv - discount) + delivery_fee
-- Sensitivity net revenue (unadjusted)   = 0.22 * (GMV - discount) + delivery_fee
-- Packaging cost = Rs 7.00 per order
-- Rider cost     = cost_rider_by_hour.rider_cost_per_order (Rs 58 / 42 / 34)
-- Store cost     = Rs 2,300 per night-enabled store-night across all 896 rows in store_nights_spine
--                  (allocated strictly to Night 00:00-03:59 orders; never allocated to Day orders)

-- [UE_NIGHT_VS_DAY]
WITH sc_total AS (SELECT SUM(2300.0) AS total_store_cost FROM store_nights_spine)
SELECT
    CASE WHEN d.is_night THEN 'night' ELSE 'day' END AS segment,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(d.gmv), 2) AS gross_gmv,
    ROUND(SUM(d.discount), 2) AS discounts,
    ROUND(SUM(d.gmv + d.refund_gmv), 2) AS refund_adj_gmv,
    ROUND(SUM(d.delivery_fee), 2) AS delivery_fees,
    ROUND(SUM(0.22 * (d.gmv + d.refund_gmv - d.discount) + d.delivery_fee), 2) AS net_revenue_refund_adj,
    ROUND(SUM(0.22 * (d.gmv - d.discount) + d.delivery_fee), 2) AS net_revenue_unadj,
    ROUND(SUM(d.rider_cost_per_order), 2) AS rider_cost,
    ROUND(COUNT(*) * 7.0, 2) AS packaging_cost,
    ROUND(CASE WHEN d.is_night THEN MAX(sc_total.total_store_cost) ELSE 0.0 END, 2) AS store_cost,
    ROUND(
        SUM(0.22 * (d.gmv + d.refund_gmv - d.discount) + d.delivery_fee)
        - SUM(d.rider_cost_per_order) - COUNT(*) * 7.0
        - CASE WHEN d.is_night THEN MAX(sc_total.total_store_cost) ELSE 0.0 END,
        2
    ) AS total_cm_refund_adj,
    ROUND(
        (SUM(0.22 * (d.gmv + d.refund_gmv - d.discount) + d.delivery_fee)
         - SUM(d.rider_cost_per_order) - COUNT(*) * 7.0
         - CASE WHEN d.is_night THEN MAX(sc_total.total_store_cost) ELSE 0.0 END) / COUNT(*),
        2
    ) AS cm_per_order_refund_adj,
    ROUND(
        (SUM(0.22 * (d.gmv - d.discount) + d.delivery_fee)
         - SUM(d.rider_cost_per_order) - COUNT(*) * 7.0
         - CASE WHEN d.is_night THEN MAX(sc_total.total_store_cost) ELSE 0.0 END) / COUNT(*),
        2
    ) AS cm_per_order_unadj
FROM delivered_orders d
CROSS JOIN sc_total
WHERE d.is_post_launch = TRUE
GROUP BY d.is_night
ORDER BY d.is_night DESC;

-- [UE_BY_CITY_NIGHT]
WITH sc_city AS (
    SELECT city, COUNT(*) AS store_nights, COUNT(*) * 2300.0 AS store_cost
    FROM store_nights_spine
    GROUP BY city
)
SELECT
    d.city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(d.gmv), 2) AS gross_gmv,
    ROUND(SUM(d.discount), 2) AS discounts,
    ROUND(SUM(d.gmv + d.refund_gmv), 2) AS refund_adj_gmv,
    ROUND(SUM(d.delivery_fee), 2) AS delivery_fees,
    ROUND(SUM(0.22 * (d.gmv + d.refund_gmv - d.discount) + d.delivery_fee), 2) AS net_revenue_refund_adj,
    ROUND(SUM(d.rider_cost_per_order), 2) AS rider_cost,
    ROUND(COUNT(*) * 7.0, 2) AS packaging_cost,
    ROUND(MAX(sc.store_cost), 2) AS store_cost,
    ROUND(
        SUM(0.22 * (d.gmv + d.refund_gmv - d.discount) + d.delivery_fee)
        - SUM(d.rider_cost_per_order) - COUNT(*) * 7.0 - MAX(sc.store_cost),
        2
    ) AS total_cm_refund_adj,
    ROUND(
        (SUM(0.22 * (d.gmv + d.refund_gmv - d.discount) + d.delivery_fee)
         - SUM(d.rider_cost_per_order) - COUNT(*) * 7.0 - MAX(sc.store_cost)) / COUNT(*),
        2
    ) AS cm_per_order_refund_adj,
    ROUND(
        (SUM(0.22 * (d.gmv - d.discount) + d.delivery_fee)
         - SUM(d.rider_cost_per_order) - COUNT(*) * 7.0 - MAX(sc.store_cost)) / COUNT(*),
        2
    ) AS cm_per_order_unadj
FROM delivered_orders d
INNER JOIN sc_city sc ON d.city = sc.city
WHERE d.is_post_launch = TRUE AND d.is_night = TRUE
GROUP BY d.city
ORDER BY cm_per_order_refund_adj ASC;

-- [UE_BY_HOUR]
WITH sc_per_sn AS (
    SELECT
        store_id,
        night_date_ist,
        CASE WHEN delivered_night_orders > 0 THEN 2300.0 / delivered_night_orders ELSE 0.0 END AS alloc_store_cost
    FROM store_nights_spine
)
SELECT
    d.hour_ist,
    CASE
        WHEN d.hour_ist BETWEEN 0 AND 3 THEN 'Night (00-03)'
        WHEN d.hour_ist BETWEEN 4 AND 5 THEN 'Early Morning (04-05)'
        WHEN d.hour_ist BETWEEN 6 AND 21 THEN 'Day (06-21)'
        ELSE 'Late Evening (22-23)'
    END AS hour_band_4,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(d.gmv), 2) AS gross_gmv,
    ROUND(SUM(d.discount), 2) AS discounts,
    ROUND(SUM(d.gmv + d.refund_gmv), 2) AS refund_adj_gmv,
    ROUND(SUM(d.delivery_fee), 2) AS delivery_fees,
    ROUND(SUM(0.22 * (d.gmv + d.refund_gmv - d.discount) + d.delivery_fee), 2) AS net_revenue_refund_adj,
    ROUND(SUM(d.rider_cost_per_order), 2) AS rider_cost,
    ROUND(COUNT(*) * 7.0, 2) AS packaging_cost,
    ROUND(SUM(CASE WHEN d.is_night THEN COALESCE(sc.alloc_store_cost, 0.0) ELSE 0.0 END), 2) AS store_cost,
    ROUND(
        SUM(0.22 * (d.gmv + d.refund_gmv - d.discount) + d.delivery_fee)
        - SUM(d.rider_cost_per_order) - COUNT(*) * 7.0
        - SUM(CASE WHEN d.is_night THEN COALESCE(sc.alloc_store_cost, 0.0) ELSE 0.0 END),
        2
    ) AS total_cm_refund_adj,
    ROUND(
        (SUM(0.22 * (d.gmv + d.refund_gmv - d.discount) + d.delivery_fee)
         - SUM(d.rider_cost_per_order) - COUNT(*) * 7.0
         - SUM(CASE WHEN d.is_night THEN COALESCE(sc.alloc_store_cost, 0.0) ELSE 0.0 END)) / COUNT(*),
        2
    ) AS cm_per_order_refund_adj,
    ROUND(
        (SUM(0.22 * (d.gmv - d.discount) + d.delivery_fee)
         - SUM(d.rider_cost_per_order) - COUNT(*) * 7.0
         - SUM(CASE WHEN d.is_night THEN COALESCE(sc.alloc_store_cost, 0.0) ELSE 0.0 END)) / COUNT(*),
        2
    ) AS cm_per_order_unadj
FROM delivered_orders d
LEFT JOIN sc_per_sn sc
    ON d.is_night = TRUE
   AND d.store_id = sc.store_id
   AND d.order_date_ist = sc.night_date_ist
WHERE d.is_post_launch = TRUE
GROUP BY d.hour_ist
ORDER BY d.hour_ist ASC;

-- [UE_BY_CITY_HOUR_BAND]
WITH sc_city AS (
    SELECT city, COUNT(*) * 2300.0 AS store_cost
    FROM store_nights_spine
    GROUP BY city
)
SELECT
    d.city,
    CASE
        WHEN d.hour_ist BETWEEN 0 AND 3 THEN 'Night (00-03)'
        WHEN d.hour_ist BETWEEN 4 AND 5 THEN 'Early Morning (04-05)'
        WHEN d.hour_ist BETWEEN 6 AND 21 THEN 'Day (06-21)'
        ELSE 'Late Evening (22-23)'
    END AS hour_band_4,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(d.gmv), 2) AS gross_gmv,
    ROUND(SUM(d.discount), 2) AS discounts,
    ROUND(SUM(d.gmv + d.refund_gmv), 2) AS refund_adj_gmv,
    ROUND(SUM(d.delivery_fee), 2) AS delivery_fees,
    ROUND(SUM(0.22 * (d.gmv + d.refund_gmv - d.discount) + d.delivery_fee), 2) AS net_revenue_refund_adj,
    ROUND(SUM(d.rider_cost_per_order), 2) AS rider_cost,
    ROUND(COUNT(*) * 7.0, 2) AS packaging_cost,
    ROUND(CASE WHEN hour_band_4 = 'Night (00-03)' THEN MAX(sc.store_cost) ELSE 0.0 END, 2) AS store_cost,
    ROUND(
        SUM(0.22 * (d.gmv + d.refund_gmv - d.discount) + d.delivery_fee)
        - SUM(d.rider_cost_per_order) - COUNT(*) * 7.0
        - CASE WHEN hour_band_4 = 'Night (00-03)' THEN MAX(sc.store_cost) ELSE 0.0 END,
        2
    ) AS total_cm_refund_adj,
    ROUND(
        (SUM(0.22 * (d.gmv + d.refund_gmv - d.discount) + d.delivery_fee)
         - SUM(d.rider_cost_per_order) - COUNT(*) * 7.0
         - CASE WHEN hour_band_4 = 'Night (00-03)' THEN MAX(sc.store_cost) ELSE 0.0 END) / COUNT(*),
        2
    ) AS cm_per_order_refund_adj,
    ROUND(
        (SUM(0.22 * (d.gmv - d.discount) + d.delivery_fee)
         - SUM(d.rider_cost_per_order) - COUNT(*) * 7.0
         - CASE WHEN hour_band_4 = 'Night (00-03)' THEN MAX(sc.store_cost) ELSE 0.0 END) / COUNT(*),
        2
    ) AS cm_per_order_unadj
FROM delivered_orders d
INNER JOIN sc_city sc ON d.city = sc.city
WHERE d.is_post_launch = TRUE
GROUP BY d.city, hour_band_4
ORDER BY d.city, hour_band_4;
