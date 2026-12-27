"""Centralized configuration for the Zippto Night Owl analytics project."""

from __future__ import annotations

from datetime import datetime, time, timezone, timedelta
from pathlib import Path
from typing import Dict, Final, Tuple

# ---------------------------------------------------------------------------
# Project paths
# ---------------------------------------------------------------------------
PROJECT_ROOT: Final[Path] = Path(__file__).resolve().parent.parent
DATA_DIR: Final[Path] = PROJECT_ROOT / "data"
RAW_DATA_DIR: Final[Path] = DATA_DIR / "raw"
PROCESSED_DATA_DIR: Final[Path] = DATA_DIR / "processed"
DUCKDB_PATH: Final[Path] = PROCESSED_DATA_DIR / "zippto_night_owl.duckdb"
SQL_DIR: Final[Path] = PROJECT_ROOT / "sql"
DOCS_DIR: Final[Path] = PROJECT_ROOT / "docs"
REPORTS_DIR: Final[Path] = PROJECT_ROOT / "reports"

RAW_FILES: Final[Dict[str, Path]] = {
    "orders": RAW_DATA_DIR / "orders.csv",
    "customers": RAW_DATA_DIR / "customers.csv",
    "experiment_assignment": RAW_DATA_DIR / "experiment_assignment.csv",
    "riders": RAW_DATA_DIR / "riders.csv",
    "stores": RAW_DATA_DIR / "stores.csv",
    "cost_sheet": RAW_DATA_DIR / "cost_sheet.json",
    "cost_rider_by_hour": RAW_DATA_DIR / "cost_rider_by_hour.csv",
}

# ---------------------------------------------------------------------------
# Timezone & business window definitions (IST = UTC+05:30)
# ---------------------------------------------------------------------------
IST_TZ_NAME: Final[str] = "Asia/Kolkata"
IST_OFFSET: Final[timezone] = timezone(timedelta(hours=5, minutes=30), name="IST")

DATASET_START_IST: Final[datetime] = datetime(2026, 8, 3, 0, 0, 0, tzinfo=IST_OFFSET)
LAUNCH_DATE_IST: Final[datetime] = datetime(2026, 9, 28, 0, 0, 0, tzinfo=IST_OFFSET)
LAUNCH_DATE_NAIVE_IST: Final[datetime] = datetime(2026, 9, 28, 0, 0, 0)

# Night window: [00:00, 04:00) IST -> hours 0, 1, 2, 3
NIGHT_START_TIME: Final[time] = time(0, 0, 0)
NIGHT_END_TIME: Final[time] = time(4, 0, 0)
NIGHT_HOURS_IST: Final[Tuple[int, ...]] = (0, 1, 2, 3)

# Post-launch operational coverage (Weeks 9-16)
POST_LAUNCH_NIGHTS: Final[int] = 56
NIGHT_ENABLED_STORES: Final[int] = 16
EXPECTED_STORE_NIGHTS: Final[int] = POST_LAUNCH_NIGHTS * NIGHT_ENABLED_STORES  # 896

# ---------------------------------------------------------------------------
# Source-system timezone rules
# ---------------------------------------------------------------------------
SOURCE_SYSTEM_TIMEZONES: Final[Dict[str, str]] = {
    "legacy_pos": "UTC",
    "app": "IST",
}

# ---------------------------------------------------------------------------
# Canonical city mappings (keys are lowercased and whitespace-trimmed)
# ---------------------------------------------------------------------------
CANONICAL_CITIES: Final[Tuple[str, ...]] = (
    "Bengaluru",
    "Mumbai",
    "Gurugram",
    "Hyderabad",
)

CITY_MAPPING: Final[Dict[str, str]] = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

# ---------------------------------------------------------------------------
# Unit economics & cost parameters (mirrors data/raw/cost_sheet.json)
# ---------------------------------------------------------------------------
GROSS_MARGIN_ON_GOODS: Final[float] = 0.22
PACKAGING_COST_PER_ORDER_INR: Final[float] = 7.0
NIGHT_STORE_COST_PER_STORE_NIGHT_INR: Final[float] = 2300.0

# ---------------------------------------------------------------------------
# Approved data-quality & analytical rule constants
# ---------------------------------------------------------------------------
REFUND_ID_SUFFIX: Final[str] = "-R"
TEST_CUSTOMER_IDS: Final[Tuple[str, ...]] = ("C_TEST_QA",)
EXPECTED_RAW_ORDER_ROWS: Final[int] = 340_249
EXPECTED_EXACT_DUPLICATE_ROWS: Final[int] = 1_133
EXPECTED_CROSS_SYSTEM_DUPLICATE_ROWS: Final[int] = 2_569
EXPECTED_TOTAL_DUPLICATE_ROWS: Final[int] = (
    EXPECTED_EXACT_DUPLICATE_ROWS + EXPECTED_CROSS_SYSTEM_DUPLICATE_ROWS  # 3,702
)

# Experiment parameters
EXPERIMENT_GROUPS: Final[Tuple[str, ...]] = ("control", "free_delivery")
PROMO_CODES_NIGHT: Final[Tuple[str, ...]] = ("NIGHT15",)
PROMO_CODES_DAY: Final[Tuple[str, ...]] = ("SAVE15",)
