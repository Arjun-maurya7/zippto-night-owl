"""Phase 2 automated tests for ETL cleaning rules, DuckDB warehouse, and immutability."""

from __future__ import annotations

import json
import duckdb
import pandas as pd
import pytest

from src import config
from src.clean import (
    compute_file_sha256,
    normalize_cities,
    normalize_timestamps,
    remove_cross_system_duplicates,
    remove_exact_duplicates,
    separate_test_orders,
)

# Independently verified Phase 0 baseline SHA-256 hashes (raw files must remain untouched)
PHASE0_RAW_SHA256 = {
    "orders": "EDC4F4FE34450A0651FDC2E34A60A2ACA5D440C7DE36E5461391F58B191B643A",
    "customers": "27F8A912C85715843D158BA13D9FD1BFF4F69C5DE262E88B216A5DA3DA02323A",
    "experiment_assignment": "93F293DE82D980D78F0D2A9793A25604DB3C3939819BA5575467C3433E50A721",
    "riders": "08F1467AD0AE74EBE0B993A83B5646BADDE1343A4DBF73BBF1AF531F36F2BFA9",
    "stores": "1CB786716E2D85A68EEFA7F1B2AF90DF827F821B33F6DBE6423703759534ADFC",
    "cost_sheet": "FC6EDD8559A59E517C8D1DB386A632F9E3E6B2519B9C3C671A541EBE90A920E7",
    "cost_rider_by_hour": "4F8BA6517B8B0EE5B9C973FD2251528237CC6DE68F49CCD79A35F2B010EC9340",
}


@pytest.fixture(scope="module")
def db_conn():
    assert config.DUCKDB_PATH.exists(), f"DuckDB warehouse missing at {config.DUCKDB_PATH}"
    conn = duckdb.connect(str(config.DUCKDB_PATH), read_only=True)
    yield conn
    conn.close()


@pytest.fixture(scope="module")
def audit_summary():
    p = config.PROCESSED_DATA_DIR / "phase2_audit_summary.json"
    assert p.exists(), f"Audit summary missing at {p}"
    with p.open("r", encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Unit tests on synthetic edge cases
# ---------------------------------------------------------------------------


def _sample_row(**overrides):
    base = {
        "order_id": "O9000001",
        "customer_id": "C000001",
        "store_id": "SBEN00",
        "rider_id": "RBEN000",
        "city": "Bengaluru",
        "created_at": "2026-09-28 00:15:00",
        "source_system": "app",
        "status": "DELIVERED",
        "gmv": 500.0,
        "discount": 0.0,
        "delivery_fee": 25.0,
        "promo_code": None,
        "promised_minutes": 15,
        "delivered_minutes": 12.0,
        "is_test": False,
    }
    base.update(overrides)
    return base


def test_exact_duplicate_removal_unit():
    df = pd.DataFrame([_sample_row(), _sample_row(), _sample_row(order_id="O9000002")])
    deduped, removed = remove_exact_duplicates(df)
    assert len(deduped) == 2
    assert len(removed) == 1
    assert removed.iloc[0]["order_id"] == "O9000001"


def test_cross_system_duplicate_prefers_app_unit():
    # 2026-09-27T18:45:00Z == 2026-09-28 00:15:00 IST
    legacy = _sample_row(
        created_at="2026-09-27T18:45:00Z",
        source_system="legacy_pos",
        city="Bengaluru",
    )
    app_row = _sample_row(
        created_at="2026-09-28 00:15:00",
        source_system="app",
        city="BLR",
    )
    df = pd.DataFrame([legacy, app_row])
    df, _ = normalize_timestamps(df)
    df, _ = normalize_cities(df)
    canonical, removed, stats = remove_cross_system_duplicates(df)
    assert len(canonical) == 1
    assert len(removed) == 1
    assert canonical.iloc[0]["source_system"] == "app"
    assert canonical.iloc[0]["city_clean"] == "Bengaluru"
    assert removed.iloc[0]["source_system"] == "legacy_pos"
    assert stats["kept_app_over_legacy_pairs"] == 1


def test_utc_to_ist_and_boundaries_unit():
    rows = [
        # Pre-launch UTC that becomes post-launch NIGHT in IST (2026-09-28 00:00:00 IST)
        _sample_row(order_id="O1", created_at="2026-09-27T18:30:00Z", source_system="legacy_pos"),
        # 1 second before launch in IST
        _sample_row(order_id="O2", created_at="2026-09-27T18:29:59Z", source_system="legacy_pos"),
        # Exact end of night window: 04:00:00 IST is DAY
        _sample_row(order_id="O3", created_at="2026-09-28 04:00:00", source_system="app"),
        # Last second of night window: 03:59:59 IST is NIGHT
        _sample_row(order_id="O4", created_at="2026-09-28 03:59:59", source_system="app"),
    ]
    norm, stats = normalize_timestamps(pd.DataFrame(rows))
    by_id = norm.set_index("order_id")

    assert bool(by_id.loc["O1", "is_post_launch"]) is True
    assert bool(by_id.loc["O1", "is_night"]) is True
    assert by_id.loc["O1", "hour_ist"] == 0

    assert bool(by_id.loc["O2", "is_post_launch"]) is False
    assert bool(by_id.loc["O2", "is_night"]) is False

    assert bool(by_id.loc["O3", "is_post_launch"]) is True
    assert bool(by_id.loc["O3", "is_night"]) is False
    assert by_id.loc["O3", "hour_band"] == "day"

    assert bool(by_id.loc["O4", "is_post_launch"]) is True
    assert bool(by_id.loc["O4", "is_night"]) is True
    assert by_id.loc["O4", "hour_band"] == "night"

    assert stats["utc_stamped_rows"] == 2
    assert stats["ist_naive_rows"] == 2
    assert stats["utc_shifted_pre_to_post_launch"] == 1


def test_city_mapping_unit():
    df = pd.DataFrame(
        [
            {"city": "BLR"},
            {"city": "Bangalore"},
            {"city": "Bombay"},
            {"city": "Gurgaon"},
            {"city": "Hyd"},
            {"city": "  bengaluru "},
        ]
    )
    out, stats = normalize_cities(df)
    assert out["city_clean"].tolist() == [
        "Bengaluru",
        "Bengaluru",
        "Mumbai",
        "Gurugram",
        "Hyderabad",
        "Bengaluru",
    ]
    assert stats["unmapped_city_rows"] == 0


def test_test_order_exclusion_unit():
    df = pd.DataFrame(
        [
            _sample_row(order_id="O1", is_test=False, customer_id="C000001"),
            _sample_row(order_id="O2", is_test=True, customer_id="C_TEST_QA"),
        ]
    )
    clean, quarantined, stats = separate_test_orders(df)
    assert len(clean) == 1
    assert len(quarantined) == 1
    assert clean.iloc[0]["order_id"] == "O1"
    assert quarantined.iloc[0]["order_id"] == "O2"
    assert stats["overlap_rows"] == 1


# ---------------------------------------------------------------------------
# Warehouse integrity & Phase 0 reconciliation tests
# ---------------------------------------------------------------------------


def test_raw_data_immutability():
    for name, expected_hash in PHASE0_RAW_SHA256.items():
        actual_hash = compute_file_sha256(config.RAW_FILES[name])
        assert actual_hash == expected_hash, f"Raw file '{name}' hash changed!"


def test_duckdb_required_tables_exist(db_conn):
    tables = {
        r[0]
        for r in db_conn.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'"
        ).fetchall()
    }
    required = {
        "raw_orders_audit",
        "canonical_orders",
        "delivered_orders",
        "refunds_clean",
        "customers_clean",
        "stores_clean",
        "riders_clean",
        "experiment_assignment_clean",
        "quarantine_test_orders",
        "cancelled_orders",
        "store_nights_spine",
        "data_quality_audit",
    }
    assert required.issubset(tables)


def test_phase0_reconciliation_counts(db_conn, audit_summary):
    assert audit_summary["raw_row_count"] == 340_249
    assert audit_summary["raw_utc_rows"] == 102_224
    assert audit_summary["exact_duplicates_removed"] == 1_133
    assert audit_summary["cross_system_duplicates"]["cross_system_rows_removed"] == 2_569
    assert audit_summary["total_duplicates_removed"] == 3_702
    assert audit_summary["raw_test_rows"] == 917
    assert audit_summary["test_orders"]["quarantined_test_rows"] == 900

    # Exact DuckDB reconciliation equation
    raw_n = db_conn.execute("SELECT COUNT(*) FROM raw_orders_audit").fetchall()[0][0]
    canon_n = db_conn.execute("SELECT COUNT(*) FROM canonical_orders").fetchall()[0][0]
    deliv_n = db_conn.execute("SELECT COUNT(*) FROM delivered_orders").fetchall()[0][0]
    ref_n = db_conn.execute("SELECT COUNT(*) FROM refunds_clean").fetchall()[0][0]
    canc_n = db_conn.execute("SELECT COUNT(*) FROM cancelled_orders").fetchall()[0][0]
    test_n = db_conn.execute("SELECT COUNT(*) FROM quarantine_test_orders").fetchall()[0][0]

    assert raw_n == 340_249
    assert canon_n == raw_n - 3_702 == 336_547
    assert deliv_n + ref_n + canc_n + test_n == canon_n
    assert deliv_n == 316_981
    assert ref_n == 10_005
    assert canc_n == 8_661
    assert test_n == 900


def test_delivered_orders_cleanliness(db_conn):
    bad_status = db_conn.execute(
        "SELECT COUNT(*) FROM delivered_orders WHERE status != 'DELIVERED'"
    ).fetchall()[0][0]
    test_rows = db_conn.execute(
        "SELECT COUNT(*) FROM delivered_orders WHERE is_test = TRUE OR customer_id = 'C_TEST_QA'"
    ).fetchall()[0][0]
    dup_oids = db_conn.execute(
        "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM delivered_orders"
    ).fetchall()[0][0]
    bad_cities = db_conn.execute(
        "SELECT COUNT(*) FROM delivered_orders WHERE city NOT IN ('Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad')"
    ).fetchall()[0][0]
    null_ts = db_conn.execute(
        "SELECT COUNT(*) FROM delivered_orders WHERE order_timestamp_ist IS NULL"
    ).fetchall()[0][0]
    bad_night_logic = db_conn.execute(
        "SELECT COUNT(*) FROM delivered_orders WHERE is_night != (hour_ist IN (0, 1, 2, 3))"
    ).fetchall()[0][0]

    assert bad_status == 0
    assert test_rows == 0
    assert dup_oids == 0
    assert bad_cities == 0
    assert null_ts == 0
    assert bad_night_logic == 0


def test_refund_integrity(db_conn):
    dup_refs = db_conn.execute(
        "SELECT COUNT(*) - COUNT(DISTINCT refund_order_id) FROM refunds_clean"
    ).fetchall()[0][0]
    non_neg_gmv = db_conn.execute(
        "SELECT COUNT(*) FROM refunds_clean WHERE refund_gmv >= 0"
    ).fetchall()[0][0]
    orphans = db_conn.execute(
        """
        SELECT COUNT(*) FROM refunds_clean r
        LEFT JOIN delivered_orders d ON r.original_order_id = d.order_id
        WHERE d.order_id IS NULL
        """
    ).fetchall()[0][0]
    linked_cancelled = db_conn.execute(
        """
        SELECT COUNT(*) FROM refunds_clean r
        INNER JOIN cancelled_orders c ON r.original_order_id = c.order_id
        """
    ).fetchall()[0][0]
    linked_test = db_conn.execute(
        """
        SELECT COUNT(*) FROM refunds_clean r
        INNER JOIN quarantine_test_orders t ON r.original_order_id = t.order_id
        """
    ).fetchall()[0][0]

    assert dup_refs == 0
    assert non_neg_gmv == 0
    assert orphans == 0
    assert linked_cancelled == 0
    assert linked_test == 0


def test_store_nights_spine_complete(db_conn):
    total_sn, zero_sn = db_conn.execute(
        "SELECT COUNT(*), SUM(CASE WHEN delivered_night_orders = 0 THEN 1 ELSE 0 END) FROM store_nights_spine"
    ).fetchall()[0]
    assert total_sn == 896
    assert zero_sn == 0
