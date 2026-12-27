"""Phase 4 automated tests for the randomized experiment analysis (M4)."""

from __future__ import annotations

import json
import duckdb
import numpy as np
import pandas as pd
import pytest

from src import config
from src.experiment import user_level_bootstrap_diff


@pytest.fixture(scope="module")
def db_conn():
    conn = duckdb.connect(str(config.DUCKDB_PATH), read_only=True)
    yield conn
    conn.close()


@pytest.fixture(scope="module")
def exp_results():
    p = config.PROCESSED_DATA_DIR / "phase4_experiment_results.json"
    assert p.exists(), "Run python -m src.experiment first"
    return json.loads(p.read_text(encoding="utf-8"))


def test_assignment_counts_and_uniqueness(db_conn, exp_results):
    r = exp_results["randomization"]
    total, distinct = db_conn.execute(
        "SELECT COUNT(*), COUNT(DISTINCT customer_id) FROM experiment_assignment_clean"
    ).fetchall()[0]
    assert total == distinct == 42_000
    assert r["total_assigned_users"] == 42_000
    assert r["unique_assigned_users"] == 42_000
    assert r["duplicate_assignments"] == 0
    assert r["missing_assignments"] == 0
    assert r["treatment_users"] == 21_098
    assert r["control_users"] == 20_902
    assert r["srm_flag"] is False


def test_zero_order_users_included_in_denominators(exp_results):
    np_res = exp_results["night_primary"]
    r = exp_results["randomization"]
    # Night orders / exact assigned users must match reported orders_per_assigned_user
    t_freq = np_res["treatment_orders"] / r["treatment_users"]
    c_freq = np_res["control_orders"] / r["control_users"]
    assert abs(np_res["orders_per_assigned_user"]["treatment"] - t_freq) < 1e-9
    assert abs(np_res["orders_per_assigned_user"]["control"] - c_freq) < 1e-9
    assert np_res["treatment_orders"] + np_res["control_orders"] == 29_343


def test_conversion_denominator_matches_assigned_users(db_conn, exp_results):
    rows = db_conn.execute(
        """
        SELECT e.experiment_group, COUNT(DISTINCT d.customer_id) AS conv_users, COUNT(DISTINCT e.customer_id) AS total_users
        FROM experiment_assignment_clean e
        LEFT JOIN delivered_orders d
          ON e.customer_id = d.customer_id AND d.is_post_launch = TRUE AND d.is_night = TRUE
        GROUP BY e.experiment_group
        """
    ).fetchdf().set_index("experiment_group")
    conv = exp_results["night_primary"]["conversion_rate"]
    assert abs(conv["treatment"] - rows.loc["free_delivery", "conv_users"] / rows.loc["free_delivery", "total_users"]) < 1e-9
    assert abs(conv["control"] - rows.loc["control", "conv_users"] / rows.loc["control", "total_users"]) < 1e-9


def test_margin_aggregation_reconciles_to_phase3(exp_results):
    np_res = exp_results["night_primary"]
    total_loaded_cm = np_res["treatment_total_cm_loaded"] + np_res["control_total_cm_loaded"]
    # Reconciles with Phase 3 total night CM (-714,893.05)
    assert abs(total_loaded_cm - (-714_893.05)) < 0.1


def test_bootstrap_reproducibility():
    rng = np.random.default_rng(123)
    t = rng.normal(1.2, 2.0, size=200)
    c = rng.normal(1.0, 2.0, size=200)
    r1 = user_level_bootstrap_diff(t, c, n_iters=500, seed=42)
    r2 = user_level_bootstrap_diff(t, c, n_iters=500, seed=42)
    assert r1["ci_low"] == r2["ci_low"]
    assert r1["ci_high"] == r2["ci_high"]
    assert r1["ci_low"] < r1["diff"] < r1["ci_high"]


def test_weekly_cohort_attribution_and_totals(exp_results):
    weekly = pd.DataFrame(exp_results["novelty"]["weekly_table"])
    assert weekly["week_num"].tolist() == [9, 10, 11, 12, 13, 14, 15, 16]
    total_t = (weekly["treatment_orders_per_user"] * weekly["treatment_users"]).sum()
    total_c = (weekly["control_orders_per_user"] * weekly["control_users"]).sum()
    assert abs(total_t - exp_results["night_primary"]["treatment_orders"]) < 1.0
    assert abs(total_c - exp_results["night_primary"]["control_orders"]) < 1.0


def test_night15_exploratory_totals(exp_results):
    n15 = exp_results["night15_exploratory"]
    assert n15["treatment_night15_orders"] + n15["control_night15_orders"] == 5_317
    assert n15["treatment_night_orders"] + n15["control_night_orders"] == 29_343


def test_exported_reports_contain_no_customer_pii():
    for fname in ("experiment_summary.csv", "experiment_weekly.csv", "business_answers.csv"):
        p = config.REPORTS_DIR / fname
        assert p.exists(), f"Missing {p}"
        text = p.read_text(encoding="utf-8")
        assert "customer_id" not in text.lower() or fname == "business_answers.csv"
        # Ensure no individual customer IDs (C000000 format) leaked into exported reports
        import re
        assert re.search(r"\bC\d{6}\b", text) is None, f"Customer ID PII found in {fname}"
