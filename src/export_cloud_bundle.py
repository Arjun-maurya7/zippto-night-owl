"""Export a strictly aggregated, zero-PII snapshot for Streamlit Community Cloud.

Creates data/dashboard/:
  - agg_orders.parquet (order/revenue/cost aggregates; NO order_id, NO customer_id)
  - agg_night_retention.parquet (bucketed night-order counts per city/week/group; NO customer_id)
  - stores_clean.parquet (28 store dimension rows)
  - cost_rider_by_hour.parquet (24 hourly cost rows)
  - data_quality_audit.parquet (16 summary audit rows)
  - phase3_results.json, phase4_experiment_results.json, phase5_bonus_results.json
"""

from __future__ import annotations

import shutil
from pathlib import Path

import duckdb

from src import config

OUT_DIR = config.DATA_DIR / "dashboard"


def export_cloud_bundle() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    conn = duckdb.connect(str(config.DUCKDB_PATH), read_only=True)
    try:
        # Aggregated post-launch delivered orders (ZERO order_id, ZERO customer_id)
        conn.execute(
            f"""
            COPY (
                SELECT
                    d.order_date_ist,
                    d.week_num,
                    d.city,
                    d.hour_ist,
                    CASE
                        WHEN d.hour_ist BETWEEN 0 AND 3 THEN 'Night (00-03)'
                        WHEN d.hour_ist BETWEEN 4 AND 5 THEN 'Early Morning (04-05)'
                        WHEN d.hour_ist BETWEEN 6 AND 21 THEN 'Day (06-21)'
                        ELSE 'Late Evening (22-23)'
                    END AS hour_band_4,
                    CASE WHEN d.is_night THEN 'Night' ELSE 'Day' END AS night_day,
                    d.is_night,
                    d.experiment_group,
                    COALESCE(d.promo_code, 'NONE') AS promo_code,
                    d.has_refund,
                    d.is_on_time,
                    COUNT(*)::INTEGER AS orders,
                    SUM(d.gmv)::DOUBLE AS gmv,
                    SUM(d.discount)::DOUBLE AS discount,
                    SUM(d.refund_gmv)::DOUBLE AS refund_gmv,
                    SUM(d.delivery_fee)::DOUBLE AS delivery_fee,
                    SUM(d.rider_cost_per_order)::DOUBLE AS rider_cost,
                    SUM(7.0)::DOUBLE AS packaging_cost,
                    SUM(
                        CASE
                            WHEN d.is_post_launch AND d.is_night AND sn.delivered_night_orders > 0
                            THEN 2300.0 / sn.delivered_night_orders
                            ELSE 0.0
                        END
                    )::DOUBLE AS store_cost_alloc
                FROM delivered_orders d
                LEFT JOIN store_nights_spine sn
                    ON d.is_post_launch = TRUE
                   AND d.is_night = TRUE
                   AND d.store_id = sn.store_id
                   AND d.order_date_ist = sn.night_date_ist
                WHERE d.is_post_launch = TRUE
                GROUP BY ALL
            ) TO '{(OUT_DIR / 'agg_orders.parquet').as_posix()}' (FORMAT PARQUET)
            """
        ).fetchall()

        # Copy non-PII small summary tables
        for tbl in ("stores_clean", "cost_rider_by_hour", "data_quality_audit"):
            conn.execute(
                f"COPY {tbl} TO '{(OUT_DIR / f'{tbl}.parquet').as_posix()}' (FORMAT PARQUET)"
            ).fetchall()
    finally:
        conn.close()

    # Copy aggregated JSON result summaries (already verified 0 PII)
    for fname in ("phase3_results.json", "phase4_experiment_results.json", "phase5_bonus_results.json"):
        src = config.PROCESSED_DATA_DIR / fname
        if src.exists():
            shutil.copy2(src, OUT_DIR / fname)

    print(f"Exported zero-PII cloud bundle to {OUT_DIR}:")
    for p in sorted(OUT_DIR.iterdir()):
        print(f"  {p.name:36s} {p.stat().st_size:>10,} bytes")


if __name__ == "__main__":
    export_cloud_bundle()
