"""Safe, deterministic, read-only 'Ask the Data' SQL interface.

Security guarantees:
- Allows SELECT / WITH read-only statements only.
- Blocks INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, ATTACH, COPY, PRAGMA, EXPORT, etc.
- Restricts queries strictly to an approved whitelist of tables.
- Blocks exposure of raw customer_id values in returned results (PII guard).
"""

from __future__ import annotations

import re
from typing import Dict, Tuple

import duckdb
import pandas as pd

from src import config

ALLOWED_TABLES = {
    "delivered_orders",
    "store_nights_spine",
    "stores_clean",
    "cost_rider_by_hour",
    "experiment_assignment_clean",
    "data_quality_audit",
}

FORBIDDEN_KEYWORDS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|TRUNCATE|REPLACE|ATTACH|DETACH|COPY|EXPORT|IMPORT|PRAGMA|CALL|INSTALL|LOAD|SET|VACUUM)\b",
    re.IGNORECASE,
)

# Deterministic natural-language presets / intents (no LLM API key required)
PRESET_QUERIES: Dict[str, str] = {
    "Which city has the highest net GMV since launch?": """
SELECT city, COUNT(*) AS orders, ROUND(SUM(gmv + refund_gmv), 2) AS net_gmv_inr
FROM delivered_orders
WHERE is_post_launch = TRUE
GROUP BY city
ORDER BY net_gmv_inr DESC
""".strip(),
    "What is the night vs day refund rate since launch?": """
SELECT
    CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS segment,
    COUNT(*) AS orders,
    ROUND(100.0 * SUM(ABS(refund_gmv)) / SUM(gmv), 4) AS refund_rate_pct
FROM delivered_orders
WHERE is_post_launch = TRUE
GROUP BY segment
ORDER BY segment DESC
""".strip(),
    "Show weekly night orders and gross GMV since launch": """
SELECT
    week_num,
    COUNT(*) AS night_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(AVG(gmv), 2) AS aov_inr
FROM delivered_orders
WHERE is_post_launch = TRUE AND is_night = TRUE
GROUP BY week_num
ORDER BY week_num
""".strip(),
    "Compare on-time % by city for night orders": """
SELECT
    city,
    COUNT(*) AS night_orders,
    ROUND(100.0 * AVG(CASE WHEN is_on_time THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct
FROM delivered_orders
WHERE is_post_launch = TRUE AND is_night = TRUE
GROUP BY city
ORDER BY on_time_pct DESC
""".strip(),
    "Show NIGHT15 promo usage by experiment group": """
SELECT
    experiment_group,
    COUNT(*) AS night_orders,
    SUM(CASE WHEN promo_code = 'NIGHT15' THEN 1 ELSE 0 END) AS night15_orders,
    ROUND(100.0 * SUM(CASE WHEN promo_code = 'NIGHT15' THEN 1 ELSE 0 END) / COUNT(*), 2) AS adoption_pct
FROM delivered_orders
WHERE is_post_launch = TRUE AND is_night = TRUE
GROUP BY experiment_group
ORDER BY experiment_group
""".strip(),
    "Show data quality before/after summary": """
SELECT metric, before_count, after_count, note
FROM data_quality_audit
ORDER BY metric
""".strip(),
}


def validate_sql_readonly(sql: str) -> Tuple[bool, str]:
    """Validate that a SQL query is strictly read-only, single-statement, and PII-safe."""
    cleaned = sql.strip()
    if not cleaned:
        return False, "Query cannot be empty."

    # Block multi-statement SQL injection
    without_trailing = cleaned.rstrip(";").strip()
    if ";" in without_trailing:
        return False, "Only a single SQL statement is allowed."

    if not re.match(r"^(SELECT|WITH)\b", without_trailing, re.IGNORECASE):
        return False, "Only SELECT or WITH read-only queries are permitted."

    if FORBIDDEN_KEYWORDS.search(without_trailing):
        return False, "Forbidden write/DDL/admin keyword detected."

    # Ensure no raw customer PII columns are selected directly
    if re.search(r"\bSELECT\s+\*\s+FROM\s+(delivered_orders|experiment_assignment_clean|customers_clean)\b", without_trailing, re.IGNORECASE):
        return False, "SELECT * is blocked on user-level tables to prevent exposing customer IDs."

    # Verify referenced tables exist in whitelist
    table_refs = re.findall(r"\b(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_]*)", without_trailing, re.IGNORECASE)
    cte_names = set(re.findall(r"\bWITH\s+([a-zA-Z_][a-zA-Z0-9_]*)\s+AS\b", without_trailing, re.IGNORECASE))
    cte_names.update(re.findall(r",\s*([a-zA-Z_][a-zA-Z0-9_]*)\s+AS\s*\(", without_trailing, re.IGNORECASE))

    for tbl in table_refs:
        if tbl.lower() not in ALLOWED_TABLES and tbl not in cte_names:
            return False, f"Table '{tbl}' is not in the approved read-only whitelist."

    return True, "OK"


def match_question_to_sql(question: str) -> str:
    """Deterministic keyword matcher mapping a natural-language question to safe SQL."""
    q = question.strip().lower()
    if any(k in q for k in ("city", "gmv", "rank")):
        return PRESET_QUERIES["Which city has the highest net GMV since launch?"]
    if "refund" in q:
        return PRESET_QUERIES["What is the night vs day refund rate since launch?"]
    if any(k in q for k in ("week", "trend")):
        return PRESET_QUERIES["Show weekly night orders and gross GMV since launch"]
    if any(k in q for k in ("on-time", "ontime", "sla", "late")):
        return PRESET_QUERIES["Compare on-time % by city for night orders"]
    if any(k in q for k in ("night15", "promo", "coupon", "discount")):
        return PRESET_QUERIES["Show NIGHT15 promo usage by experiment group"]
    if any(k in q for k in ("duplicate", "quality", "audit", "clean")):
        return PRESET_QUERIES["Show data quality before/after summary"]
    return PRESET_QUERIES["Which city has the highest net GMV since launch?"]


def execute_safe_sql(sql: str) -> Tuple[pd.DataFrame | None, str]:
    """Validate and execute a read-only SQL query against local DuckDB or cloud Parquet views."""
    ok, msg = validate_sql_readonly(sql)
    if not ok:
        return None, msg

    cloud_dir = config.DATA_DIR / "dashboard"
    if config.DUCKDB_PATH.exists():
        conn = duckdb.connect(str(config.DUCKDB_PATH), read_only=True)
    else:
        conn = duckdb.connect(":memory:")
        # Expose zero-PII aggregated cloud views matching preset query schemas
        agg_pq = (cloud_dir / "agg_orders.parquet").as_posix()
        audit_pq = (cloud_dir / "data_quality_audit.parquet").as_posix()
        stores_pq = (cloud_dir / "stores_clean.parquet").as_posix()
        cost_pq = (cloud_dir / "cost_rider_by_hour.parquet").as_posix()
        conn.execute(f"CREATE VIEW data_quality_audit AS SELECT * FROM read_parquet('{audit_pq}')").fetchall()
        conn.execute(f"CREATE VIEW stores_clean AS SELECT * FROM read_parquet('{stores_pq}')").fetchall()
        conn.execute(f"CREATE VIEW cost_rider_by_hour AS SELECT * FROM read_parquet('{cost_pq}')").fetchall()
        conn.execute(
            f"""
            CREATE VIEW delivered_orders AS
            SELECT
                order_date_ist, week_num, city, hour_ist, is_night, TRUE AS is_post_launch,
                experiment_group, promo_code, has_refund, is_on_time,
                orders, gmv, discount, refund_gmv, delivery_fee, rider_cost
            FROM read_parquet('{agg_pq}')
            """
        ).fetchall()

    try:
        df = conn.execute(sql.strip().rstrip(";")).fetchdf()
    except Exception as exc:  # noqa: BLE001
        return None, f"Query execution error: {exc}"
    finally:
        conn.close()

    # Final PII column guard
    pii_cols = [c for c in df.columns if c.lower() in {"customer_id", "email", "phone", "name"}]
    if pii_cols:
        return None, f"Blocked result containing restricted identifier columns: {pii_cols}"

    return df, "OK"
