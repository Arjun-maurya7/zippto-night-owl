"""Cached, read-only data loaders and KPI calculators for local DuckDB & Streamlit Cloud.

Automatically uses the full local DuckDB warehouse when available, and falls back
cleanly to the strictly aggregated, zero-PII `data/dashboard/` snapshot on Streamlit Cloud.
"""

from __future__ import annotations

import json
from typing import Any, Dict, Tuple

import duckdb
import pandas as pd
import streamlit as st

from src import config

GROSS_MARGIN = config.GROSS_MARGIN_ON_GOODS
PKG_COST = config.PACKAGING_COST_PER_ORDER_INR
CLOUD_DIR = config.DATA_DIR / "dashboard"


def _has_local_db() -> bool:
    return config.DUCKDB_PATH.exists()


@st.cache_data(show_spinner=False)
def load_orders_enriched() -> pd.DataFrame:
    """Load post-launch delivered orders (local DuckDB) or aggregated cloud snapshot."""
    if _has_local_db():
        conn = duckdb.connect(str(config.DUCKDB_PATH), read_only=True)
        try:
            df = conn.execute(
                """
                SELECT
                    d.order_id,
                    d.customer_id,
                    d.store_id,
                    d.city,
                    d.order_date_ist,
                    d.week_num,
                    d.hour_ist,
                    CASE
                        WHEN d.hour_ist BETWEEN 0 AND 3 THEN 'Night (00-03)'
                        WHEN d.hour_ist BETWEEN 4 AND 5 THEN 'Early Morning (04-05)'
                        WHEN d.hour_ist BETWEEN 6 AND 21 THEN 'Day (06-21)'
                        ELSE 'Late Evening (22-23)'
                    END AS hour_band_4,
                    CASE WHEN d.is_night THEN 'Night' ELSE 'Day' END AS night_day,
                    d.is_night,
                    d.is_post_launch,
                    d.experiment_group,
                    COALESCE(d.promo_code, 'NONE') AS promo_code,
                    d.gmv,
                    d.discount,
                    d.refund_gmv,
                    d.has_refund,
                    d.delivery_fee,
                    d.rider_cost_per_order AS rider_cost,
                    d.is_on_time,
                    d.delivered_minutes,
                    d.promised_minutes,
                    CASE
                        WHEN d.is_post_launch AND d.is_night AND sn.delivered_night_orders > 0
                        THEN 2300.0 / sn.delivered_night_orders
                        ELSE 0.0
                    END AS store_cost_alloc
                FROM delivered_orders d
                LEFT JOIN store_nights_spine sn
                    ON d.is_post_launch = TRUE
                   AND d.is_night = TRUE
                   AND d.store_id = sn.store_id
                   AND d.order_date_ist = sn.night_date_ist
                WHERE d.is_post_launch = TRUE
                """
            ).fetchdf()
        finally:
            conn.close()
        df["orders"] = 1
        df["packaging_cost"] = PKG_COST
    else:
        df = pd.read_parquet(CLOUD_DIR / "agg_orders.parquet")

    df["net_gmv"] = df["gmv"] + df["refund_gmv"]
    df["net_revenue_adj"] = (
        GROSS_MARGIN * (df["gmv"] + df["refund_gmv"] - df["discount"]) + df["delivery_fee"]
    )
    df["cm_variable"] = df["net_revenue_adj"] - df["rider_cost"] - df["packaging_cost"]
    df["cm_loaded"] = df["cm_variable"] - df["store_cost_alloc"]
    return df


@st.cache_data(show_spinner=False)
def load_phase_artifacts() -> Dict[str, Any]:
    """Load pre-computed Phase 3, 4, and 5 JSON artifacts (local or cloud bundle)."""
    out: Dict[str, Any] = {}
    for key, fname in [
        ("phase3", "phase3_results.json"),
        ("phase4", "phase4_experiment_results.json"),
        ("phase5", "phase5_bonus_results.json"),
    ]:
        local_p = config.PROCESSED_DATA_DIR / fname
        cloud_p = CLOUD_DIR / fname
        p = local_p if local_p.exists() else cloud_p
        if p.exists():
            out[key] = json.loads(p.read_text(encoding="utf-8"))
    return out


def compute_kpis(df: pd.DataFrame) -> Dict[str, float]:
    """Compute all 10 required KPI cards on either order-level or aggregated DataFrame."""
    total_orders = int(df["orders"].sum()) if not df.empty else 0
    if total_orders == 0:
        return {
            "orders": 0,
            "gmv": 0.0,
            "net_gmv": 0.0,
            "aov": 0.0,
            "cm_total": 0.0,
            "cm_per_order": 0.0,
            "night_share_pct": 0.0,
            "night_repeat_rate_pct": 0.0,
            "on_time_pct": 0.0,
            "refund_rate_pct": 0.0,
        }

    gross_gmv = float(df["gmv"].sum())
    net_gmv = float(df["net_gmv"].sum())
    cm_total = float(df["cm_loaded"].sum())
    night_df = df.loc[df["is_night"]]
    night_orders = int(night_df["orders"].sum())
    night_share_pct = 100.0 * night_orders / total_orders

    if "customer_id" in night_df.columns and len(night_df) > 0:
        vc = night_df["customer_id"].value_counts()
        night_repeat_rate_pct = 100.0 * float((vc >= 2).sum()) / len(vc)
    else:
        # Cloud fallback uses validated baseline Q8 repeat rate
        artifacts = load_phase_artifacts()
        p3 = artifacts.get("phase3", {})
        q8_list = p3.get("questions", {}).get("Q8", [])
        night_repeat_rate_pct = float(q8_list[0]["night_repeat_rate_pct"]) if (q8_list and night_orders > 0) else 0.0

    on_time_orders = float((df["is_on_time"].astype(float) * df["orders"]).sum())
    refund_abs = float(df["refund_gmv"].abs().sum())
    return {
        "orders": total_orders,
        "gmv": gross_gmv,
        "net_gmv": net_gmv,
        "aov": gross_gmv / total_orders,
        "cm_total": cm_total,
        "cm_per_order": cm_total / total_orders,
        "night_share_pct": night_share_pct,
        "night_repeat_rate_pct": night_repeat_rate_pct,
        "on_time_pct": 100.0 * on_time_orders / total_orders,
        "refund_rate_pct": (100.0 * refund_abs / gross_gmv) if gross_gmv > 0 else 0.0,
    }


def apply_filters(
    df: pd.DataFrame,
    cities: list[str],
    hour_bands: list[str],
    weeks: Tuple[int, int],
    night_day: list[str],
    exp_groups: list[str],
) -> pd.DataFrame:
    """Filter post-launch delivered orders consistently across all 5 sidebar controls."""
    mask = (
        df["city"].isin(cities)
        & df["hour_band_4"].isin(hour_bands)
        & df["week_num"].between(weeks[0], weeks[1])
        & df["night_day"].isin(night_day)
        & df["experiment_group"].isin(exp_groups)
    )
    return df.loc[mask]
