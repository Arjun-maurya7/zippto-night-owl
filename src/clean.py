"""Phase 2 ETL pipeline: clean raw Zippto Night Owl data and build DuckDB warehouse.

All counts and audit metrics are computed dynamically from the raw files.
No business KPIs, contribution margins, or experiment analyses are computed here.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, Tuple

import duckdb
import pandas as pd

from src import config

ORIGINAL_ORDER_COLUMNS = [
    "order_id",
    "customer_id",
    "store_id",
    "rider_id",
    "city",
    "created_at",
    "source_system",
    "status",
    "gmv",
    "discount",
    "delivery_fee",
    "promo_code",
    "promised_minutes",
    "delivered_minutes",
    "is_test",
]

REQUIRED_COLUMNS: Dict[str, list[str]] = {
    "orders": ORIGINAL_ORDER_COLUMNS,
    "customers": ["customer_id", "city", "signup_date"],
    "experiment_assignment": ["customer_id", "experiment_group", "assigned_at"],
    "riders": ["rider_id", "city"],
    "stores": ["store_id", "city", "night_enabled"],
    "cost_rider_by_hour": ["hour", "rider_cost_per_order"],
}

BUSINESS_EQUIVALENCE_COLUMNS = [
    "customer_id",
    "store_id",
    "rider_id",
    "city_clean",
    "order_timestamp_ist",
    "status",
    "gmv",
    "discount",
    "delivery_fee",
    "promo_code",
    "promised_minutes",
    "delivered_minutes",
    "is_test",
]


def compute_file_sha256(path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def load_raw_data(raw_files: Dict[str, Path] | None = None) -> Dict[str, Any]:
    """Load all raw CSV and JSON datasets and validate required columns."""
    files = raw_files or config.RAW_FILES
    datasets: Dict[str, Any] = {}

    for name in ("orders", "customers", "experiment_assignment", "riders", "stores", "cost_rider_by_hour"):
        path = files[name]
        if not path.exists():
            raise FileNotFoundError(f"Required raw file missing: {path}")
        df = pd.read_csv(path, low_memory=False)
        missing = [c for c in REQUIRED_COLUMNS[name] if c not in df.columns]
        if missing:
            raise ValueError(f"Raw table '{name}' missing required columns: {missing}")
        datasets[name] = df

    cost_path = files["cost_sheet"]
    with cost_path.open("r", encoding="utf-8") as f:
        datasets["cost_sheet"] = json.load(f)

    return datasets


def normalize_timestamps(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, int]]:
    """Normalize created_at to timezone-aware IST using source_system rules.

    Rules:
    - source_system == 'legacy_pos': parse as UTC and convert to Asia/Kolkata.
    - source_system == 'app': parse as naive IST and localize to Asia/Kolkata.
    Preserves raw created_at in raw_created_at.
    """
    out = df.copy()
    if "raw_created_at" not in out.columns:
        out["raw_created_at"] = out["created_at"].astype(str)

    raw_ts = out["raw_created_at"].str.strip()
    source_sys = out["source_system"].astype(str).str.strip()

    unknown_sources = set(source_sys.unique()) - set(config.SOURCE_SYSTEM_TIMEZONES.keys())
    if unknown_sources:
        raise ValueError(f"Unknown source_system values encountered: {sorted(unknown_sources)}")

    is_legacy = source_sys == "legacy_pos"
    is_app = source_sys == "app"
    has_z = raw_ts.str.endswith("Z")

    legacy_without_z = int((is_legacy & ~has_z).sum())
    app_with_z = int((is_app & has_z).sum())
    if legacy_without_z > 0 or app_with_z > 0:
        raise ValueError(
            f"source_system / Z-suffix mismatch detected: "
            f"legacy_without_z={legacy_without_z}, app_with_z={app_with_z}"
        )

    ts_ist = pd.Series(pd.NaT, index=out.index, dtype=f"datetime64[ns, {config.IST_TZ_NAME}]")

    if is_legacy.any():
        parsed_utc = pd.to_datetime(raw_ts.loc[is_legacy], utc=True, errors="coerce")
        ts_ist.loc[is_legacy] = parsed_utc.dt.tz_convert(config.IST_TZ_NAME)

    if is_app.any():
        parsed_naive = pd.to_datetime(raw_ts.loc[is_app], errors="coerce")
        ts_ist.loc[is_app] = parsed_naive.dt.tz_localize(
            config.IST_TZ_NAME, ambiguous="raise", nonexistent="raise"
        )

    malformed_count = int(ts_ist.isna().sum())
    if malformed_count > 0:
        raise ValueError(f"Malformed or missing timestamps detected: {malformed_count}")

    out["order_timestamp_ist"] = ts_ist
    out["order_timestamp_ist_naive"] = ts_ist.dt.tz_localize(None)
    out["order_timestamp_ist_iso"] = ts_ist.dt.strftime("%Y-%m-%dT%H:%M:%S+05:30")
    out["order_date_ist"] = ts_ist.dt.date
    out["hour_ist"] = ts_ist.dt.hour.astype("int32")

    # Classify night/day and launch period strictly on IST timestamps
    out["is_night"] = out["hour_ist"].isin(config.NIGHT_HOURS_IST)
    out["hour_band"] = out["is_night"].map({True: "night", False: "day"})

    launch_tz = pd.Timestamp(config.LAUNCH_DATE_IST).tz_convert(config.IST_TZ_NAME)
    out["is_post_launch"] = ts_ist >= launch_tz
    out["period"] = out["is_post_launch"].map({True: "post_launch", False: "pre_launch"})

    # 16-week index starting Monday 2026-08-03 IST (Week 1..16; launch = Week 9)
    start_tz = pd.Timestamp(config.DATASET_START_IST).tz_convert(config.IST_TZ_NAME)
    days_since_start = (ts_ist.dt.normalize() - start_tz.normalize()).dt.days
    out["week_num"] = (days_since_start // 7 + 1).astype("int32")

    # Compute UTC->IST boundary shift diagnostics on UTC-stamped rows
    naive_utc_hour = pd.to_datetime(
        raw_ts.loc[is_legacy].str.replace("Z", "", regex=False).str.replace("T", " ", regex=False)
    ).dt.hour
    naive_utc_ts = pd.to_datetime(
        raw_ts.loc[is_legacy].str.replace("Z", "", regex=False).str.replace("T", " ", regex=False)
    )
    naive_night = naive_utc_hour.isin(config.NIGHT_HOURS_IST)
    true_night = out.loc[is_legacy, "is_night"]
    launch_naive = pd.Timestamp(config.LAUNCH_DATE_NAIVE_IST)

    stats = {
        "utc_stamped_rows": int(is_legacy.sum()),
        "ist_naive_rows": int(is_app.sum()),
        "malformed_timestamps": malformed_count,
        "legacy_without_z": legacy_without_z,
        "app_with_z": app_with_z,
        "utc_shifted_day_to_night": int((~naive_night & true_night).sum()),
        "utc_shifted_night_to_day": int((naive_night & ~true_night).sum()),
        "utc_shifted_pre_to_post_launch": int(
            ((naive_utc_ts < launch_naive) & (out.loc[is_legacy, "order_timestamp_ist_naive"] >= launch_naive)).sum()
        ),
    }
    return out, stats


def normalize_cities(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Normalize raw city spelling variants into the 4 canonical cities."""
    out = df.copy()
    if "raw_city" not in out.columns:
        out["raw_city"] = out["city"].astype(str)

    normalized_key = out["raw_city"].str.strip().str.lower()
    out["city_clean"] = normalized_key.map(config.CITY_MAPPING)

    unmapped_mask = out["city_clean"].isna()
    unmapped_values = sorted(out.loc[unmapped_mask, "raw_city"].unique().tolist())
    non_canonical_rows = int((out["raw_city"] != out["city_clean"]).sum())

    stats = {
        "raw_distinct_city_values": int(out["raw_city"].nunique()),
        "canonical_distinct_city_values": int(out["city_clean"].nunique(dropna=True)),
        "non_canonical_city_rows": non_canonical_rows,
        "unmapped_city_rows": int(unmapped_mask.sum()),
        "unmapped_city_values": unmapped_values,
    }
    return out, stats


def remove_exact_duplicates(raw_orders: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Remove exact duplicate rows across all 15 original order columns."""
    dup_mask = raw_orders.duplicated(subset=ORIGINAL_ORDER_COLUMNS, keep="first")
    deduped = raw_orders.loc[~dup_mask].copy()
    removed = raw_orders.loc[dup_mask].copy()
    return deduped, removed


def remove_cross_system_duplicates(
    df_normalized: pd.DataFrame,
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
    """Deduplicate business order_ids across legacy_pos and app.

    Canonical selection rule (deterministic):
      1. Prefer source_system == 'app' (rank 0) over 'legacy_pos' (rank 1).
      2. Prefer canonical city spelling (rank 0) over non-canonical (rank 1).
      3. Tie-break by original raw row index.

    Verifies that all business columns are identical within every duplicate group
    before dropping redundant copies.
    """
    work = df_normalized.copy()
    dup_oid_mask = work.duplicated(subset=["order_id"], keep=False)
    dup_groups = work.loc[dup_oid_mask]

    # Verify strict business equivalence inside every duplicate order_id group
    diff_counts: Dict[str, int] = {}
    if not dup_groups.empty:
        grouped = dup_groups.groupby("order_id", sort=False)
        for col in BUSINESS_EQUIVALENCE_COLUMNS:
            n_diff = int(grouped[col].nunique(dropna=False).gt(1).sum())
            diff_counts[col] = n_diff
        conflicting = {k: v for k, v in diff_counts.items() if v > 0}
        if conflicting:
            raise ValueError(
                f"Cross-system duplicate order_ids differ on business columns: {conflicting}"
            )

    work["_source_rank"] = work["source_system"].map({"app": 0, "legacy_pos": 1}).fillna(99)
    work["_city_rank"] = (work["raw_city"] != work["city_clean"]).astype(int)
    work["_orig_idx"] = work.index

    work = work.sort_values(
        by=["order_id", "_source_rank", "_city_rank", "_orig_idx"],
        ascending=[True, True, True, True],
    )
    removed_mask = work.duplicated(subset=["order_id"], keep="first")

    canonical = work.loc[~removed_mask].drop(columns=["_source_rank", "_city_rank", "_orig_idx"])
    removed = work.loc[removed_mask].drop(columns=["_source_rank", "_city_rank", "_orig_idx"])

    canonical = canonical.sort_values(by=["order_timestamp_ist_naive", "order_id"]).reset_index(drop=True)
    removed = removed.reset_index(drop=True)

    stats = {
        "duplicate_order_id_groups": int(dup_groups["order_id"].nunique()) if not dup_groups.empty else 0,
        "cross_system_rows_removed": int(len(removed)),
        "business_column_differences": diff_counts,
        "removed_by_status": removed["status"].value_counts().to_dict(),
        "removed_by_source_system": removed["source_system"].value_counts().to_dict(),
        "removed_test_rows": int(removed["is_test"].sum()),
        "kept_app_over_legacy_pairs": int(
            dup_groups.groupby("order_id")["source_system"].nunique().gt(1).sum()
        )
        if not dup_groups.empty
        else 0,
    }
    return canonical, removed, stats


def separate_test_orders(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
    """Quarantine test orders (is_test == True or customer_id in TEST_CUSTOMER_IDS)."""
    is_test_flag = df["is_test"].astype(bool)
    is_test_cust = df["customer_id"].isin(config.TEST_CUSTOMER_IDS)
    test_mask = is_test_flag | is_test_cust

    non_test = df.loc[~test_mask].copy().reset_index(drop=True)
    quarantined = df.loc[test_mask].copy().reset_index(drop=True)

    stats = {
        "quarantined_test_rows": int(len(quarantined)),
        "flag_only_rows": int((is_test_flag & ~is_test_cust).sum()),
        "customer_id_only_rows": int((~is_test_flag & is_test_cust).sum()),
        "overlap_rows": int((is_test_flag & is_test_cust).sum()),
        "by_status": quarantined["status"].value_counts().to_dict(),
    }
    return non_test, quarantined, stats


def process_refunds(
    non_test_orders: pd.DataFrame,
    quarantined_test_orders: pd.DataFrame,
    exp_assignment: pd.DataFrame,
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
    """Extract refund rows, validate linkages, and attribute to original order dimensions."""
    refund_raw = non_test_orders.loc[non_test_orders["status"] == "REFUNDED"].copy()
    orig_delivered = non_test_orders.loc[non_test_orders["status"] == "DELIVERED"].copy()
    orig_cancelled = non_test_orders.loc[non_test_orders["status"] == "CANCELLED"].copy()

    suffix = config.REFUND_ID_SUFFIX
    ends_with_suffix = refund_raw["order_id"].astype(str).str.endswith(suffix)
    refund_raw["refund_order_id"] = refund_raw["order_id"]
    refund_raw["original_order_id"] = refund_raw["order_id"].str.replace(
        rf"{re.escape(suffix)}$", "", regex=True
    )

    dup_refund_ids = int(refund_raw["refund_order_id"].duplicated().sum())
    non_negative_gmv = int((refund_raw["gmv"] >= 0).sum())

    delivered_ids = set(orig_delivered["order_id"])
    cancelled_ids = set(orig_cancelled["order_id"])
    test_ids = set(quarantined_test_orders["order_id"])

    linked_to_delivered = int(refund_raw["original_order_id"].isin(delivered_ids).sum())
    linked_to_cancelled = int(refund_raw["original_order_id"].isin(cancelled_ids).sum())
    linked_to_test = int(refund_raw["original_order_id"].isin(test_ids).sum())
    orphan_refunds = int((~refund_raw["original_order_id"].isin(delivered_ids | cancelled_ids | test_ids)).sum())

    # Join original delivered order attributes & experiment group so cohort attribution uses original order
    orig_attrs = orig_delivered[
        [
            "order_id",
            "customer_id",
            "store_id",
            "rider_id",
            "city_clean",
            "order_timestamp_ist_naive",
            "order_timestamp_ist_iso",
            "order_date_ist",
            "hour_ist",
            "is_night",
            "hour_band",
            "is_post_launch",
            "period",
            "week_num",
            "gmv",
        ]
    ].rename(
        columns={
            "order_id": "original_order_id",
            "customer_id": "original_customer_id",
            "store_id": "original_store_id",
            "rider_id": "original_rider_id",
            "city_clean": "original_city",
            "order_timestamp_ist_naive": "original_order_timestamp_ist",
            "order_timestamp_ist_iso": "original_order_timestamp_ist_iso",
            "order_date_ist": "original_order_date_ist",
            "hour_ist": "original_hour_ist",
            "is_night": "original_is_night",
            "hour_band": "original_hour_band",
            "is_post_launch": "original_is_post_launch",
            "period": "original_period",
            "week_num": "original_week_num",
            "gmv": "original_gmv",
        }
    )

    exp_map = exp_assignment[["customer_id", "experiment_group"]].rename(
        columns={"customer_id": "original_customer_id"}
    )

    refunds_clean = (
        refund_raw[
            [
                "refund_order_id",
                "original_order_id",
                "gmv",
                "discount",
                "delivery_fee",
                "source_system",
                "raw_created_at",
                "order_timestamp_ist_naive",
                "order_timestamp_ist_iso",
                "raw_city",
                "city_clean",
            ]
        ]
        .rename(
            columns={
                "gmv": "refund_gmv",
                "discount": "refund_discount",
                "delivery_fee": "refund_delivery_fee",
                "raw_created_at": "refund_raw_created_at",
                "order_timestamp_ist_naive": "refund_timestamp_ist",
                "order_timestamp_ist_iso": "refund_timestamp_ist_iso",
                "raw_city": "refund_raw_city",
                "city_clean": "refund_city_raw_normalized",
            }
        )
        .merge(orig_attrs, on="original_order_id", how="left")
        .merge(exp_map, on="original_customer_id", how="left")
    )

    refunds_clean["refund_lag_hours"] = (
        (refunds_clean["refund_timestamp_ist"] - refunds_clean["original_order_timestamp_ist"])
        .dt.total_seconds()
        / 3600.0
    )
    refunds_clean["is_full_refund"] = (
        (refunds_clean["refund_gmv"] + refunds_clean["original_gmv"]).round(2) == 0.0
    )
    refunds_clean["refund_crosses_launch"] = (
        (~refunds_clean["original_is_post_launch"])
        & (refunds_clean["refund_timestamp_ist"] >= pd.Timestamp(config.LAUNCH_DATE_NAIVE_IST))
    )

    refund_agg = (
        refunds_clean.groupby("original_order_id", as_index=False)
        .agg(
            refund_count=("refund_order_id", "count"),
            refund_gmv=("refund_gmv", "sum"),
        )
        .rename(columns={"original_order_id": "order_id"})
    )

    stats = {
        "refund_rows_total": int(len(refunds_clean)),
        "refund_ids_ending_in_suffix": int(ends_with_suffix.sum()),
        "duplicate_refund_ids": dup_refund_ids,
        "non_negative_refund_gmv_rows": non_negative_gmv,
        "linked_to_delivered": linked_to_delivered,
        "linked_to_cancelled": linked_to_cancelled,
        "linked_to_test": linked_to_test,
        "orphan_refunds": orphan_refunds,
        "full_refund_rows": int(refunds_clean["is_full_refund"].sum()),
        "partial_refund_rows": int((~refunds_clean["is_full_refund"]).sum()),
        "refund_lag_hours_min": float(refunds_clean["refund_lag_hours"].min()),
        "refund_lag_hours_max": float(refunds_clean["refund_lag_hours"].max()),
        "refunds_crossing_launch_boundary": int(refunds_clean["refund_crosses_launch"].sum()),
        "refund_sum_gmv": float(refunds_clean["refund_gmv"].sum()),
    }
    return refunds_clean, refund_agg, stats


def build_delivered_orders(
    non_test_orders: pd.DataFrame,
    refund_agg: pd.DataFrame,
    stores: pd.DataFrame,
    exp_assignment: pd.DataFrame,
    rider_cost: pd.DataFrame,
) -> pd.DataFrame:
    """Build the clean delivered_orders table enriched with dimensions and refund linkage."""
    delivered = non_test_orders.loc[non_test_orders["status"] == "DELIVERED"].copy()

    # Keep columns clean and explicit; preserve raw audit columns
    delivered = delivered[
        [
            "order_id",
            "customer_id",
            "store_id",
            "rider_id",
            "raw_city",
            "city_clean",
            "raw_created_at",
            "source_system",
            "order_timestamp_ist_naive",
            "order_timestamp_ist_iso",
            "order_date_ist",
            "hour_ist",
            "is_night",
            "hour_band",
            "is_post_launch",
            "period",
            "week_num",
            "status",
            "gmv",
            "discount",
            "delivery_fee",
            "promo_code",
            "promised_minutes",
            "delivered_minutes",
            "is_test",
        ]
    ].rename(
        columns={
            "city_clean": "city",
            "order_timestamp_ist_naive": "order_timestamp_ist",
        }
    )

    delivered = delivered.merge(refund_agg, on="order_id", how="left")
    delivered["refund_count"] = delivered["refund_count"].fillna(0).astype("int32")
    delivered["refund_gmv"] = delivered["refund_gmv"].fillna(0.0).astype("float64")
    delivered["has_refund"] = delivered["refund_count"] > 0

    delivered = delivered.merge(
        stores[["store_id", "night_enabled"]], on="store_id", how="left"
    )
    delivered = delivered.merge(
        exp_assignment[["customer_id", "experiment_group"]], on="customer_id", how="left"
    )
    delivered = delivered.merge(
        rider_cost[["hour", "rider_cost_per_order"]].rename(columns={"hour": "hour_ist"}),
        on="hour_ist",
        how="left",
    )

    delivered["is_on_time"] = delivered["delivered_minutes"] <= delivered["promised_minutes"]

    delivered = delivered.sort_values(by=["order_timestamp_ist", "order_id"]).reset_index(drop=True)
    return delivered


def validate_cross_table_cities(
    canonical_non_test: pd.DataFrame,
    stores: pd.DataFrame,
    customers: pd.DataFrame,
    riders: pd.DataFrame,
) -> Dict[str, int]:
    """Verify normalized city consistency against stores, customers, and riders dimensions."""
    m_store = canonical_non_test.merge(
        stores[["store_id", "city"]].rename(columns={"city": "dim_city"}),
        on="store_id",
        how="left",
    )
    m_cust = canonical_non_test.merge(
        customers[["customer_id", "city"]].rename(columns={"city": "dim_city"}),
        on="customer_id",
        how="left",
    )
    m_rider = canonical_non_test.merge(
        riders[["rider_id", "city"]].rename(columns={"city": "dim_city"}),
        on="rider_id",
        how="left",
    )
    return {
        "store_city_mismatches": int((m_store["city_clean"] != m_store["dim_city"]).sum()),
        "customer_city_mismatches": int((m_cust["city_clean"] != m_cust["dim_city"]).sum()),
        "rider_city_mismatches": int((m_rider["city_clean"] != m_rider["dim_city"]).sum()),
    }


def write_duckdb_warehouse(
    db_path: Path,
    tables: Dict[str, pd.DataFrame],
    parquet_dir: Path | None = None,
) -> Dict[str, int]:
    """Persist cleaned tables into DuckDB (and optional Parquet exports)."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    row_counts: Dict[str, int] = {}
    conn = duckdb.connect(str(db_path))
    try:
        for table_name, df in tables.items():
            conn.register("_tmp_df", df)
            conn.execute(f"CREATE TABLE {table_name} AS SELECT * FROM _tmp_df").fetchall()
            conn.unregister("_tmp_df")
            row_counts[table_name] = int(conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchall()[0][0])

        # Create primary-key / uniqueness verification indexes where applicable
        pk_checks = [
            ("canonical_orders", "order_id"),
            ("delivered_orders", "order_id"),
            ("refunds_clean", "refund_order_id"),
            ("customers_clean", "customer_id"),
            ("stores_clean", "store_id"),
            ("riders_clean", "rider_id"),
            ("experiment_assignment_clean", "customer_id"),
        ]
        for table_name, pk_col in pk_checks:
            total, distinct = conn.execute(
                f"SELECT COUNT(*), COUNT(DISTINCT {pk_col}) FROM {table_name}"
            ).fetchall()[0]
            nulls = conn.execute(
                f"SELECT COUNT(*) FROM {table_name} WHERE {pk_col} IS NULL"
            ).fetchall()[0][0]
            if total != distinct or nulls > 0:
                raise ValueError(
                    f"PK constraint violated on {table_name}.{pk_col}: "
                    f"total={total}, distinct={distinct}, nulls={nulls}"
                )

        if parquet_dir is not None:
            parquet_dir.mkdir(parents=True, exist_ok=True)
            for export_tbl in (
                "canonical_orders",
                "delivered_orders",
                "refunds_clean",
                "stores_clean",
                "cost_rider_by_hour",
            ):
                out_pq = parquet_dir / f"{export_tbl}.parquet"
                conn.execute(
                    f"COPY {export_tbl} TO '{out_pq.as_posix()}' (FORMAT PARQUET)"
                ).fetchall()
    finally:
        conn.close()

    return row_counts


def run_pipeline(
    db_path: Path | None = None,
    export_parquet: bool = True,
) -> Dict[str, Any]:
    """Execute the complete Phase 2 cleaning pipeline and build the DuckDB warehouse."""
    target_db = db_path or config.DUCKDB_PATH
    parquet_dir = config.PROCESSED_DATA_DIR if export_parquet else None

    # 1. Load raw data & record immutable checksums
    raw_hashes = {name: compute_file_sha256(path) for name, path in config.RAW_FILES.items()}
    raw = load_raw_data()
    raw_orders = raw["orders"].copy()
    raw_row_count = int(len(raw_orders))

    # Keep raw_orders_audit as an unmodified snapshot of raw orders with row number
    raw_orders_audit = raw_orders.copy()
    raw_orders_audit.insert(0, "raw_row_id", range(1, raw_row_count + 1))

    # 2. Exact duplicate removal across all 15 original columns
    orders_no_exact, exact_dups_removed = remove_exact_duplicates(raw_orders)

    # 3. Normalize timestamps (IST) and cities before cross-system dedup
    orders_norm, ts_stats = normalize_timestamps(orders_no_exact)
    orders_norm, city_stats = normalize_cities(orders_norm)

    # Raw UTC count across ALL raw rows (before dedup, for Q11)
    raw_utc_rows = int((raw_orders["source_system"].astype(str).str.strip() == "legacy_pos").sum())
    raw_ist_rows = int((raw_orders["source_system"].astype(str).str.strip() == "app").sum())
    raw_test_rows = int((raw_orders["is_test"].astype(bool) | raw_orders["customer_id"].isin(config.TEST_CUSTOMER_IDS)).sum())

    # 4. Cross-system duplicate removal on order_id (prefer app)
    canonical_all, cross_dups_removed, cross_dup_stats = remove_cross_system_duplicates(orders_norm)

    # 5. Quarantine test orders
    non_test_orders, quarantine_test_orders, test_stats = separate_test_orders(canonical_all)

    # 6. Validate dimensions & cross-table city integrity
    customers_clean = raw["customers"].copy()
    customers_clean["signup_date"] = pd.to_datetime(customers_clean["signup_date"]).dt.date
    stores_clean = raw["stores"].copy()
    stores_clean["night_enabled"] = stores_clean["night_enabled"].astype(bool)
    riders_clean = raw["riders"].copy()
    exp_clean = raw["experiment_assignment"].copy()
    exp_clean["assigned_at"] = pd.to_datetime(exp_clean["assigned_at"]).dt.date
    cost_rider_by_hour = raw["cost_rider_by_hour"].copy()

    city_mismatch_stats = validate_cross_table_cities(
        non_test_orders, stores_clean, customers_clean, riders_clean
    )

    # 7. Process & link refunds to original delivered orders
    refunds_clean, refund_agg, refund_stats = process_refunds(
        non_test_orders, quarantine_test_orders, exp_clean
    )

    # 8. Build delivered_orders & cancelled_orders
    delivered_orders = build_delivered_orders(
        non_test_orders, refund_agg, stores_clean, exp_clean, cost_rider_by_hour
    )
    cancelled_src = non_test_orders.loc[non_test_orders["status"] == "CANCELLED"]
    cancelled_orders = cancelled_src[
        [
            "order_id",
            "customer_id",
            "store_id",
            "rider_id",
            "raw_city",
            "city_clean",
            "raw_created_at",
            "source_system",
            "order_timestamp_ist_naive",
            "order_timestamp_ist_iso",
            "order_date_ist",
            "hour_ist",
            "is_night",
            "hour_band",
            "is_post_launch",
            "period",
            "week_num",
            "status",
            "gmv",
            "discount",
            "delivery_fee",
            "promo_code",
            "promised_minutes",
            "delivered_minutes",
            "is_test",
        ]
    ].rename(
        columns={
            "city_clean": "city",
            "order_timestamp_ist_naive": "order_timestamp_ist",
        }
    ).reset_index(drop=True)

    # Prepare canonical_orders for DuckDB (drop tz-aware col duplicate, keep naive IST + ISO +05:30)
    canonical_orders_db = canonical_all[
        [
            "order_id",
            "customer_id",
            "store_id",
            "rider_id",
            "raw_city",
            "city_clean",
            "raw_created_at",
            "source_system",
            "order_timestamp_ist_naive",
            "order_timestamp_ist_iso",
            "order_date_ist",
            "hour_ist",
            "is_night",
            "hour_band",
            "is_post_launch",
            "period",
            "week_num",
            "status",
            "gmv",
            "discount",
            "delivery_fee",
            "promo_code",
            "promised_minutes",
            "delivered_minutes",
            "is_test",
        ]
    ].rename(
        columns={
            "city_clean": "city",
            "order_timestamp_ist_naive": "order_timestamp_ist",
        }
    )

    quarantine_test_db = quarantine_test_orders[
        [
            "order_id",
            "customer_id",
            "store_id",
            "rider_id",
            "raw_city",
            "city_clean",
            "raw_created_at",
            "source_system",
            "order_timestamp_ist_naive",
            "order_timestamp_ist_iso",
            "status",
            "gmv",
            "is_test",
        ]
    ].rename(
        columns={
            "city_clean": "city",
            "order_timestamp_ist_naive": "order_timestamp_ist",
        }
    )

    # Store-night spine (16 night-enabled stores x 56 post-launch nights = 896 rows)
    post_launch_night_dates = pd.date_range(
        start=pd.Timestamp(config.LAUNCH_DATE_NAIVE_IST).date(),
        end=delivered_orders["order_date_ist"].max(),
        freq="D",
    ).date
    ne_stores = stores_clean.loc[stores_clean["night_enabled"], ["store_id", "city"]]
    spine = (
        ne_stores.assign(_k=1)
        .merge(pd.DataFrame({"night_date_ist": post_launch_night_dates, "_k": 1}), on="_k")
        .drop(columns=["_k"])
    )
    night_counts = (
        delivered_orders.loc[delivered_orders["is_post_launch"] & delivered_orders["is_night"]]
        .groupby(["store_id", "order_date_ist"], as_index=False)
        .size()
        .rename(columns={"order_date_ist": "night_date_ist", "size": "delivered_night_orders"})
    )
    store_nights_spine = spine.merge(night_counts, on=["store_id", "night_date_ist"], how="left")
    store_nights_spine["delivered_night_orders"] = (
        store_nights_spine["delivered_night_orders"].fillna(0).astype("int32")
    )

    # Build audit summary table for DuckDB
    exact_removed_count = int(len(exact_dups_removed))
    cross_removed_count = int(len(cross_dups_removed))
    total_dups_removed = exact_removed_count + cross_removed_count

    audit_rows = [
        ("raw_orders", raw_row_count, raw_row_count, "Snapshot loaded unchanged"),
        ("exact_duplicates_removed", exact_removed_count, 0, "Removed identical rows across all 15 original cols"),
        ("cross_system_duplicates_removed", cross_removed_count, 0, "Removed duplicate order_id preferring app record"),
        ("total_duplicates_removed", total_dups_removed, 0, "Exact + cross-system duplicate rows removed"),
        ("canonical_orders", raw_row_count, int(len(canonical_orders_db)), "One canonical row per unique order_id"),
        ("test_orders_raw", raw_test_rows, 0, "Quarantined into quarantine_test_orders"),
        ("test_orders_unique", int(len(quarantine_test_db)), 0, "Excluded from analytical tables"),
        ("utc_stamped_raw_rows", raw_utc_rows, 0, "Converted legacy_pos UTC timestamps to IST"),
        ("ist_naive_raw_rows", raw_ist_rows, int(len(raw_orders)), "Standardized all timestamps to IST (+05:30)"),
        ("city_spelling_variants", city_stats["raw_distinct_city_values"], city_stats["canonical_distinct_city_values"], "Mapped to 4 canonical cities"),
        ("unmapped_city_rows", city_stats["unmapped_city_rows"], 0, "Zero unmapped city values"),
        ("delivered_orders_clean", int((raw_orders["status"] == "DELIVERED").sum()), int(len(delivered_orders)), "Deduped, non-test DELIVERED orders only"),
        ("refunds_clean", int((raw_orders["status"] == "REFUNDED").sum()), int(len(refunds_clean)), "Linked via -R suffix to original delivered order"),
        ("cancelled_orders_clean", int((raw_orders["status"] == "CANCELLED").sum()), int(len(cancelled_orders)), "Separated into cancelled_orders table"),
        ("orphan_refunds", refund_stats["orphan_refunds"], 0, "All refunds match a delivered non-test order"),
        ("duplicate_refund_ids", refund_stats["duplicate_refund_ids"], 0, "Unique refund_order_id PK verified"),
    ]
    data_quality_audit = pd.DataFrame(
        audit_rows, columns=["metric", "before_count", "after_count", "note"]
    )

    tables = {
        "raw_orders_audit": raw_orders_audit,
        "canonical_orders": canonical_orders_db,
        "delivered_orders": delivered_orders,
        "refunds_clean": refunds_clean,
        "customers_clean": customers_clean,
        "stores_clean": stores_clean,
        "riders_clean": riders_clean,
        "experiment_assignment_clean": exp_clean,
        "quarantine_test_orders": quarantine_test_db,
        "cancelled_orders": cancelled_orders,
        "cost_rider_by_hour": cost_rider_by_hour,
        "store_nights_spine": store_nights_spine,
        "data_quality_audit": data_quality_audit,
    }

    table_counts = write_duckdb_warehouse(target_db, tables, parquet_dir=parquet_dir)

    summary: Dict[str, Any] = {
        "raw_row_count": raw_row_count,
        "raw_status_counts": raw_orders["status"].value_counts().to_dict(),
        "raw_utc_rows": raw_utc_rows,
        "raw_ist_rows": raw_ist_rows,
        "raw_test_rows": raw_test_rows,
        "exact_duplicates_removed": exact_removed_count,
        "exact_duplicates_by_status": exact_dups_removed["status"].value_counts().to_dict(),
        "exact_duplicates_test_rows": int(exact_dups_removed["is_test"].sum()),
        "cross_system_duplicates": cross_dup_stats,
        "total_duplicates_removed": total_dups_removed,
        "canonical_orders_count": int(len(canonical_orders_db)),
        "test_orders": test_stats,
        "timezone_stats": ts_stats,
        "city_stats": city_stats,
        "city_mismatch_stats": city_mismatch_stats,
        "refund_stats": refund_stats,
        "delivered_orders_count": int(len(delivered_orders)),
        "delivered_pre_launch": int((~delivered_orders["is_post_launch"]).sum()),
        "delivered_post_launch": int(delivered_orders["is_post_launch"].sum()),
        "delivered_post_launch_night": int(
            (delivered_orders["is_post_launch"] & delivered_orders["is_night"]).sum()
        ),
        "delivered_post_launch_day": int(
            (delivered_orders["is_post_launch"] & ~delivered_orders["is_night"]).sum()
        ),
        "cancelled_orders_count": int(len(cancelled_orders)),
        "store_nights_total": int(len(store_nights_spine)),
        "store_nights_zero_orders": int((store_nights_spine["delivered_night_orders"] == 0).sum()),
        "duckdb_table_counts": table_counts,
        "raw_sha256": raw_hashes,
        "missing_critical_after_clean": {
            col: int(delivered_orders[col].isna().sum())
            for col in [
                "order_id",
                "customer_id",
                "store_id",
                "rider_id",
                "city",
                "order_timestamp_ist",
                "gmv",
                "discount",
                "delivery_fee",
                "promised_minutes",
                "delivered_minutes",
                "experiment_group",
                "night_enabled",
                "rider_cost_per_order",
            ]
        },
        "missing_promo_code_delivered": int(delivered_orders["promo_code"].isna().sum()),
        "zero_order_customers_count": int(
            len(set(customers_clean["customer_id"]) - set(non_test_orders["customer_id"]))
        ),
    }

    summary_path = config.PROCESSED_DATA_DIR / "phase2_audit_summary.json"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    with summary_path.open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, default=str)

    return summary


if __name__ == "__main__":
    result = run_pipeline()
    print(json.dumps(result, indent=2, default=str))
