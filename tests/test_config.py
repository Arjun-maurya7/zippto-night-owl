"""Initial Phase 1 verification tests for configuration and DuckDB connectivity."""

from datetime import datetime, time, timedelta

import duckdb

from src import config


def test_paths_exist():
    assert config.PROJECT_ROOT.exists()
    assert config.RAW_DATA_DIR.exists()
    assert config.PROCESSED_DATA_DIR.exists()
    assert config.SQL_DIR.exists()
    assert config.DOCS_DIR.exists()
    assert config.REPORTS_DIR.exists()
    for name, path in config.RAW_FILES.items():
        assert path.exists(), f"Missing raw file for '{name}': {path}"


def test_launch_date_and_night_boundaries():
    assert config.IST_TZ_NAME == "Asia/Kolkata"
    assert config.IST_OFFSET.utcoffset(None) == timedelta(hours=5, minutes=30)

    assert config.LAUNCH_DATE_IST == datetime(2026, 9, 28, 0, 0, 0, tzinfo=config.IST_OFFSET)
    assert config.LAUNCH_DATE_NAIVE_IST == datetime(2026, 9, 28, 0, 0, 0)

    assert config.NIGHT_START_TIME == time(0, 0, 0)
    assert config.NIGHT_END_TIME == time(4, 0, 0)
    assert config.NIGHT_HOURS_IST == (0, 1, 2, 3)

    assert config.POST_LAUNCH_NIGHTS == 56
    assert config.NIGHT_ENABLED_STORES == 16
    assert config.EXPECTED_STORE_NIGHTS == 896


def test_source_system_timezone_rules():
    assert config.SOURCE_SYSTEM_TIMEZONES == {
        "legacy_pos": "UTC",
        "app": "IST",
    }


def test_city_mapping_configuration():
    assert set(config.CANONICAL_CITIES) == {
        "Bengaluru",
        "Mumbai",
        "Gurugram",
        "Hyderabad",
    }
    assert set(config.CITY_MAPPING.values()) == set(config.CANONICAL_CITIES)
    assert config.CITY_MAPPING["bangalore"] == "Bengaluru"
    assert config.CITY_MAPPING["blr"] == "Bengaluru"
    assert config.CITY_MAPPING["bombay"] == "Mumbai"
    assert config.CITY_MAPPING["gurgaon"] == "Gurugram"
    assert config.CITY_MAPPING["hyd"] == "Hyderabad"
    # Every key must be normalized lowercase and trimmed
    for raw_key in config.CITY_MAPPING:
        assert raw_key == raw_key.strip().lower()


def test_cost_configuration():
    assert config.GROSS_MARGIN_ON_GOODS == 0.22
    assert config.PACKAGING_COST_PER_ORDER_INR == 7.0
    assert config.NIGHT_STORE_COST_PER_STORE_NIGHT_INR == 2300.0
    assert config.EXPECTED_TOTAL_DUPLICATE_ROWS == 3_702


def test_duckdb_connectivity():
    conn = duckdb.connect(":memory:")
    try:
        result = conn.execute("SELECT 42 AS answer, 'ok' AS status").fetchone()
        assert result == (42, "ok")
    finally:
        conn.close()
