"""Phase 3 automated tests for Q1-Q12 business answers and M2 unit economics."""

from __future__ import annotations

import json
import duckdb
import pandas as pd
import pytest

from src import config
from src.economics import parse_named_sql


@pytest.fixture(scope="module")
def db_conn():
    conn = duckdb.connect(str(config.DUCKDB_PATH), read_only=True)
    yield conn
    conn.close()


@pytest.fixture(scope="module")
def phase3_results():
    p = config.PROCESSED_DATA_DIR / "phase3_results.json"
    assert p.exists(), "Run python -m src.economics before running test_analytics.py"
    return json.loads(p.read_text(encoding="utf-8"))


def test_every_question_has_executable_sql(db_conn):
    q_sql = parse_named_sql(config.SQL_DIR / "02_business_questions.sql")
    expected_keys = {f"Q{i}" for i in range(1, 13)}
    assert set(q_sql.keys()) == expected_keys
    for key, query in q_sql.items():
        df = db_conn.execute(query).fetchdf()
        assert len(df) >= 1, f"{key} returned no rows"


def test_business_answers_csv_exists_and_complete():
    csv_path = config.REPORTS_DIR / "business_answers.csv"
    assert csv_path.exists()
    df = pd.read_csv(csv_path)
    assert list(df.columns) == [
        "Question",
        "Business question",
        "Answer",
        "SQL query",
        "Interpretation",
    ]
    assert len(df) == 12
    assert df["Answer"].notna().all()
    assert df["SQL query"].str.len().gt(20).all()


def test_q1_reconciles_to_delivered_orders(db_conn, phase3_results):
    q1 = phase3_results["questions"]["Q1"][0]["delivered_orders_all_16_weeks"]
    actual = db_conn.execute("SELECT COUNT(*) FROM delivered_orders").fetchall()[0][0]
    assert q1 == actual == 316_981


def test_q2_city_totals_reconcile_to_overall_net_gmv(db_conn, phase3_results):
    q2_df = pd.DataFrame(phase3_results["questions"]["Q2"])
    city_sum = round(q2_df["net_gmv_inr"].sum(), 2)
    overall = round(
        db_conn.execute(
            "SELECT SUM(gmv + refund_gmv) FROM delivered_orders WHERE is_post_launch = TRUE"
        ).fetchall()[0][0],
        2,
    )
    assert abs(city_sum - overall) < 0.05
    # Verify descending rank order
    assert q2_df["net_gmv_inr"].is_monotonic_decreasing


def test_q3_night_day_reconcile_to_post_launch_total(db_conn, phase3_results):
    q3 = phase3_results["questions"]["Q3"][0]
    total_post = db_conn.execute(
        "SELECT COUNT(*) FROM delivered_orders WHERE is_post_launch = TRUE"
    ).fetchall()[0][0]
    assert q3["night_orders"] + q3["day_orders"] == q3["total_post_launch_orders"] == total_post
    assert abs(q3["night_order_share_pct"] - (100.0 * q3["night_orders"] / total_post)) < 1e-3


def test_hour_bands_reconcile_to_post_launch_orders(phase3_results):
    ue_city_hb = pd.DataFrame(phase3_results["unit_economics"]["UE_BY_CITY_HOUR_BAND"])
    ue_hr = pd.DataFrame(phase3_results["unit_economics"]["UE_BY_HOUR"])
    ue_nd = pd.DataFrame(phase3_results["unit_economics"]["UE_NIGHT_VS_DAY"])
    total_nd = ue_nd["delivered_orders"].sum()
    assert ue_city_hb["delivered_orders"].sum() == total_nd
    assert ue_hr["delivered_orders"].sum() == total_nd


def test_store_cost_reconciles_to_896_x_2300(phase3_results):
    expected_total = 896 * 2300.0  # 2,060,800.0
    ue_nd = pd.DataFrame(phase3_results["unit_economics"]["UE_NIGHT_VS_DAY"]).set_index("segment")
    ue_city = pd.DataFrame(phase3_results["unit_economics"]["UE_BY_CITY_NIGHT"])
    ue_hr = pd.DataFrame(phase3_results["unit_economics"]["UE_BY_HOUR"])

    assert abs(ue_nd.loc["night", "store_cost"] - expected_total) < 0.01
    assert abs(ue_nd.loc["day", "store_cost"] - 0.0) < 0.01
    assert abs(ue_city["store_cost"].sum() - expected_total) < 0.01
    assert abs(ue_hr["store_cost"].sum() - expected_total) < 0.1


def test_contribution_margin_components_reconcile(phase3_results):
    ue_nd = pd.DataFrame(phase3_results["unit_economics"]["UE_NIGHT_VS_DAY"])
    for _, row in ue_nd.iterrows():
        recomputed_net_rev = 0.22 * (row["refund_adj_gmv"] - row["discounts"]) + row["delivery_fees"]
        assert abs(row["net_revenue_refund_adj"] - recomputed_net_rev) < 0.05

        recomputed_cm = (
            row["net_revenue_refund_adj"]
            - row["rider_cost"]
            - row["packaging_cost"]
            - row["store_cost"]
        )
        assert abs(row["total_cm_refund_adj"] - recomputed_cm) < 0.05
        assert abs(row["cm_per_order_refund_adj"] - (recomputed_cm / row["delivered_orders"])) < 0.02


def test_q8_repeat_rate_independent_pandas(db_conn, phase3_results):
    df = db_conn.execute(
        "SELECT customer_id FROM delivered_orders WHERE is_post_launch = TRUE AND is_night = TRUE"
    ).fetchdf()
    vc = df["customer_id"].value_counts()
    denom = len(vc)
    num = int((vc >= 2).sum())
    expected_pct = 100.0 * num / denom

    q8 = phase3_results["questions"]["Q8"][0]
    assert q8["customers_with_1plus_night_orders"] == denom
    assert q8["customers_with_2plus_night_orders"] == num
    assert abs(q8["night_repeat_rate_pct"] - expected_pct) < 1e-3


def test_refunds_not_double_counted(db_conn):
    direct_refund_sum = db_conn.execute(
        "SELECT SUM(refund_gmv) FROM refunds_clean WHERE original_is_post_launch = TRUE"
    ).fetchall()[0][0]
    joined_refund_sum = db_conn.execute(
        "SELECT SUM(refund_gmv) FROM delivered_orders WHERE is_post_launch = TRUE"
    ).fetchall()[0][0]
    assert abs(direct_refund_sum - joined_refund_sum) < 0.01


def test_q12_uses_all_assigned_customers(db_conn, phase3_results):
    q12 = phase3_results["questions"]["Q12"][0]
    total_assigned = db_conn.execute(
        "SELECT COUNT(*) FROM experiment_assignment_clean"
    ).fetchall()[0][0]
    assert q12["treatment_users"] + q12["control_users"] == total_assigned == 42_000
    expected_lift = (
        (q12["treatment_orders_per_user"] / q12["control_orders_per_user"]) - 1.0
    ) * 100.0
    assert abs(q12["pct_lift"] - expected_lift) < 1e-2
